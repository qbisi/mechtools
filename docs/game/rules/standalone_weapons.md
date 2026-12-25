# Standalone Weapons

This rule describes independent skill batches, angle-limited firing-arc rotation, resting-facing targeting, and turret/movement following rules for `weapons.mode: standalone` units (Mountain, War Factory). Config is in `catalogs/units.json`.

## Independent Main Skill Batch

When `MechData.weaponMode == Standalone`, `FightSkillFactory.Create` constructs a `FightSkillBatch`, creating one independent main skill per weapon (outside any `SkillGroup`, with no group-shared `+10 m` range or sibling-slot exclusion):

- Each weapon independently searches for targets (prepared via `PreCalculate`), locks, bursts, and checks attack angles, firing on its own skill update without waiting for movement to enter attack state.
- Multi-shot bursts skip target checks and quick-switching after the first projectile is fired (`ProjectileMultiAttackPerformer.IsEnableCheckTarget` is true only when `performIndex == 0`), finishing the remaining salvo even if the target dies.
- External aggregate queries return the answer from the first non-null weapon (`GetLockTarget`, `IsAttackTargetInAttackRange`); `RotateWeaponTo` is a no-op, so the motion controller rotates no weapons.

## Firing Arcs and Resting-Facing Targeting

- Each weapon has a `defaultAngle` relative to its mount node (`mechBody` turret on Mountain, root chassis node on War Factory); when both `rotateAngleLeft` and `rotateAngleRight` are non-negative, the weapon is constrained via `RotationLimitFightTransform`, whereas any negative value permits free rotation.
- Each weapon rotates toward its skill lock **after** skill state updates using its own (or unit) turn speed, then clamps via `ClmapRotation` within the firing arc relative to its parent node's **pre-rotation** facing for that tick; attackability checks therefore see the previous tick's weapon facing. Battle-start pre-search (`PresearchTargetController`) searches with the first gun and aligns the unit and all guns to that facing (without setting an attack target; first-tick idle update then checks walls).
- When `useDefaultRotationSearchTarget` is enabled, targeting scores against each gun's **resting default facing**; angle-limited weapons filter out candidates outside the firing arc expanded by half the attack angle on each side (free-rotating weapons do not clip candidates, but still score against resting angle).

## Turret and Movement Control

The turret turns toward the target direction only inside the motion state machine; ownership depends on whether autonomous mech targeting (`isEnableMechSearchTarget`) is enabled:

### Autonomous-Targeting Units (War Factory)

- `MechSearchTargetController.Update` runs before skill updates each tick: it only ticks down cooldown when the first gun is in attack state or the current lock is alive with cooldown remaining; otherwise it re-searches every 11 ticks (scoring directly over the enemy `actors` list order without the spatial tree, preserving list tie order, and falling back to any alive enemy including towers if no valid target exists).
- No main skill overwrites the unit lock; movement and turret follow only the unit's autonomous lock: enters attack state when distance to target is less than `main_range - 1 m` (ignoring lock visibility, so attack state can persist after burrowing) or when any non-idle skill locked to the same target exists; if the target is covered by an energy shield, advances until distance to the shield transform (host for attached shields, zero-radius center for placed shields) is less than main range. Once battle outcome is decided, skills drop their locks while the unit's autonomous lock persists until final exit.

### Non-Autonomous-Targeting Units (Mountain)

- Movement initially binds to the first gun; when a gun finishes searching and the gun currently controlling movement holds no lock, that gun takes over movement control (and publishes its lock).
- Movement, idle fallback (`AutoMoveBehaviour`), and turret rotation all follow the controlling gun's lock and range (including shield attack point); all other weapons fire independently without constraining each other.

## Anchors

- Independent skill batch and bursts: `FightSkillFactory.Create`, `FightSkillBatch.Init`, `FightSkillBatch.GetLockTarget`, `FightSkillBatch.IsAttackTargetInAttackRange`, `FightSkillBatch.RotateWeaponTo`, `FightSkillBatch.GetSkills`, `FightSkillBatch.SearchLockTarget`, `FightSkill.GetAttackRange`, `FightSkill.CanStartAttack`, `SkillIdleState.TryPerform`, `SkillIdleState.TryStartAttack`, `ProjectileMultiAttackPerformer.IsEnableCheckTarget`, `SkillAttackState.Update`
- Firing-arc rotation and resting-facing targeting: `FightWeapon.rotateType`, `SkillData.weaponMountNode`, `SkillData.extraWeaponRotateSpeed`, `RotationLimitFightTransform.RotateTo`, `RotationLimitFightTransform.CalculateDefaultRotation`, `RotationLimitFightTransform.CalculateRotationRange`, `FightUtility.ClmapRotation`, `FightSkill.Update`, `FightSkillBase.IsUseDefaultRotationSearchTarget`, `ScoreRatingTargetSelector.Selector.CalculateRotationData`, `FightCoreSystem.PreCalculate`, `PresearchTargetController.SearchTarget`, `FightMech.UpdateRotation`
- Turret, movement control, and autonomous targeting: `MotionAttackState.AttackRotate`, `MotionAttackState.Update`, `MotionMoveState.Update`, `MotionController.CalculateTargetDirection`, `MotionController.SetAttacker`, `MotionController.ChangeToAutoMove`, `AutoMoveBehaviour.GetTargetPosition`, `AutoMoveBehaviour.IsActive`, `AutoMoveBehaviour.IsIdle`, `AutoMoveBehaviour.IsLockTargetInTouchRange`, `FightMech.RotateBodyTo`, `FightMech.SetMotionAttackerAfterSkill`, `FightMech.SetAttacker`, `FightMech.ChangeLockTarget`, `FightSkill.SearchLockTarget`, `FightSkill.ChangeLockTarget`, `FightSkill.ExitFight`, `FightSkill.GetLockTarget`, `MechSearchTargetController.Update`, `MechSearchTargetController.SearchLockTarget`, `OpponentController.actors`, `SearchTargetController.CanStartSearch`, `MechData.isEnableMechSearchTarget`, `IAttacker.IsActorInAttackRange`, `IAttacker.IsAttackTargetInAttackRange`, `SkillStateController.IsIdleState`, `FightCalculator.IsActorInEnergyShield`, `FightEnergyShield.GetFightTransform`, `FightTransform.Distance2D`, `FightTransform.radius`

## Unresolved

- The exact source path for Mountain multi-gun movement-control handoff (especially whether it shares the takeover logic in `extra_weapons.md`) still needs verification.
- Whether War Factory's autonomous targeting relies on tick-start prepared coordinates within the same tick, as well as Mountain/War Factory-specific technologies and arc-modifying equipment, have not yet been covered.
