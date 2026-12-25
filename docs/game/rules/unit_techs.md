# Units and Technologies

Each unit corresponds to a row in `ConfigDataContainer.cardDatas` and the `mechDatas` row pointed to by its `mechID`; its researchable technologies are the ID list in the card's `technologies` field (residing in their respective sub-tables of `level0` `TechnologyGroupData`). For complete entity names and bilingual mappings see [terminology/units.md](../terminology/units.md) and [terminology/technologies.md](../terminology/technologies.md); for in-combat technology effects see [technology_effects.md](technology_effects.md).

## Ownership & Naming

- Layout and state documents identify units and technologies using snake_case of their official English names.
- Technology ownership is **strictly determined by the card's `technologies` list** and must not be guessed from trailing ID digits (e.g., `1106` belongs to Melting Point, `503101` belongs to Vortex).
- `CardData.defaultTechnologies` is a new-account default free-unlock configuration and does not participate in match logic.

## Research Pricing

`mechpacks/packs/mechabellum/data/technologies.json` records each technology's base `supply`, and `units.*.price` records unit purchase, unlock, and upgrade prices. Actual in-match research cost is computed by `UnitUtility.CalculateUpgradeTechnologyCost`:

```text
cost = base_supply + active_tech_count × step + tech.PlayerDataChangeInt.Supply
```

Here `step` prefers the unit's own positive `techUpgradeIncreaseSupplyPerCount`, falling back to global `Config.upgradeTechnologyCostIncreaseDelta` (catalog `constants.economy`); if `techUpgradeMaxSupplyLimit > 0`, the cost is capped by it. Standard officers do not write `PlayerDataChangeInt.Supply`.

## Anchors

- Unit card & technology ownership: `CardData.mechID`, `CardData.technologies`
- Tiered technology research pricing: `UnitUtility.CalculateUpgradeTechnologyCost`, `CardData.techUpgradeIncreaseSupplyPerCount`, `CardData.techUpgradeMaxSupplyLimit`, `Config.upgradeTechnologyCostIncreaseDelta`

## Unresolved

- Out-of-match consumers of `CardData.defaultTechnologies` have not been traced; the technology research pricing formula was read from the build without dedicated live-game price fixtures.
