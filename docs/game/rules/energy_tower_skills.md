# Energy Tower Skills

Energy Tower skills are activated during deployment, and only two of them affect combat (the other three affect only economy or shop purchase counts; see `mechpacks/packs/mechabellum/data/energy_tower_skills.json`):

| Skill | Target Type | Field | Value |
| --- | --- | --- | --- |
| Enhanced Range (`5`) | `Ranged` | `attack_range_value` | `+15 m` |
| High Mobility (`6`) | `All` | `speed_value` | `+3` |

## Activation Mechanics and Boundaries

- **Filter condition**: `EnergyTowerManager.RecordSkillEffect` registers a skill as a combat effect only when `IsCommonEffect` is true (i.e., `speedChangeValue` or `attackRangeChangeValue` is non-zero).
- **Write path**: For every unit card in the pool matching `UnitUtility.IsEffectTarget` (same as [officer target filtering](officer_effects.md#target-unit-filtering)), it registers through `BattleSystem.RecordFightEffect` → `FightEffectSystem.AddProviderDataSource`. During battle setup, `EnergyTowerSkill.AddData` writes through the shared officer channel—speed into the unit `DataSet` integer slot, and range into the `DataSet` numeric slot of **all skill slots** on that unit (including all four Wraith slots, added to base before multiplying rates).
- **Covered entities**: Summoned units and flanking-march units (from tick 1) both receive their team's registered tower skills; constructions and Energy Towers query the building branch of `TeamFightEffectManager` and are **not** affected by Energy Tower skills (turret range is unchanged).
- **Duration**: Lasts one round only; at the start of the next deployment phase, `EnergyTowerSystem.OnEnterDeploymentAfter` calls `EnergyTowerManager.Refresh` to clear it. Target filters outside the supported enum values are rejected by name.

## Anchors

- Combat effect filtering and registration: `EnergyTowerManager.RecordSkillEffect`, `BattleSystem.RecordFightEffect`, `FightEffectSystem.AddProviderDataSource`, `EnergyTowerSkillData.speedChangeValue`, `EnergyTowerSkillData.attackRangeChangeValue`
- Stat writing and per-round cleanup: `EnergyTowerSkill.AddData`, `MechDataModifer.TryAddCommonData`, `SkillDataModifier.AddData`, `UnitUtility.IsEffectTarget`, `EnergyTowerSystem.OnEnterDeploymentAfter`, `EnergyTowerManager.Refresh`

## Unresolved

- Stacking behavior when an Energy Tower skill and an officer modify the same stat simultaneously is inferred solely from the shared writer and lacks dedicated live-game verification.
