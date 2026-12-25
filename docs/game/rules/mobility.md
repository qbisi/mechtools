# Deployment Mobility

This rule defines which squads are allowed to execute `move_unit` during the deployment phase (`mechcore/docs/spec/document/action.md`), and which mechanisms lift the movement lock on retained squads.

## Rules

- A squad can move freely only on the **round it arrives** (including shop purchases, reinforcement-card grants, opening squads, and start-of-round officer grants); in subsequent rounds it is locked in place unless unlocked by one of three mechanisms:

| Source | ID | Unlock Scope |
| --- | --- | --- |
| Deployment Module | Equipment `13040001` | The squad carrying this equipment (every round) |
| Jump Drive | Technology `1606` Wasp / `1611` Overlord / `1616` Phoenix | All squads of the corresponding unit type (every round) |
| Redeploy | Commander skill `1000001` | The targeted single squad (remaining deployment phase of this round only; slot marked `used`) |

- `TerritoryManager.CanMoveUnits` performs a single check per squad: `CardElement.CanMovable()`, i.e., `mobilityState != Limit` (`MobilityState` values are `Once`, `Limit`, `Free`).
- Casting Redeploy calls `ChangeMobilityState` to write `Once` onto the target while saving its previous state; undoing restores it via `UndoChangeMobilityState`.
- Squads granted by officers at round start may already read `roundCount` as `1` in replay snapshots and must be identified as arriving this round by having a unit allocator ID no smaller than the allocator value at the end of the previous round.

## Anchors

- Movement permission check and Redeploy state transition: `TerritoryManager.CanMoveUnits`, `CardElement.CanMovable`, `PAP_ReleaseCommanderSkill.ChangeMobilityState`, `PAP_ReleaseCommanderSkill.UndoChangeMobilityState`

## Unresolved

- Call sites that write `Limit` at round start and `Free` from equipment/technologies are inlined in the build (no explicit `CardElement.SetMobilityState` call sites), and their decompiled instructions have not been individually traced.
- The replay corpus contains no illegal moves rejected by the game, so corpus evidence alone cannot rule out stricter hidden conditions.
