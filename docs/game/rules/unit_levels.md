# Unit Levels

A deployed unit's level (1–9) maps to a row in `ConfigDataContainer.attributeUpgradeDatas`. Its `lifeRating` and `damageRating` multiply directly onto the unit's baseline HP and damage, **before and independently of** any officer, technology, equipment, or Buff `DataSet` modifier layers.

## Rules

- **Linear multiplier**: In the current build, both `lifeRating` and `damageRating` on rows 1–9 equal the level `n` exactly, so a level-`n` unit has `n`× the base HP and base damage of level 1; levels outside `1..=9` have no config row and are rejected in layouts.
- **Evaluation order**: `FightMech.GetBaseLife` and `GetBaseDamage` multiply the `IMechData` baseline by the `IMechLevelData` multiplier in Q32.32 (HP converts back to integer; damage passes in Q32.32 to `DamageProperty.RefreshBaseDamage`). `DamageProperty.CalculateBaseDamage` then multiplies by the skill multiplier, adds the flat skill value, and truncates, and `CalculateDamage` applies dynamic skill and Buff rates last. Officer and technology percentage modifiers therefore apply to the **level-multiplied base value**, rather than adding to the level multiplier.
- **Other stats unaffected**: Level multipliers do not affect range, movement speed, or attack interval.

## Anchors

- Level base multiplication & config rows: `FightMech.GetBaseLife`, `FightMech.GetBaseDamage`, `AttributeUpgradeData.lifeRating`, `AttributeUpgradeData.damageRating`
- Damage property pipeline: `DamageProperty.RefreshBaseDamage`, `DamageProperty.CalculateBaseDamage`, `DamageProperty.CalculateDamage`

## Unresolved

- Constructions and towers do not have this mech-level multiplier; no config rows exist above level 9.
- No write source or live-game sample has been found for `SkillDataChangeInt.AttackValue` read in `DamageProperty.CalculateBaseDamage`.
