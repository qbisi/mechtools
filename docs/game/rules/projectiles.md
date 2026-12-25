# Projectiles

This rule describes aiming clamping, homing and offsets, evenly allocated salvos, pre-flight climb, arrival destruction conditions, and weapon indices for standard projectiles. Interactions with shields, interceptors, and map crystals are documented in [contraptions.md](contraptions.md) and [map.md](map.md).

## Aim Point, Homing, and Offsets

- **Range clamping (`CalculateAttackPosition`)**: The first shot of a burst, every shot of a zero-offset burst, and every target of an evenly allocated salvo clamp the aim vector via `FVector3.ClampMagnitude` to "skill range + both radii" (evenly allocated salvos also add `extraSearchRange`; when only one party is airborne, uses the hypotenuse of horizontal range and air altitude; air-only skills use air altitude). Against buildings, the vector is likewise recomputed from live relative positions.
- **Offsets and ordering**: Bursts with `randomTargetRange` draw all offsets up front on windup—single-weapon bursts consume them **last-drawn first**; dual-weapon bursts split offsets left/right across the 3D weapon-to-target line and sort by viewing angle.
- **Live homing toggle**: After climb completes, each frame queries `FightSkill.IsLockTarget` live (reading the current `DataSet`, so disabling a tech mid-fight can turn in-flight projectiles into homing ones while retaining their launch-cached offsets rather than zeroing them). Dead targets are no longer tracked, and the projectile flies to its initial anchor point; zero-offset bursts launch each shot toward the target's position at launch time.
- **Target-domain lock**: On creation, the projectile stores `targetType` (air-only preserves air; otherwise uses the target's `IsFly` at creation, or both domains if targetless) for area splash, unaffected by later target takeoffs or landings; non-splash single-target hits resolve directly against the main target (not invalidated by domain changes, but skipped before shield checks if the target has switched to the shooter's team).

## Evenly Allocated Salvos (`isEvenlyAllocated`)

- During first-shot `Prepare`, queries enemy units, towers, and tree buildings in a `2 × (range + extraSearchRange)` square (all visible, without excluding buildings); if empty, falls back to the original attack target.
- Shuffles with the team's random stream (`ShuffleSync`), distributes projectile counts evenly, assigns remainder shots randomly one by one, and draws per-round offsets via `RandomInsideSphere`.
- Each shot fires at the first live target in the list and rotates it to the back (skipping dead targets, alternating dual weapons); if all targets die, holds `lastAttackPos` and draws a fresh offset on demand (`ProjectileSystem.Create` falls back to the skill's original attack target or lock when null without checking liveness, while climb distance is still measured to `lastAttackPos`).

## Pre-Flight Climb, Out-of-Range Destruction, and Dead-Target Release

- **Pre-flight climb**: Projectiles with `pre_fly_height` first climb vertically at constant speed to `min(pre_fly_height, pre_fly_height × dist_to_aim / range)` (`dist_to_aim` is measured on each projectile's creation from the owner's current position to the aim point without random offset; the final step crosses in a whole step). Projectile speed is the row config value plus skill modifier (e.g., Grenade Launcher `-140`).
- **Uninterrupted bursts**: Target checks are not run mid-burst (if the target walks out of range or firing arc, the burst still finishes and tracks; re-checking resumes the frame after the final shot leaves).
- **Dead-target release**: Non-splash projectiles and `isSimulateMode = true` projectiles destroy themselves directly on arrival if the target is no longer valid (`!IsValidTarget`), dealing no damage, splash, or shield absorption; ordinary non-simulated splash projectiles still detonate in place.
- **Homing max-distance destruction**: Before arriving each frame, `isLockTarget = true` projectiles check whether their 3D distance from the owner exceeds the "both radii + range" recorded at launch (when only one side is **currently** airborne, uses the hypotenuse with `70 m` altitude—so a dead target losing Land Cruiser and reverting to air can shorten the pursuit limit); exceeding it destroys the projectile harmlessly.
- **Weapon indices**: Recordings tag aiming and firing with the build's native weapon indices (e.g., `2` for Hound; `0`, `2` for Sabertooth).

## Anchors

- Projectile initialization, homing, target domain, and arrival checks: `FightProjectile.Init`, `FightProjectile.Update`, `FightProjectile.GetTargetType`, `FightProjectile.PerformDamage`, `FightProjectile.CheckIsHitEnergyShield`, `FightProjectile.CalculateMaxMoveDistance`, `FightProjectile.GameRiver.Fight.IDamageProvider.GetMainTarget`, `FightSkillBase.GetAttackTargetType`, `FightCalculator.IsInRange3D`, `FightActor.IsValidTarget`, `IProjectileDataSource.GetSplashRange`, `IProjectileDataSource.IsSimulateMode`, `FightMech.IsFly`, `FlyTechEffectProvider.DoDeactive`, `FPoint.Sqrt`, `DamagePerformer.Perform`, `DamagePerformer.PerformSingleEffect`
- Climb and range scaling: `ProjectileSystem.Create`, `IProjectileSkillData.GetPreFlyHeight`, `ProjectileFlyData.GetPosition`

## Unresolved

- Fine-grained resolution order when an evenly allocated salvo kills a target on the same frame with remaining projectiles sharing the list, dedicated fixtures where offsets exceed the splash radius causing pure empty detonations, and complete behavior of non-standard projectile subclasses are not yet closed.
