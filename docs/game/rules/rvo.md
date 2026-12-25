# RVO

The target build runs fixed-point sampled RVO (Reciprocal Velocity Obstacles) avoidance, reproducing the concrete combat movement behavior of native `GRPF.RVO.Sampled.Agent`, `RVOAgentFixed`, and `RVOControllerFixed` rather than a generic RVO derivation. See [quadtree.md](quadtree.md) for its neighbor spatial index and `mechcore/docs/spec/simulation/unit-rules.md` for unit input fields.

The solver receives two classes of agents: all alive mechs, and all alive collision-enabled structures. Structures participate as locked immovable ground agents that avoid nothing themselves while neighbors must avoid them; friendly structures passable to allies still occupy neighbor slots, but are skipped when constructing velocity obstacles. Neutral map `FightCrystal` objects with collision priority `>= 2` are registered as immovable agents in their respective priority layer (coordinates floored to whole meters, inner and outer radius set to crystal radius; see [map.md](map.md)).

## Coordinates and Numeric Rules

RVO operates on the horizontal world plane shifted to non-negative coordinates: `RVO.x = world.x + 400 m`, `RVO.y = world.z + 400 m`. World height `world.y` does not currently participate in avoidance.

All positions, radii, velocities, times, and weights are signed Q32.32 raw integers (metric config values are quantized to `1 mm` before converting to Q32.32) and strictly follow native arithmetic semantics:

- Multiplication follows raw integer truncation and wraparound; division rounds the absolute value to nearest before restoring sign; vector division uses a shared reciprocal.
- `FPoint.op_LessThan` and related comparisons treat two values differing by at most `43` raw ticks as equal (strict inequality requires a difference of at least `44` raw); comparisons against sentinel values always return false.
- `FPoint.Min/Max` return the second operand when both operands are equivalent within the 43-raw tolerance.
- Square root, trigonometric, and exponential functions use native `Fastest` fixed-point approximations; the collision branch's `centerMagnitude < radius` likewise uses the 43-raw tolerance comparison.

## Four-Frame Double-Buffered Pipeline

A normal logic tick is about `0.05 s`, and RVO solves once every 4 ticks. Each RVO boundary runs in 7 fixed steps:

1. Publish the target offset and velocity from the previous solve;
2. Update each mech's current velocity from the newly published result;
3. Assemble this round's agent inputs for colliding structures and alive mechs;
4. Build the quadtree using `tree_position` and propagate each node's max published speed bottom-up;
5. `BufferSwitch` switches agent positions to current `position`, then queries the quadtree;
6. Construct velocity obstacles (VOs) for selected neighbors and solve for new velocity;
7. Write the new target offset and velocity into the solver buffer to be published at the next 4-tick boundary.

Mechs present at battle start enter the input list in `FightTeam.OnFightStart` sorted activation order (`FightUtility.ActorComparer`, with 43-raw `z`-axis tolerance) and do not change order upon team conversion; agents added mid-battle are appended at the end in creation order.

`MotionController.Move` submits target and desired velocity to the agent only right before an RVO boundary (counter `3`) and returns immediately on the other 3 ticks; if a mech switches state on that tick without calling `Move`, it retains the input from 4 ticks earlier. Stopping movement is not throttled.

## First Tree

When a new sampled agent is constructed, it immediately publishes its real `Position`, while the solver's internal position buffer is still zero, and the first `BuildQuadtree` runs before the first `BufferSwitch`. Consequently, on a new agent's first boundary, `tree_position = (0, 0)` and `position = current real position`; on subsequent boundaries, `tree_position` is the previous boundary's position.

Agents added mid-battle exhibit the same behavior: flank-travelling units on arrival (`SuperDeploymentController.FinishTranvel` → `RVOControllerFixed.Active`), summoned units on creation, and rebirthed units on re-entry (`MotionController.EnterFight`, with initial velocity zero) all go through a zero-coordinate first tree. See [quadtree.md](quadtree.md#first-tree-at-zero-coordinates) for expansion and query details.

## Agent Inputs and Collision Layers

Agent inputs include stable `key`, `main_layer` (`Underground=0` / `Ground=1` / `Air=2`, mutually invisible across main layers), `layer`, `collides_with`, `group` (team ID), `team` / `team_radius` (loose-formation same-squad spacing), `locked`, double-buffered position, velocity and desired target, inner/outer radii, `size` (`Xs < S < M < L`), and weight `priority`. While a burrowing ability has control, it overrides selected fields: priority locked to `11` and weight `1` during burrow/unburrow, and `main_layer` switched to `Underground` while underground.

Collision layers are assigned by priority `p`: movable agents occupy even bit `2p - 2` and collide with their own bit and all higher bits; immovable structures occupy odd bit `2p - 1` with `collides_with = 0`. Regular colliding structures use priority `10`, `size = M`, and radius equal to half width; deployable structures use config `pathfinding_collider_priority` (`5` for walls), and when `IsEnableBlock`, `blockWidth > 0`, and `defaultActorVisibility < 2` all hold, `RVOControllerFixed.RefreshGroup` marks them passable to allies (walls are passable; turrets have `blockWidth == 0` and are not).

## Neighbor Selection and Velocity Obstacles

Each agent keeps at most 20 neighbors in quadtree order (excluding self, different `main_layer`, agents not satisfying `collides_with & layer != 0`, and neighbors beyond leaf query radius squared), strictly preserving quadtree traversal order on distance ties.

Let `center = other.position - self.position`:

- **Other-group neighbor**: `offset = (0, 0)`, `radius = self.outer + other.inner`, `inverse_horizon = 100` (`0.01 s`).
- **Same-group neighbor**: Avoidance share `s = 1` if `other.locked`, otherwise `s = other.priority / (self.priority + other.priority)` (`0.5` if sum `<= 0`); `other_optimal = Lerp(other.current_velocity, other.desired_velocity, clamp(2s - 1, 0, 1))`, `offset = Lerp(self.current_velocity, other_optimal, s)`. Both use inner radius when `self.size < other.size`, otherwise outer radius; when sharing the same non-zero `team`, both always use `team_radius`. Time horizon is fixed at `12 s`.
- **VO geometry**: Base weight `weight_factor = max(1, 1 + 4 * exp(-((|center|^2 / radius^2)^2)))`. When center distance is strictly less than combined radius under the 43-raw tolerance, a colliding separation line is built (response factor `0.3`, `inverse_delta_time = 1 / (4 * logic_delta)`); otherwise `Atan2Fastest`/`AcosFastest`/`SinFastest`/`CosFastest` project two tangents, a cutoff line, and the far arc, multiplying active gradients by `2 * weight_factor` and adding `Q32_ONE` to positive weights. When edge tolerance causes cosine > `1` and yields `NaN` tangents, they must be preserved as-is—never clamped or redirected to the collision branch.

## Velocity Solve

Before solving, takes the maximum positive penetration depth across all VOs and applies a clockwise symmetry-breaking bias to desired velocity and target offset: `bias = min(0.1, max_penetration / |desired_velocity|)` (when magnitude `< 0.001`, keeps the vector unchanged while still checking VOs).

- If the biased desired velocity falls outside every VO, retains the original target offset and `desired_speed` directly.
- Otherwise runs two 50-step gradient trajectories starting from `current_velocity` and biased `desired_velocity` respectively; the lower-scoring trajectory wins (second wins on tie within tolerance):
  - `step_size = FPoint.Max(outer_radius, 0x33333333 * desired_speed)` (taking the second operand on 43-raw tie);
  - `step = (1 - Q32(i) / Q32(50))^2 * step_size`, `point += normalize(gradient) * step`;
  - Replaces current best only when the new score is strictly lower by at least `44` raw;
  - Point score combines four terms: highest-weight **single** VO gradient (not summed), attraction toward biased desired velocity (`0.1`), penalty for exceeding `max_speed` (`3`), and penalty for exceeding `desired_speed` (sum of two separately truncated `0.1` terms).
- The optimal `point` becomes the new target offset directly, and solved speed is `FPoint.Min(|point|, max_speed)`.

For sidecar diagnostic probe channels (`rvo_solve`, `rvo_neighbour`, `rvo_vo`), see [adapter.md](../../tooling/adapter.md#record_replay_round) and [cli.md](../../tooling/cli.md#probe-query).

## Anchors

- Four-frame pipeline and agent lifecycle: `RVOSimulatorFixed.DoFixedUpdate`, `GRPF.RVO.Simulator.FixedUpdate`, `GRPF.RVO.Simulator.BuildQuadtree`, `GRPF.RVO.Simulator.DoAddAgents`, `GRPF.RVO.Simulator.DoRemoveAgents`, `FightTeam.OnFightStart`, `FightUtility.ActorComparer`
- Movement submission and new-agent activation: `MotionController.Move`, `MotionController.ChangeToStopState`, `MotionController.EnterFight`, `SuperDeploymentController.FinishTranvel`, `RVOControllerFixed.Active`, `RVOControllerFixed.RefreshGroup`
- Sampled neighbors and velocity solve: `GRPF.RVO.Sampled.Agent.BufferSwitch`, `GRPF.RVO.Sampled.Agent.CalculateNeighbours`, `GRPF.RVO.Sampled.Agent.InsertAgentNeighbour`, `GRPF.RVO.Sampled.Agent.CalculateVelocity`, `RVOAgentFixed.CalculateVelocity`
- Fixed-point tolerance comparisons and extrema: `FPoint.op_LessThan`, `FPoint.Min`, `FPoint.Max`

## Unresolved

- Two native branches—"neighbors with non-overlapping vertical height intervals produce no VO" and "agents under manual control skip solving"—are not yet modeled in the simulator.
- Static polygon obstacles and high-contention 20-neighbor truncation boundaries are not yet covered.
