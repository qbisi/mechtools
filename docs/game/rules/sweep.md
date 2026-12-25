# Sweep

Sweep (`FightSweepSkill` / `SweepAttackPerformer`, exemplified by Abyss's main skill) projects a segmented damage strip across the target, advancing segment by segment at a fixed interval. Config parameters are in `catalogs/units.json` (`units.abyss.attack.path`); Abyss's weapon rests forward with no independent rotation transform (`FightWeapon.rotateType`).

## Strip Geometry and Direction Alternation

The strip is determined when attack wait finishes and first-tick preparation runs (`FirstPrepare` → `CreateAttackArea`):

- **Center and direction**: Centered on the structure if the actual attack target is a structure, otherwise on the lock target; if the sweep does not pierce shields, the lock target is inside an enemy shield, and the shield center is closer, the center switches to the shield center, while **strip direction is still computed along the line from the original target to self** (shifting the center does not rotate direction). If the original target's horizontal coordinates coincide exactly with self, direction falls back to `-FightTransform.GetLookDirection`. Enabling `isPerpendicular` rotates direction by 90°.
- **Even/odd alternation and count reset**: When `SkillAttackController.totalAttackCount` (incremented on each `PerformAttack`) is even, the sweep runs in the reverse direction. Leaving attack state does not reset this count; however, `EnterFight` / `ExitFight` calls `ResetInFightAttackData` to zero it (if combat briefly pauses for pending summons causing the skill to exit, it resumes from the initial direction).
- **Segmentation**: The strip of length `length` and width `width` is divided evenly into `damage_times` `LineRange` segments.

## Segment Progression, Target Tree, and Hit Caps

- After `damage_delay`, the next segment strikes every `damage_interval` (for Abyss, 1 segment every 2 ticks, 20 segments total). Each strike area covers from **the previous segment's start to the current segment's end**.
- **Target-tree coarse filter**: First queries the enemy `FightQuadtree` with `LineRange` (`IsLinePassThroughRect` converts slope and intercept to integers before checking corners); units inside unhit tree nodes never enter candidates even if their circle geometrically intersects the strip.
- **Domain and radius hit caps**: Hits only enemies in the same domain (air/ground) as the target aimed at when the sweep began; once a unit has been hit, it can be hit again only if **its hit count is below the cap for its radius** (`GetMaxDamageTimesByRadius` looks up the first entry in `hit_caps` with `>= radius`, or uncapped if larger than all entries) and it **intersects only the new current segment (not the previous segment)**.
- **No interruption**: A sweep neither aborts when the target dies nor performs target checks while active (continuing to face the dead target while movement stays idle); target checks resume on the tick after the final segment strike and release the dead lock.

## Shield Interaction

For sweeps that do not pierce shields:
- **Range check**: When the lock target is inside a shield, the target is considered in range if either the lock target or the shield center is in range; once the shield breaks, range is measured to the lock target.
- **Shield interception**: If the start, midpoint, or end of the current strike area (**at the target domain's altitude**, using `IFightSetting.GetAirHeight` for air rather than flattening to ground) falls inside an enemy shield (including Barrier) that does not contain the caster, that segment damages only the shield and harms no units; otherwise shield-protected units are skipped.

## Sweep Technologies

`SweepSkillIntensifyTech` (such as Abyss's Vertical Sweep) dynamically modifies strip length, width, perpendicularity, reversal, and alternation disablement via `SweepSkillIntensifyEffectProvider` (Vertical Sweep switches to a unidirectional sweep along the target line with increased damage). When the technology is disabled, `TryApply(false)` restores baseline values, and re-enabling reapplies them; an in-progress sweep reads the updated values starting on the next tick.

## Anchors

- Strip geometry, coincident-position facing fallback, and segment intersection: `FightSweepSkill.CreateAttackArea`, `FightTransform.GetLookDirection`, `FQuaternion.AngleAxis`, `FQuaternion.op_Multiply`, `LineRange.Overlaps`, `LineRange.Contains`, `RectRange.Contains`, `FightUtility.CalculateIsDistanceFromPointToLineBiggerThanValue2D`, `FightUtility.IsLinePassThroughRect`, `FightUtility.CalculateIntersection`
- Segment progression, counts, and radius hit caps: `SweepAttackPerformer.Start`, `SweepAttackPerformer.FirstPrepare`, `SweepAttackPerformer.TryPerformEffect`, `SweepAttackPerformer.Perform`, `SweepAttackPerformer.IsInterruptedByInvalidTarget`, `SweepAttackPerformer.IsEnableCheckTarget`, `SweepSkillData.GetMaxDamageTimesByRadius`, `DamageEffect.PerformInRange`, `RangeTargetCalculator.CalculateRangeActorsInFightRangeInternal`, `SkillAttackController.PerformAttack`, `SkillAttackController.ChangeToNextPhase`, `SkillAttackController.ResetTotalAttackCount`, `SkillAttackController.totalAttackCount`
- Shield altitude interception, technology overrides, and weapon rotation: `FightSweepSkill.CheckIsLockTargetInEnergyShield`, `SkillAttackRangeChecker.IsAttackTargetInAttackRange`, `FightCalculator.IsFightRangeInEnergyShield`, `IFightSetting.GetAirHeight`, `FightCalculator.IsActorInEnergyShield`, `FightSkill.IsActorProtectedByEnergyShield`, `SweepSkillIntensifyEffectProvider`, `FightSweepSkill.ChangeLength`, `FightSweepSkill.ChangeWidth`, `FightSweepSkill.ChangePerpendicular`, `FightSweepSkill.ChangeReverse`, `FightSweepSkill.ChangeDisableDirectionChange`, `FightWeapon.rotateType`

## Unresolved

- Whether repeated sweep hits on a shield are subject to radius hit caps, sweep technologies with non-zero `damage_delay`/reversal/size changes, and multi-target hit ordering within a single segment have not been individually verified in the current build.
