# RVO Quadtree

This rule describes `GRPF.RVO.RVOQuadtree`, the agent-neighbor spatial index used by the target build's sampled RVO ([rvo.md](rvo.md)), which is completely independent of the target-search quadtree. Leaf capacity, head-prepend linked-list order, split redistribution, array-doubling eviction behavior, branch traversal order, and Q32.32 tolerance comparisons together determine which 20 equidistant candidates survive.

## Structure and Persistent Capacity

- Four child nodes are appended as a contiguous block; each node stores only the first child's index `child00` (equal to its own index for a leaf node). All agents live exclusively in singly linked lists (`head` / `next`) on leaf nodes.
- The node array length persists across the entire fight: it starts at `16`, doubles whenever `filled + 4 >= length` before appending four children, and subsequent rebuilds retain the expanded length.
- Native constants: leaf capacity `QUADTREE_LEAF_SIZE = 15` (the 16th item triggers a split), max depth `QUADTREE_MAX_DEPTH = 11`, max neighbors `MAX_NEIGHBOURS = 20`, reachable time horizon `DEFAULT_AGENT_TIME_HORIZON = 12 s`.

## Dual Position Buffers, Bounds, and Quadrants

- `BuildQuadtree` builds the tree solely from the previous tick's buffered `tree_position`, while the query center and true candidate distances use the post-`BufferSwitch` `position` (planar `y` corresponds to world `z`).
- The root bounding box is initialized from the first agent's `tree_position` and expanded in input array order via `FPoint.Min/Max` (taking the second operand within tolerance). No tree is built if input is empty.
- Rectangle center is computed as `min + (max - min) * 0.5` (must not be rewritten as `(min + max) / 2`, which truncates differently in Q32.32 for odd widths).
- Quadrant is decided by `FPoint.op_LessThan(center, tree_position)` (values within the 43-raw tolerance fall into the low half): `0 = (low x, low y)`, `1 = (low x, high y)`, `2 = (high x, low y)`, `3 = (high x, high y)`.

## Insertion, Splitting, and Expansion Eviction

Agents are inserted in a fixed input order: live energy towers per team -> live colliding buildings sorted by position -> live interceptors sorted by position -> map crystals in map catalog (`mechpacks/packs/mechabellum/data/maps.json`) order -> fight-start live mechs (fight-start activation order) -> mid-fight additions appended via `DoAddAgents` (`DoRemoveAgents` preserves remaining order).

Leaf insertion rules:

1. If `count < 15` or depth has reached `11`, prepend the new agent to the leaf's linked list and increment `count += 1`.
2. Otherwise append four child nodes; **only when this append does not trigger node array doubling** is the first child's index written to the leaf's `child00`.
3. Traverse the original leaf list from head, prepending each agent into `child00 + quadrant`; redistributed elements do not increment the target node's `count`.
4. Reset the original leaf's `count` to 0, increment depth by 1, and descend with the new agent into its child node (if array doubling kept it a leaf, it re-enters itself).

When a split triggers array doubling, `child00` still points to the original leaf itself: agents falling into quadrant `0` are prepended back onto the original leaf (`next` points to itself and the head skips past, evicting them from the tree), while agents for the other quadrants are written into the offset slots immediately following that leaf. Even if all agents share identical coordinates, splitting still proceeds along quadrant `0`.

## Max-Speed Rollup and Query Pruning

- After all insertions complete, `max_speed` is rolled up bottom-up: leaves take the maximum of their members' `published_calculated_speed` (`0` for buildings), and branch nodes take the maximum across children in `0, 1, 2, 3` order.
- Upon entering a node, a coarse reachable range is computed: `reachable = max((node.max_speed + query.max_speed) * 12, query.outer_radius) + query.outer_radius`; once 20 neighbors are collected, `distance` is tightened to the current 20th neighbor's distance.
- Branch nodes test whether the axis-aligned box centered at query `position` with half-width `distance` crosses the center, visiting intersecting sub-quadrants in fixed `0, 1, 2, 3` order; after leaving each subtree, subsequent branches are tightened using the 20th neighbor's distance.
- Leaf nodes scan along `head -> next` and filter by `candidate.key != query.key`, `main_layer`, `collides_with & layer != 0`, and `distance_squared(position) < leaf_range_squared`; `leaf_range_squared` is computed once on leaf entry and must not tighten dynamically while scanning the same leaf; equidistant candidates are inserted after existing equidistant entries and truncated to keep the first 20.

## First Tree at Zero Coordinates

At the first RVO boundary, all new agents have `tree_position = (0, 0)` while `position` holds their real coordinates, and the initial node array capacity is `16`:

- **At most 15 agents**: The root stays a leaf and all members are scanned directly.
- **16 to 60 agents**: Splits at most 3 levels down quadrant `0` (without triggering doubling), placing all agents in the deepest leaf; a query must lie within reachable range of the origin on both axes to reach that leaf.
- **More than 60 agents**: The 4th split doubles the array to `32`, evicting the first 60 agents; the 8th split doubles it to `64`, evicting the first 120 agents; only agents inserted after the last doubling remain in the tree.

## Anchors

- Quadtree building, expansion, and querying: `GRPF.RVO.RVOQuadtree.Clear`, `GRPF.RVO.RVOQuadtree.SetBounds`, `GRPF.RVO.RVOQuadtree.GetNodeIndex`, `GRPF.RVO.RVOQuadtree.Insert`, `GRPF.RVO.RVOQuadtree.CalculateSpeeds`, `GRPF.RVO.RVOQuadtree.Query`
- Agent assembly order and double-buffer switch: `GRPF.RVO.Simulator.BuildQuadtree`, `GRPF.RVO.Simulator.DoAddAgents`, `GRPF.RVO.Simulator.DoRemoveAgents`, `GRPF.RVO.Sampled.Agent.BufferSwitch`, `GRPF.RVO.Sampled.Agent.InsertAgentNeighbour`
- Tolerance comparisons and bounding-box extrema: `FPoint.op_LessThan`, `FPoint.Min`, `FPoint.Max`

## Unresolved

- Truncation and ordering boundaries when strictly more than 20 highly contested candidates occur along unobserved paths have not been covered.
- Hitting max depth `11` saturation with non-coincident points, and array-doubling redistribution into arbitrary post-leaf slots when a leaf list spans multiple quadrants, have not yet been covered by live recordings.
