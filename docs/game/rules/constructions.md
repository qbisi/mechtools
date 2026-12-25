# Constructions

This rule describes combat entity splitting, collision, and wall-blocking fire rules for layout-placed defensive constructions (Defensive Wall, Anti-Armor Turret, Rapid-Fire Turret; configured in `catalogs/maps.json` `constructions`). Turret weapon logic is covered in [turrets.md](turrets.md).

## Entities, Positioning, and Footprints

- A single `constructions` placement spawns `count` independent `FightConstruction` objects (5 separate segments for Defensive Wall, 1 object for a turret). Each segment holds its configured HP and `2 × radius` bounding box independently and is tagged `BuildingType.Special` in recordings (type must be inferred from layout position, HP, and dimensions).
- The 5 segments of a Defensive Wall are arranged laterally along the placement `z` axis spaced `12 m` apart (middle segment at the placement center, total span `48 m`, smaller than the `60 m` deployment footprint); turrets sit at the placement center. Deployment footprints (`10 × grid_column/row_count`) differ from combat hitboxes.

## Wall Collision, Destruction, and Interruption

- **Allies pass through, enemies are blocked**: Friendly units pass straight through walls (though wall segments still occupy slots in their 20-neighbor RVO quota before skipping VO); enemy units treat each segment as an immovable obstacle registered by `pathfinding_collider_priority` and stop to attack it (damage to one segment does not spill over to adjacent segments).
- **Destruction immediately aborts attacks**: `SkillAttackState.CheckAttackable` returns failure immediately when the raw `FightConstruction` attack target is destroyed (without attempting a fast retarget search; if actually firing at a shield, the raw construction target is null and does not trigger immediate failure), clearing lock via `StopAttack` and re-searching after cooldown.
- **Rotation and range retention**: After the destruction tick, unit movement and turret rotation (`CalculateTargetDirection`) turn immediately toward the surviving locked target behind the wall because `TryGetValidAttackTarget` returns null; however, attack-state motion stays in the attack state as long as the destroyed segment's former position remains in range (if pushed out of range it switches to moving, and upon re-entering range it does not rotate on the state-entry tick).
- **Invalid lock interrupts wall fire**: Except for self-splash, sweep, and shield targets, execution validates the **locked target** beforehand: a burrowed or stealthed lock interrupts normal strikes and the first shot of a projectile volley (in-progress bursts continue); the first projectile shot also requires the lock to be alive and normally visible (disappearing or stealthing interrupts it as well).
- **Event ordering**: Destroyed constructions emit `building_destroyed` together after all projectile resolutions on that tick (`damage` → all `projectile_removed` → `building_destroyed`).

## Line-of-Fire Wall Blocking (`WallConstructionTargetChecker`)

Walls have `enableSearchTarget = false` and are never actively locked by targeting; they become the **attack target** only in `FightSkill.SearchAttackTarget` when blocking the line between attacker and target (applies only to ground-capable skills with `IsGroundAttack` and filters only `IsEnableBlock` constructions; turrets do not block):

1. Filter alive enemy blocking constructions whose edge-to-edge distance is within skill range (including `+10 m` for grouped child slots) and center distance is at least `min_range`;
2. Run native fixed-point segment/circle intersection (effective width roughly `11.5 m`; 64-bit wraparound in `FPoint.op_Multiply` on very long diagonals can produce hits outside the strip) and pick the closest to the attacker;
3. When the locked target is covered by a shield, trace the line to the shield center instead and skip segments located inside that shield. The `nearestWall` cache clears before each tick's skill update and is reused for the remainder of that tick once populated.

- **Independent weapons and grouped behavior**:
  - Autonomous-targeting independent weapons (War Factory) also overwrite their **locked target** with the blocking wall (idle updates check existing lock liveness and search first, then check blocking walls; if autonomous search finds no regular candidates, it falls back to the full alive list including walls).
  - In grouped skills, each slot checks its own blocking segment independently; only a fusillade (`IsFusillade`) core propagates a found segment to sibling slots (shared-target groups all fire at that segment; non-sharing groups keep their original targets intact).
- **Splash and battle skills**: Area splash against a wall or unit hits all enemy units and constructions within radius in the target tree; battle skill strikes and air-drops likewise damage constructions (see [battle_skill.md](battle_skill.md#damage-strikes-and-air-drop-shields)).

## Anchors

- Construction creation, types, and collision data: `FightConstructionSystem.Create`, `GroupConstructionManager.CreateConstruction`, `FightController.CreateFightConstruction`, `ConstructionData.enableSearchTarget`, `BuildingData.EnableCollision`, `BuildingType.Special`
- Wall blocking, per-tick caching, and grouped propagation: `FightSkill.SearchAttackTarget`, `FightSkill.GetAttackRange`, `SkillSearchTargetController.SearchTargetShield`, `WallConstructionTargetChecker.CheckWallConstruction`, `WallConstructionTargetChecker.GetNearestWall`, `WallConstructionTargetChecker.CheckWallConstructionForGroupedSkill`, `FightEnergyShield.GetFightTransform`, `FightCalculator.IsActorInEnergyShield`
- Destruction termination, interruption checks, and motion rotation: `SkillIdleState.TryPerform`, `SkillIdleState.TrySearchLockTarget`, `SkillIdleState.CanStartSearchTarget`, `FightSkill.CanStartSearchTarget`, `SearchTargetController.CanStartSearch`, `SkillAttackState.CheckAttackable`, `SkillAttackableChecker.Check`, `FightSkill.StopAttack`, `AttackPerformer.Update`, `AttackPerformer.IsInterruptedByInvalidTarget`, `ProjectileMultiAttackPerformer.IsInterruptedByInvalidTarget`, `SweepAttackPerformer.IsInterruptedByInvalidTarget`, `NormalAttackPerformer.IsInterruptedByInvalidTarget`, `SkillAttackController.AttackingController.Update`, `FightActor.IsValidTarget`, `MotionController.CalculateTargetDirection`, `FightSkill.TryGetValidAttackTarget`, `MotionAttackState.AttackRotate`, `MotionStopState.AttackRotate`, `MotionMoveState.Update`, `SimpleFSM.ChangeState`, `SimpleFSM.Update`

## Unresolved

- The general formula behind the 5-segment `12 m` wall spacing, the exact origin of the `11.5 m` strip width and approximate sort key, and the interface slot used by `MotionAttackState.Update` distance checks are not fully closed due to unnamed interface slots in the dump.
- Manual construction releases beyond opening presets, passage of units wider than the segment gap, enemies actively locking turrets, and economic refund rules for destroyed constructions are not yet covered.
