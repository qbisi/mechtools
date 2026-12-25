# Travelling Units (Super Deployment)

Squads deployed on the two flanks start combat in the travelling state: on tick 1 they already stand at their deployment coordinates with reduced starting HP, heal once per second, and arrive simultaneously when travel time expires. Before arrival they can be targeted and killed, but take no actions themselves. Constants `superDeploymentLifeRate` (`0.4`) and `superDeploymentTravelTime` (`8 s`) are in `catalogs/constants.super_deployment`.

## Present on Field Without Updating

- Travelling units count as alive in `FightTeam.activeMeches` from battle start, can be targeted and killed by enemies, and run battle-start pre-search to acquire an initial lock (though an attack target is searched only on the first update after arrival).
- `FightCoreSystem.TeamUpdate` skips `FightMech.Update` for `IsSuperDeployment` units (including during post-decision drain until final `ExitFight` clears locks and exits state): skills neither search, fire, nor cool down; movement does not advance; buffs do not tick; and no RVO agent exists (`MotionController.EnterFight` skips `RVOControllerFixed.Active`, so other units walk straight through them). When combat pauses briefly for pending summons, their drawn attack interval is not reset, and the travel clock still ticks once per frame.

## Reduced Starting HP, Periodic Healing, and Synchronized Arrival

`SuperDeploymentController.EnterTravel` sets initial HP to `trunc(max_life × superDeploymentLifeRate)` (Q32.32 product truncation). Each team has one controller, updated in order after `InterceptSystem`:

1. Adds the logic tick duration to both `travelTime` and `recoveryTime`;
2. When `recoveryTime >= 1 s` (`FPoint.op_GreaterThanOrEqual`, with 43-raw tolerance), subtracts `1 s` and heals all alive travelling units by `max_life × (1 - rate) / travelTime` (since 20 ticks = `1 s - 16 raw`, the first two heals land on ticks 20 and 40, the third on tick 61, and the 8th coincides with arrival on tick 161);
3. When `travelTime >= TravelTime()`, `FinishTranvel` iterates the list in order to activate movement first (creating RVO agents that experience the zero-coordinate [first tree](rvo.md#first-tree)) and then exit the travelling state. `TravelTime() = base × (1 + superDeploymentTimeChangeRate)`; Quick Teleport writes `-0.5` to halve travel time (two copies do not stack).

Units killed mid-travel are removed via `OnMechDead` after that tick's travel update; however, `FinishTranvel` processes the entire remaining list, so a unit reduced to 0 HP on the arrival tick still exits travelling first before running its death callback (regular units deactivate effects after `DeadEffectSystem.Update` death callbacks, while summoned units deactivate inside `FightMech.OnDead`). Battle can end directly with units still travelling; on early battle exit, `OnExitFight` calls `ExitTravel`, activating effects without activating movement (processed under current team ownership, including units mind-controlled mid-travel).

## Pre-Battle Modifiers and Arrival Activation

- **Static stat modifiers**: Officers, technologies, equipment, and tower skills are applied normally via `AddData` during setup (without distinguishing travelling state), so both reduced starting HP and periodic heals use the modified max HP.
- **Effects gated by `ActiveCheck` are deferred until arrival**:
  - On flank placement, `OnEnterSuperDeployment` calls `DeactiveEffect` to deactivate effects, and `ActiveEffect` enables them together on arrival;
  - Domain-targeting technologies (`SearchTargetSpecificProvider`) remove their specialized range/score bias during travel and fall back to `Normal` targeting, restoring `DistanceIntensify` on arrival;
  - Extra weapons do not update while travelling regardless of on/off state and behave identically upon arrival, so recordings ignore skill state during travel (`mechcore/docs/spec/mcfr/mcfr.md`);
  - Production lines (`SupportUnitProvider`) are disabled during travel while their timer keeps ticking, spawning the first wave on the arrival tick (tick 161);
  - Attached Barriers (`AdvancedEnergyShieldProvider`) stay inactive with empty energy during travel and activate at full energy on arrival, ordered behind existing allied shields; if EMP-disabled on arrival, they still activate at full energy first and then have their energy saved by disablement, restoring once EMP ends;
  - Personal shields and auto-recovery (`EnergyShieldProvider`, `AutoRecoveryEffectProvider`) stay off during travel and turn on at full shield / restart their timer on arrival.

## Anchors

- Travel skip and deferred RVO activation: `FightCoreSystem.TeamUpdate`, `FightMech.IsSuperDeployment`, `MotionController.EnterFight`, `RVOControllerFixed.Active`, `FightController.AddModules`
- Reduced HP, healing, arrival, and death/exit: `SuperDeploymentController.EnterTravel`, `SuperDeploymentController.Update`, `SuperDeploymentController.TravelTime`, `SuperDeploymentController.FinishTranvel`, `SuperDeploymentController.OnMechDead`, `SuperDeploymentSystem.OnExitFight`, `SuperDeploymentController.OnExitFight`, `SuperDeploymentController.ExitTravel`, `DeadEffectSystem.Update`, `FightMech.OnDead`, `FightMech.IsSummonMech`
- Effect deactivation and arrival activation: `EffectProvider.AddEffect`, `EffectProvider.ActiveCheck`, `EffectProvider.IsLockedEffect`, `BattleSystem.OnEnterSuperDeployment`, `FightEffectSystem.DeactiveEffect`, `FightEffectSystem.ActiveEffect`, `ExtraSkillProvider.DisableSkill`, `SearchTargetSpecificProvider.DoDeactive`, `SearchTargetSpecificProvider.DoActive`, `FightSkill.ChangeSearchTargetType`, `SupportUnitProvider.Deactive`, `SupportUnitProvider.Active`, `SupportUnitSystem.Disable`, `SupportUnitSystem.Enable`, `AdvancedEnergyShieldProvider.DoDeactive`, `AdvancedEnergyShieldProvider.DoActive`, `AdvancedEnergyShieldSystem.ActiveEnergyShield`, `FightEffectMananger.ActiveEffect`, `FightEffectMananger.RefreshOtherEffect`, `AdvancedEnergyShieldProvider.DisableEffect`, `AdvancedEnergyShieldProvider.EnableEffect`, `AdvancedEnergyShieldController.Disable`, `AdvancedEnergyShieldController.Enable`, `EnergyShieldProvider.DoDeactive`, `EnergyShieldProvider.DoActive`, `AutoRecoveryEffectProvider.DoDeactive`, `AutoRecoveryEffectProvider.DoActive`, `AutoRecoverySystem.RemoveMech`, `AutoRecoverySystem.AddMech`

## Unresolved

- Exact ordering criteria for both teams' travelling units in their lists (beyond identity order matching current recordings) and arrival behavior of untested generic `EffectProvider` subclasses have not been individually verified.
