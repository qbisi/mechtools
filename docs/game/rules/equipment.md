# Equipment

Equipment corresponds to the configuration rows of `EquipmentGroupData` in `level0` (common stat modifiers live in `equipmentDatas`; specialized effects such as buffs, lifesteal, shields, and production lines live in their respective sub-tables). An equipment ID equals its reinforcement card ID, and selecting the card adds it to inventory (see [reinforce_items.md](reinforce_items.md) for the card system, [terminology/equipment.md](../terminology/equipment.md) for names and translations, and [equipment_effects.md](equipment_effects.md) for in-combat effects).

## Equipping and Multi-Slot Stacking

- **Unit eligibility**: Only units with `CardData.canAddEquipment` true can equip items (War Factory, Abyss, and Mountain cannot). `CanUseEquipment` sequentially validates that the item is unoccupied in inventory, the unit belongs to the player, the unit can equip items, an open equipment slot exists, and the equipment's target restrictions (`mechType`, `unitID`) are met.
- **Equipment slot count**: A squad's slot count is `1 + UnitDataChangeInt.EquipmentSlotCount`. In standard matches, only Equipment Expansion (`10540`, `equipmentCountChangeValue = 1`) raises the cap to 2; dual items are recorded in `equipments` in equip order in layouts and snapshots, and each operates on its own channel.
- **Duplicate items allowed with full stacking**: `CanUseEquipment` does not deduplicate against already-equipped items; two identical items write as independent modifiers into the squad `DataSet` (within the squad integer container, everything sums except `Level`, which takes the maximum).
- **Upgrade cost reduction**: `CardElement.GetUpgradeSupply` multiplies base upgrade cost by `UpGradeSupplyRate`, adds the sum of all officer and equipment `UpGradeSupplyChangeValue` modifiers, and floors once at 0 (e.g., two Enhancement Modules totaling `-200` make a 200-supply upgrade free, never refunding supply).

## Anchors

- Eligibility and equip validation: `CardData.canAddEquipment`, `EquipmentManager.CanUseEquipment`, `CardElement.CanAddEquipment`
- Slot list and expansion: `CardElement.equipments`, `CardElement.GetEquipmentSlotCount`, `OfficerData.equipmentCountChangeValue`
- Squad integer aggregation and upgrade pricing: `CardElement.CardElement`, `DataIntGroup.Refresh`, `DataIntSingleMax.Refresh`, `UnitDataChangeInt.Level`, `CardElement.GetUpgradeSupply`, `UnitDataChangeInt.UpGradeSupplyChangeValue`, `UnitDataChangeInt.UpGradeSupplyRate`

## Unresolved

- Equipping two identical items on a single squad (including stacked Enhancement Module discounts) and equipping non-common-stat items (production line, shield, or buff equipment) in the second slot have been read from code but lack live-game recordings.
