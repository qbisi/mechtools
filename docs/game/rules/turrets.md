# Turrets

This rule covers targeting, rotation, magazine reloading, firing, and modifier-immunity rules for the two placeable attack constructions in standard 1v1 layouts (Rapid-Fire Turret and Anti-Armor Turret, both with 0 base windup and ground-only targeting); see [constructions.md](constructions.md) for construction entities and wall blocking, and `catalogs/maps.json` (`constructions`) for data.

## Construction Skill Model & Immediate Targeting

- `FightConstruction.Update` runs only `ConstructionSearchTargetController` and `SkillManager` in sequence (no motion state machine, no independent body rotation); only constructions with `IsEnableSearchTarget` true search for targets (the construction's own lock does not drive firing; weapons follow the skill's own lock).
- **No start-of-frame pre-calculation**: `FightCoreSystem.PreCalculate` prepares only unit skills, not constructions; turret targeting therefore always uses **live positions at update time** (the side updated second can lock onto enemy units that walked into range on the same frame).
- **Firing-arc window penalty**: In `CalculateScore`, turret skills use a window of "current weapon facing ± attack half-angle (20°)" (wrapping across 0°); in-range candidates outside this window incur the same out-of-range penalty (normal unit targeting uses the full `0..360°` circle).
- **Independent weapon rotation**: Turret skills use `Standalone` weapon mode and turn toward the locked target at construction `rotate_speed` **after** the skill state update, so this frame's firing-arc check sees the previous frame's facing. When the locked target is within range edge-to-edge and within the firing arc, the skill enters attack state and fires its first shot on the next frame.

## Initial Fight-Start Facing

At fight start, `BattleSystem.OnFightStart` initializes facing for each non-blocking construction via `TerritoryManager.RefreshConstructionDirection`: it first sets the team's attack facing (`PlayerTerritory.GetAttackFacing`), then uses `UnitDirectionCalculator.Calculate` with `ScoreRatingTargetSelector` to pick the highest-scoring eligible enemy target and **assigns the angle directly** (bypassing `RotateTo` turn-rate limits, and syncing weapon facing immediately):

- **Eligible targets**: Enemy Energy Towers, non-blocking attackable constructions (turrets, excluding walls), and enemy ground-targetable old units satisfying `MechTeam.IsOldUnit` (`roundCount > 0`; units bought or reinforced in the current round and Round 1 starting squads are not old units).
- **Prepared position (`recordPosition`)**: Distance and angle calculations read the target's `FightTransform.recordPosition`—retained old units are scored at their start-of-round position even if repositioned during deployment; squads granted by officers at round start are `IsOldUnit`, yet their `recordPosition` remains at board origin `(0, 0)`, causing turrets to face map center; squads restored from snapshots use their actual positions.

## Magazine, Random Interval, Fast Retargeting & Attribution

- **Random interval**: Drawn from the owning team's RNG stream (once on fight entry, once per shot, ordered after all allied units); the range mask keeps the highest power-of-2 bit (e.g., range `2`).
- **Magazine & reload**: Starts full at fight start; on the frame after the final shot is fired, enters `SkillReloadingState` (preserving lock, counting reload in whole frames, without rolling RNG), returns to Idle upon completion, re-enters Attack, and fires on the next frame, yielding a cross-reload interval of `reload_frames + 3`.
- **Fast retargeting & projectiles**: If the locked target dies or leaves range, `SkillAttackableChecker` re-searches immediately; leaving the firing arc ends the attack. Projectiles launch from the turret center at ground height, dealing construction damage and skill splash attributed to that construction.
- **Immune to officers/techs/tower skills**: Constructions use a separate `ConstructionEffectMananger` that loads only their own primary skill and receives no unit-level officers, technologies, or tower skills; however, they are affected by their own team's tower-loss debuff (see [towers.md](towers.md#buildings-under-tower-loss-debuff)).
- **Normal unit semantics when targeted**: Attackers locked onto a turret perform normal attack completion/re-search when the turret is destroyed (unlike wall blocks acting as en-route obstacles); beams that destroy a locked turret switch to Idle on the same frame.

## Anchors

- Construction update, immediate targeting & fast retargeting: `FightConstruction.Update`, `ConstructionData.IsEnableSearchTarget`, `FightCoreSystem.PreCalculate`, `SkillStateController.PreCalculate`, `SuperDeploymentSystem.IsTravelling`, `SkillIdleState.TrySearchLockTarget`, `SkillIdleState.TryStartAttack`, `FightSkill.Update`, `SkillAttackAngleChecker.IsActorInAttackAngle`, `SkillAttackableChecker.Check`, `SkillAttackableChecker.CheckWhenLoseTarget`
- Initial fight-start facing & old-unit filtering: `BattleSystem.OnFightStart`, `TerritoryManager.RefreshConstructionDirection`, `FightConstruction.UpdateRotation`, `PlayerTerritory.GetAttackFacing`, `UnitDirectionCalculator.Calculate`, `UnitDirectionCalculator.CalculateMechDirection`, `UnitDirectionCalculator.GetTargetsNormal`, `FightSkill.SelectTarget`, `ScoreRatingTargetSelector.Select`, `GroupManager.GetOpponentGroups`, `FightTeam.PrepareActors`, `OldMechTargetFilter.Check`, `AttackTargetFilter.Check`, `FightCalculator.IsValidTarget`, `UnitSystem.OnEnterDeployment`, `MechTeam.AddRoundCount`, `MechTeam.IsOldUnit`, `UnitOfficerController.AddExtraUnit`, `PlayerSnapshotController.ApplyUnitSnapshot`, `OfficerSystem.ActiveOfficerEffect`, `DistanceInPrepareCalculator.Calculate`, `AngleInPrepareCalculator.Calculate`, `FightTransform.recordPosition`, `FightTransform.GetRecordPosition2D`, `CardElement.RecordDataWhenEnterDeployment`, `CardElement.GetRecordMapElement`
- Construction effect isolation: `BattleSystem.RecordFightEffect`, `FightEffectSystem.AddProviderDataSource`, `TeamFightEffectManager.AddProviderDataSource`, `TeamFightEffectManager.CreateConstructionEffectMananger`, `FightEffectSystem.AddConstructionProviderDataSource`, `BattleSystem.OnPlayerReleaseConstruction`

## Unresolved

- Exact write site leaving officer-granted squads' `recordPosition` at the origin, vertical-facing branches inside defensive regions (`GetTargetsInRegion`), construction skills with non-zero windup/burst/cooldown, the purpose of the construction's own lock, whether Attack state resets or decrements the search timer, and whether `>= 360°` attack angles disable angle checks remain unresolved.
