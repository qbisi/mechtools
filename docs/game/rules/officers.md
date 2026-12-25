# Officers

Officers (`ConfigDataContainer.officerDatas`) are recorded in the `officers` list of layout or state documents using the snake_case form of their official English names (for full names and Chinese-English mappings see [terminology/officers.md](../terminology/officers.md)). For in-combat stat modifiers see [officer_effects.md](officer_effects.md); for reinforcement dealing mechanics see [reinforcements.md](reinforcements.md) and [reinforce_items.md](reinforce_items.md).

## Ownership, Granting, and Random Streams

- **ID identity**: An officer's ID is identical to the reinforcement card ID that grants it (no secondary mapping). An officer may also grant commander skills (written to `battle_skills`), equipment, or unit squads without creating extra entries in `officers`.
- **Active rounds (`activeRound`)**: `activeRound` lists absolute match round numbers (not relative rounds since acquisition). Officers with an empty `activeRound` execute their one-shot grant immediately when the card is picked (e.g., Mass-Produced equipment officers `10524`–`10526` immediately add 3 items to inventory upon selection) and do not re-trigger on snapshot restoration.
- **Per-round random equipment draw**: The opening specialist Secondary Equipment Expert (`10015`) draws **1 item** each round from its 4 candidates (consuming the player's personal random stream `Player.random`, initialized once from the player seed with no other consumers in standard matches; unequipped items remain in inventory).

## Standard 1v1 Categories

- **Opening specialists (`scope = 2`)**: Selected during the Round 0 opening; reactor HP adjustments are in `officers.*.opening_reactor_core`.
- **Normal reinforcement officers (`scope = 1`)**: Dealt from the normal reinforcement pool; those with a positive `typeID` are unit-modification officers grouped by unit with a single representative entering the pool and refreshed under `SupplyPercent` conditions.
- **Research Center blueprint levels (`20300`, `20301`, `20310`, `20311`)**: Managed under the `blueprints` field rather than written to `officers`.
- **Unit round-supply officers (`50008`–`50013`)**: Supply cards corresponding to `UnitReinforceRoundPool.supplyReinforceID`; unnamed and not written to `officers`.
- **Slot special cases**:
  - **Additional Deployment Slot (`10004`)**: Increases per-round shop purchase limit by +1 starting on the round picked (base 2 + 1 per copy held).
  - **Equipment Expansion (`10540`)**: `equipmentCountChangeValue = 1`, increasing equipment slots on all squads from 1 to 2 (see [equipment.md](equipment.md)).

## Anchors

- Active-round triggers and immediate grants: `OfficerSystem.ActiveOfficerEffect`, `OfficerData.IsActiveRound`, `OfficerData.IsActiveRoundEmpty`, `OfficerData.activeRound`, `SystemOfficerController.PerformOfficerEffect`, `ReinforcementSystem.AddReinforceItem`, `OfficerEffectMask.All`
- Random equipment draws and player random stream: `SystemOfficerController.PerformOfficerRoundEffect`, `OfficerData.randomEquipment`, `Player.random`, `Player.Init`, `Player.RefreshRandom`, `RanState.math_randomseed`
- Categorization and equipment slot expansion: `OfficerData.typeID`, `OfficerData.equipmentCountChangeValue`

## Unresolved

- The per-round purchase counter function for Additional Deployment Slot has not been traced in decompilation and is currently based on historical corpus patterns.
- `RandomElementSync` is a generic method whose concrete instructions cannot be directly decompiled; for a 4-item list, common mask mappings coincide so the corpus cannot distinguish the exact implementation.
- The actual seed source used by `Player.random` in training-ground mode has not been established.
