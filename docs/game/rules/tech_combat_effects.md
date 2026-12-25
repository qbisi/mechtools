# Combat-Effect & Targeting Technologies

This rule documents specialized technologies that alter damage or target selection on hit, kill, death, or targeting: dead-line execution, percentage additional damage, chain bounces, kill-explosion, dead-explosion, fire and dead acid, and highest-HP-first targeting. See [technology_effects.md](technology_effects.md#switched-off-technologies) for switched-off technology behavior.

## Dead-Line Execution (Culling Rounds)

`DeadLineEffectProvider` registers a pre-hit callback (`PerformPreHitEffect`) on the main skill, running before damage and shield resolution: for an alive non-structure unit, if current HP `<= GetDeadLineValue(level)` with no remaining personal shield (unless the row sets ignore-shield) and the attacker is not tech-disabled, all remaining HP is deducted directly as a self-kill (ignoring damage reduction, shields, and stealth), skipping normal hit damage; the attacker is credited with actual HP lost while the victim records incoming damage equal to the dead-line threshold, with no skill or projectile attribution.

## Percentage Additional Damage (Ionization)

`AdditionalDamageProvider` registers a hit callback on the main skill (and extra skills when `extraSkillEffect` is set): after a primary hit (excluding secondary damage), calls `FightActor.OnHitted` on still-alive hit targets to deal `trunc(remainingLife × rate)` sourceless damage. This damage ignores incoming damage multipliers and armor, drains personal shield before HP, and dispatches no hit event (not recorded in damage logs or stats).

## Chain Bounce (Iteration Hit)

- **Tracking and launch**: After a primary hit from the main skill (including each slot of Raiden's group), `IterationHitEffectProvider` records hit targets in the unit's `FightMechIgnoreTargetManager`; if that skill currently has no active chain, it starts a delayed `GRTimer` (0.2 s) at the impact position.
- **Random bounce**: When the timer fires, enumerates fully visible enemy units and defensive walls within 60 m edge-to-edge (excluding towers and non-wall `FightCrystal` objects such as interceptors), preferring to draw one candidate via the caster's team RNG stream from unignored targets within 25 m (widening to 60 m if none exist), and resolves `trunc(currentSkillDamage × PowFastest(rate, hop))` via `DamagePerformer.Perform` as a main-skill hit (can trigger hit callbacks but does not start a new chain). Ends upon reaching max hops or finding no valid target; once all skill chains on the unit finish, clears the ignore table.
- **Host death**: `SkillManager.ExitFight` immediately clears the ignore table without cancelling pending bounce timers, so a pending chain after the host dies can hit previously struck targets again.

## Kill-Explosion (Wreckage Detonation)

After a main-skill primary hit, `KillExplosionEffectProvider` iterates hit units in hit order (skipping non-units): for each unit that is dead and killed by this unit, splashes both enemies and allies at the death point in the victim's domain (air splashes air only, ground splashes ground only; benefits from allied tower-down buff multiplier, no skill attribution); iteration terminates immediately upon encountering the first unit that is still alive or killed by someone else, so subsequent dead units do not detonate.

## Dead-Explosion (Final Blitz)

`DeadExplosiveTech` attaches via `DeadEffectProvider` to `DeadEffectSystem`'s explosion controller: on death, deals damage at the death point to hostile and friendly objects (`enableFriendlyFire`) in the unit's attackable domain within `unitRadius + range`; Final Blitz uses `explosiveDamageCondition = 1` (max HP at death × multiplier) and leaves no terrain; targets killed in a chain reaction detonate on the same tick. The generic controller re-checks `IDeadEffect.IsTechnologyEffect` and `IsTechnologyDisabled` at execution time, so a lethal EMP hit that queues death and then applies EMP still suppresses detonation.

## Main-Skill Fire and Dead Acid (Fire & Dead Acid)

- **Main-skill fire (`FireIntensifyTech`)**: Writes level-indexed `fire_range` and `fire_life_time` into the unit's `DataSet` (rejected if coexisting with a fire-spawning extra weapon). Every main-skill primary hit (including empty-ground impacts, excluding secondary damage, tech-disabled state, or when the current main target is airborne) calls `RangeItemSystem.AddItem` to spawn ground fire. If the lock target is on a different team from the first hit unit (or there is no lock) and the main skill holds a shield target, projects the fire point onto the shield surface (if no shield and a lock target exists, uses the lock target's position); host death `ExitFight` clears the shield cache, so in-flight projectiles afterward land at the actual hit point.
- **Dead acid (`DeadAcidRangeItemTech`)**: `DeadEffectSystem` runs strictly in **Buff → Acid → Explosion → Summon → Rebirth** order before `OnDead`. A landed unit dying while not tech-disabled spawns infinite-duration single-round acid for its current team at the death point (same source as battlefield skill acid).

## High-HP-First Targeting (Fortified Target Lock)

When active, `SearchTargetModifyTech` switches the main skill's selector to `LifePriorityTargetSelector` (not `ScoreRatingTargetSelector`, so it bypasses tick-start preparation and runs live `Select`): from filtered candidates within `[minRange, range]` edge-to-edge, selects the subset tied for highest current HP and passes them to the underlying scorer; if no target is in range, falls back to all candidates. Reverts to `Normal` when tech-disabled.

## Anchors

- Dead-line and additional damage: `DeadLineEffectProvider.RegisterMechEventInternal`, `DeadLineEffectProvider.PerformPreHitEffect`, `DamagePerformer.PerformHitTargetEffect`, `DeadLineTech.GetDeadLineValue`, `AdditionalDamageTech.GetReduceLifeRate`, `AdditionalDamageProvider.PerformHitEffect`, `FightActor.OnHitted`, `FightMech.OnHitted`, `FightEffectMananger.Sort`
- Chain bounce: `IterationHitEffectProvider.PerformHitEffect`, `HitEffectControl.Init`, `IterationEffectSystem.IsIteration`, `FightMechIgnoreTargetManager.AddIgnoreBySkillHit`, `FightMechIgnoreTargetManager.OnExitFight`, `SkillManager.ExitFight`, `SkillDamageProvider.CalculateDamagePosition`
- Kill-explosion and dead-explosion: `KillExplosionTech.GetExplosionDamage`, `KillExplosionEffectProvider.DoEnableEffect`, `KillExplosionEffectProvider.DoDisableEffect`, `KillExplosionEffectProvider.PerformHitEffect`, `KillExplosionEffectProvider.KillExplosionDamageProvider.GetDamage`, `KillExplosionEffectProvider.KillExplosionDamageProvider.GetTeamController`, `KillExplosionEffectProvider.KillExplosionDamageProvider.GetEffectTargetType`, `KillExplosionEffectProvider.KillExplosionDamageProvider.GetTargetType`, `KillExplosionEffectProvider.KillExplosionDamageProvider.GetSplashRange`, `KillExplosionEffectProvider.KillExplosionDamageProvider.CalculateDamagePosition`, `KillExplosionEffectProvider.KillExplosionDamageProvider.DispatchHitDamageEvent`, `SkillManager.AddHitEffect`, `FightActor.ReduceLife`, `FightActor.IsAlive`, `DeadExplosiveTechnologyData.GetRange`, `DeadExplosiveTech.GetDamageMultiplier`, `DeadExplosiveController.PerformDeadEffect`, `DeadExplosiveDamageProvider.GetDamage`, `FightActor.lifeGauge`, `IDeadEffect.IsTechnologyEffect`, `FightMech.IsTechnologyDisabled`, `DeadEffectController.IsAvaliable`, `ExplosionSkillData.IsTechnologyEffect`
- Fire, dead acid, and high-HP targeting: `FireIntensifyTechnologyData.GetRange`, `FireIntensifyEffectProvider.AddEffect`, `IHitEffectPerformer.PerformHitEffect`, `GroundFireController.GetFireMech`, `RangeItemSystem.AddItem`, `MechDataModifer.AddData`, `FightSkill.ExitFight`, `DeadEffectSystem.Init`, `DeadEffectSystem.Update`, `DeadAcidRangeItemController.PerformDeadEffect`, `DeadAcidRangeItemTech.GetRangeItemRange`, `DeadAcidRangeItemTech.GetRoundDuration`, `DeadAcidRangeItemTechnologyData.PreProcess`, `DeadEffectProvider.DisableEffect`, `DeadEffectProvider.EnableEffect`, `SearchTargetModifyTech.GetSearchTargetType`, `SkillSearchTargetProvider.DoActive`, `FightSkill.ChangeSearchTargetType`, `SearchTargetController.Change`, `LifePriorityTargetSelector.Select`, `FightTransform.Distance2D`, `MainSkillSearchTargetController.PrepareSearch`, `SkillSearchTargetController.PerformNormalSkillSearch`

## Unresolved

- Subtle cooldown-state differences on remaining enemy towers after a chain kills the last enemy unit, Raiden chain targeting drift over Crawler swarms directly underneath, chain rejection boundary when bouncing into non-host shielded targets, and kill-explosion branches involving tower-down buffs, recovery, chained detonations, post-death in-flight rockets, and explosion kills ordered after acid have not yet been fully pinned against live captures.
