# Officer Effects

Officers (and `officer_effect` entries attached to chained blueprints) write stat modifiers onto target units before combat starts; for economic effects see [reinforce_items.md](reinforce_items.md) and [officers.md](officers.md), and for value tables see `mechpacks/packs/mechabellum/data/officers.json`. `Officer.AddData` shares the same `ICommonMechDataChangeDataSource` writer (`MechDataModifer.TryAddCommonData` / `AddData` and `SkillDataModifier.AddData`) with technologies, equipment, and energy tower skills, tagging itself as the `IDataModifier` source (see [fight_architecture.md](fight_architecture.md) for the architecture).

## Numeric Encoding and Channel Assignment

| Type | Encoding | Target Channel |
| --- | --- | --- |
| `*_rate` | Q32.32 raw integer `FPoint` (e.g., `1288490188 ≈ +0.3`) | Skill: `damage_rate`, `attack_range_rate`, `attack_interval_rate`; Unit: `life_rate`, move speed rate |
| `*_value` | `FPoint` in the corresponding unit (e.g., range in meters) | Skill or unit `DataSet.floatDatas` (added to base value before rates, summed across sources) |
| `speed_value`, `extra_life` | Plain integer (`DataIntGroup` sums all `Int32` values) | Unit `DataSet.intDatas` (e.g., `+3` means `+3 m/s`) |

## Modifier Composition Rules

```text
(base + Σ value) × (1 + Σ enhance) × Π (1 − impair)
```

- **Positive enhancements sum; negative impairments multiply**: Impairments are not negative enhancements (e.g., `0.11` and `0.2` impairments compose as `0.89 × 0.8 = 0.712`, not `1 − 0.31`).
- **Two-step HP truncation**: `FightMech.CalculateMaxLife` first computes `base × (1 + Σ enhance)` in Q32.32 `FPoint` and truncates, then multiplies by `Π (1 − impair)`, and finally truncates once toward zero when converting to integer (combining both factors first can produce a 1-point discrepancy).
- **Kill-stacking damage (`damage_rate_by_kill_count`)**: E.g., Berserk Rhino (`+0.1`, raw value `429496729`) writes into the skill `DataSet`; whenever a previously hit target dies while the attacker is still alive (not limited to the killing blow), the kill counter increments by 1 and adds into skill damage enhancement: `damage = base × (1 + damage_rate + buff_rate + kills × per_kill_rate) × remaining`. The counter clears when combat ends; during post-outcome drain frames, skills still holding a lock exit and clear the counter on the first non-combat update, while cooled-down skills retain it until final exit.

## Target Unit Filtering

| `mech_type` | Unit List | Meaning |
| ---: | --- | --- |
| `10` | Explicitly listed | Specific units |
| `0` | Empty | All units (e.g., Advanced Offensive Tactics, up to two copies can be held) |
| `1` | Air unit list | Air units |
| `4` | Empty | Ranged units (`UnitEffectTargetType.Ranged`, determined by main skill `!SkillData.isMeleeAttack`; melee `3` is the inverse—among standard units only Rhino and Crawler are melee) |
| `11` | Empty | Non-unit modifiers targeting shields, mines, or flank travel time |

## Non-Unit Specialized Fields

- `energy_shield_rate`: Battlefield shield energy multiplier (Advanced Shield Device `+0.4`; see [contraptions.md](contraptions.md#officer-bonuses));
- `land_mine_rate`: Sentry missile damage multiplier (Advanced Missile Device `+2`; see [contraptions.md](contraptions.md#officer-bonuses));
- `super_deployment_time_rate`: Flank travel time multiplier (Quick Teleport `-0.5`; see [super_deployment.md](super_deployment.md));
- `exp_rate`: Experience gain multiplier, written onto unit cards rather than the units themselves (see [unit_experience.md](unit_experience.md#officer-and-technology-experience-multipliers)).

## Anchors

- Officer overlay writes and aggregation containers: `Officer.AddData`, `MechDataModifer.TryAddCommonData`, `MechDataModifer.AddData`, `SkillDataModifier.AddData`, `DataSet.floatDatas`, `DataSet.intDatas`, `DataSet.floatRateDatas`, `AdditiveDataFloat.Refresh`, `MultiplicativeDataFloat.Refresh`, `DataIntGroup.Refresh`, `DataIntSingleMax.Refresh`, `DataIntSingleMin.Refresh`
- Kill-stacking damage and exit clearing: `SkillDataChangeFloatRate.DamageRateByKillCount`, `DamageProperty.CalculateDamage`, `DamageCalculator.killCount`, `DamageCalculator.AddKillCount`, `DamageCalculator.Clear`, `FightCoreSystem.OnActorHitted`, `FightCoreSystem.AddAttackData`, `FightController.OnActorHitted`, `FightMech.AddKillCount`, `FightSkill.AddKillCount`, `FightSkill.ExitFight`, `SkillManager.Update`
- Target filtering and card experience rate: `UnitUtility.IsEffectTarget`, `UnitEffectTargetType.Ranged`, `SkillData.isMeleeAttack`, `OfficerData.expChangeRate`, `OfficerData.get_ExpChangeRate`, `OfficerData.GetExpChangeRate`

## Unresolved

- "Additive values applied before multiplicative rates" does not yet have a standalone fixture independent of live-game recording; which sub-skills beyond the main skill receive officer modifiers on multi-skill units has not been exhaustively enumerated; cross-channel arithmetic when attack interval is modified simultaneously across channels is not yet closed.
