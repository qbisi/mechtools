# Fight Architecture

The target build's combat kernel consists of a set of `FightModule` systems driven by a module manager; all unit stat modifications are applied through source-tagged overlay layers or a separate buff channel rather than mutating shared baseline descriptors. This rule documents the empirical structure of the native module architecture, frame-stepping order, object model, and property channels, separate from the engine-neutral contract in `mechcore/docs/spec/simulation/architecture.md`.

## Native Architecture Overview

```text
              IMatch
                │  owns
                ▼
          IModuleManager ──────────────────────────────────┐
                │  GetModules()                            │
                ▼                                          │
     FightModule (35 systems total)                        │
       Init · OnActive/OnDeactive · OnEnterFight/OnExitFight
       OnFightStart/OnFightEnd · Update · IsStepFinish · Stop
                │                                          │
                │ drives                                   │ owns
                ▼                                          ▼
          FightActor                               Battlefield Objects
       ├── FightMech    (mech unit)              RangeItem · FightEnergyShield
       └── FightCrystal (building/tower/crystal) Projectile · FightInterceptor
                │
                ├── BuffManager   ── aggregates active buffs (Buff)
                ├── DataSet       ── instance overlay tagged by IDataModifier
                └── FightSkill(s) ── each owns a DataSet overriding shared ISkillData
                            │
                            ▼
                     FightProperty
            AttackInterval · AttackRange · Damage · MoveSpeed
            ProjectileCount · ProjectileDuration · …
            cached; invalidated and recomputed by DataSet change listeners
```

## Module Lifecycle and System Inventory

`FightModule` instances are managed uniformly via `IModuleManager.GetModules()`, with lifecycle hooks: `Init(IModuleManager)`, `OnActive` / `OnDeactive`, `OnEnterFight` / `OnExitFight(isInterrupted)`, `OnFightStart` / `OnFightEnd`, `Update`, `IsStepFinish`, and `Stop`.

Native `GameRiver.Fight` contains 35 `FightModule` implementations ending in `System` (25 override lifecycle hooks; the remaining 10 are driven passively by external callers):

```text
AdvancedEnergyShieldSystem  AutoRecoverySystem      BuffSystem
BuildingSystem              BurrowSystem            ClearRangeItemSystem
CloakSystem                 CommanderSkillSystem    DeadEffectSystem
ExpSystem                   ExtraSkillSystem        FightConstructionSystem
FightCoreSystem             FightEffectSystem       FightGroupSystem
FightTeamSystem             InterceptSystem         IterationEffectSystem
LifeChangeEffectSystem      MechGrounpSystem        MineSystem
MoveAbilityRangeItemSystem  MoveAbilitySummonSystem ProjectileSystem
RangeItemSystem             ReactiveArmorSystem     RecoveryEffectSystem
SiegeModeEffectSystem       StealthTechSystem       SummonSystem
SuperDeploymentSystem       SupportUnitSystem       TeamTranslationSystem
TechnologySystem            WreckageRecoverySystem
```

## Per-Frame Stepping and Termination

- `FightingState.Update` drives each logic frame: calls `Update` on every module in order, runs `FightCoreSystem.TryDstroyTower`, then queries `IsStepFinish` on every module. If all modules report finished, combat terminates; otherwise it calls `FightCoreSystem.PreCalculate` to prepare next-frame targeting and `RVOSimulatorFixed.DoFixedUpdate` to advance collision avoidance.
- `FightCoreSystem.Update` runs `GroupUpdate` and calls `TeamUpdate` per team. Before stepping each mech, `TeamUpdate` counts the team's live mechs, then runs self target search, `SkillManager.Update`, and `MotionController.Update` in order. Within a mech, skill decisions precede motion decisions; mechs updated later in the team directly observe same-frame state changes from earlier mechs.
- `FightCoreSystem.IsStepFinish` reports finished once at most one team still has live mechs. Starting the next frame, `TeamUpdate` enters the fight-over state: `SkillManager.Update` stops advancing skill state machines and only calls `FightSkill.ExitFight` on skills that still hold a lock. Mechs attacking energy towers use no special assignment and select towers via ordinary target search (see [combat.md](combat.md)).
- Pre-fight modifiers (officers, technologies, equipment, energy tower skills) are written into overlay layers during native deployment when `MAP_AddUnit` calls `TechnologySystem.AddTechnologyEffect`; unit levels are not written into `DataSet`—instead, `FightMech` binds `IMechLevelData` at construction and `GetBaseLife` / `GetBaseDamage` multiply by the level factor first (see [unit_levels.md](unit_levels.md)).

## Native Object Model

| Native Type | Role |
| --- | --- |
| `FightActor` | Base combat entity with HP, team, bounding box, buffs, and shields |
| `FightMech` | Mech unit owning skills, motion state, and squad membership |
| `FightCrystal` | Building entity: energy tower (`IsTower`, `EnergyTower` / `ResearchCenter`), neutral crystal, or deployable structure (`Special`) |
| `FightTeam` / `FightTeamController` | Single team along with its resources and unit collections |
| `IFightGroup` | Squad group unit |
| `FightSkill` | Single skill channel under an owner, overriding shared `ISkillData` |
| `RangeItem` | Ground terrain zone belonging to its type-specific `RangeItemController` |
| `FightEnergyShield` | Standalone shield entity managed by `AdvancedEnergyShieldSystem` |
| `FightInterceptor` | Interceptor source entity managed by `InterceptSystem` |
| `Projectile` | In-flight projectile entity managed by `ProjectileSystem` |

## Data Layers and Derived Property Channels

`DataSet` maintains three source-tagged (`IDataModifier`) container families indexed by enum (`MechDataChange{Float,FloatRate,Int}` and `SkillDataChange{Float,FloatRate,Int}`):

- `List<DataInt>` (`DataIntGroup` sums all `Int32` values with clamping; `DataIntSingleMax` / `DataIntSingleMin` take the single extremum)
- `List<AdditiveDataFloat>` (`ChangeDataFloat` performs saturating accumulation with `FPoint.Clamp`)
- `List<MultiplicativeDataFloat>` (`ChangeDataFloatRate` splits by sign: positive values sum into `GetDataFloatAddRate`; negative values multiply sequentially starting from Q32.32 `1` into `GetDataFloatReduceRate`)

Single-channel composition is exemplified by `FightMech.CalculateMaxLife`: `(base + Σ value) × (1 + Σ enhance) × Π (1 − impair)`, truncated once toward zero when converted back to `Int32` (see [officer_effects.md](officer_effects.md) for multiplicative impairment stacking). `BuffManager` aggregates active `Buff` instances separately and is never mixed into `DataSet`.

`FightProperty` (`MechPropertyFloat` / `SkillPropertyFloat`) registers change listeners on its dependent overlay indices and recomputes in `Refresh()` when dirtied:

| Property | Read Sources |
| --- | --- |
| `AttackIntervalProperty` | Skill `GetDataFloatAddRate` / `GetDataFloatReduceRate`; `BuffManager` attack interval add/reduce rates; lower-bound clamp `FPoint.Max` |
| `AttackRangeProperty` | Skill `GetDataFloatAddRate` / `GetDataFloatReduceRate`; `BuffManager` range add/reduce rates (no lower-bound clamp) |
| `DamageProperty` | `FightMech.GetBaseDamage`; skill `GetDataFloatReduceRate`; `CalculateBaseDamage` and `CalculateDamage` |
| `MoveSpeedProperty` | `FightMech` add/reduce rates and integer modifier; `DataSet` add/reduce rates; `BuffManager.GetMoveSpeedChangeValue` |
| `ProjectileCountProperty` | `DataSet.GetDataInt` |

## Damage Resolution and Attack-Target Entry Points

- **Damage resolution**: Skills, projectiles, battlefield skills, death explosions, mines, support units, and buildings all implement `IDamageProvider` and route HP deduction on `FightActor` through `DamagePerformer` (`PrepareRangeTargets`, `PerformSingleEffect`, `PerformRangeEffect`).
- **Attack target**: `FightSkill.SearchAttackTarget` takes the lock target and returns an intercepting shield first, next a wall along the path via `WallConstructionTargetChecker`, or otherwise the lock target itself. `SkillAttackableChecker.Check` and `SkillAttackState.CheckAttackable` validate targets in prepare and attack states; a live lock beyond max range always fails and calls `StopAttack`, whereas only falling inside `FightSkill.IsInAttackRange`'s minimum range (`isMissingDistance`) triggers a re-search.

## Anchors

- Per-frame module stepping and termination: `FightingState.Update`, `FightController.AddModules`, `FightModule.Update`, `FightModule.IsStepFinish`, `FightCoreSystem.Update`, `FightCoreSystem.GroupUpdate`, `FightCoreSystem.TeamUpdate`, `FightCoreSystem.TryDstroyTower`, `FightCoreSystem.PreCalculate`, `FightCoreSystem.IsStepFinish`, `RVOSimulatorFixed.DoFixedUpdate`, `SkillManager.Update`, `FightSkill.ExitFight`
- Unit baselines and three overlay container families: `FightMech.GetBaseLife`, `FightMech.GetBaseDamage`, `FightMech.CalculateMaxLife`, `DataSet.ChangeDataFloat`, `DataSet.ChangeDataFloatRate`, `DataSet.GetDataFloat`, `DataSet.GetDataFloatAddRate`, `DataSet.GetDataFloatReduceRate`, `DataSet.GetDataInt`, `AdditiveDataFloat.Refresh`, `MultiplicativeDataFloat.Refresh`, `DataIntGroup.Refresh`, `BuffManager.GetAmplifyDamageAddRate`, `BuffManager.GetAttackIntervalChangeAddRate`, `BuffManager.GetMoveSpeedChangeValue`
- Cached derived property recomputation: `FightProperty.Refresh`, `AttackIntervalProperty.Refresh`, `AttackRangeProperty.Refresh`, `DamageProperty.CalculateDamage`, `MoveSpeedProperty.Refresh`, `ProjectileCountProperty.Refresh`
- Unified damage and attack-target checks: `DamagePerformer.PrepareRangeTargets`, `DamagePerformer.PerformSingleEffect`, `DamagePerformer.PerformRangeEffect`, `FightSkill.SearchAttackTarget`, `FightSkill.IsInAttackRange`, `SkillAttackableChecker.Check`, `SkillAttackState.CheckAttackable`, `SkillAttackState.Finish`, `SkillPrepareState.Update`

## Unresolved

- Exact native cross-channel arithmetic when `AttackIntervalProperty` receives attack-interval modifiers from both the skill and buff channels simultaneously is not yet closed.
- Whether `FightController.AddModules` construction order strictly matches the `Update` call order across all 35 modules has not been verified one by one.
- Underlying enum numeric values for unused indices of `MechDataChange*` and `SkillDataChange*` have not all been mapped.
- Which specific module's `IsStepFinish` owns the extra drain frame after tower collapse or final-round termination is not yet confirmed.
