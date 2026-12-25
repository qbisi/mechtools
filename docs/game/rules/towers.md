# Towers

Each side has two fixed towers—an Energy Tower and a Research Center—that can be upgraded before combat, apply a team-wide debuff upon destruction, and are automatically bypassed by allied giant ground units. Config tables live in `mechpacks/packs/mechabellum/data/maps.json` (`tower`).

## Upgrade Levels & Registration Order

- In documents, `tower_strengthen_levels` records levels `0..=4` for both sides in `[0 = Energy Tower, 1 = Research Center]` order; each level adds `towerStrengthenDatas.life` and selects the tower-loss debuff row (level 0 uses default HP and default debuff).
- At combat load, towers are registered into `activeActors` and the target quadtree in map `BuildingManager.buildings` order (Red's Research Center precedes its Energy Tower), affecting tie-breaking for equal-score target selection.

## Tower-Loss Debuff Application & Stacking

- Once a tower reaches 0 HP, it is queued into `DeadEffectSystem`; after `FightCoreSystem` and `ProjectileSystem` finish updating on that frame, `DeadEffectSystem.Update` triggers `OnDead` -> `OnTowerDestoryed` -> `BuildingSystem.OnTowerDestroyed`, writing the debuff to the owning team's (`addBufToOwner`) alive actor list via a single `BuffSystem.AddBuff` call.
- **Activation timing**: Remaining resolutions and projectiles already impacting on the tower-destruction frame have no debuff; the debuff begins ticking on the next frame (`BuffManager.Update` runs at the end of unit/construction updates), stops advancing once victory is decided, and is cleared at fight end from units first and constructions second. In-flight projectiles read the shooter's current damage at impact (restoring full damage if the debuff expires or the shooter dies and clears Buffs).
- **Composition & refresh**: The debuff simultaneously modifies movement speed, outgoing damage, and incoming damage amplification; it writes into standard `buffDatas` (composing additively for enhancements and multiplicatively for impairments with other Buff groups such as oil/acid, and clearing LIFO on death) and additionally writes into `towerBuffDatas` (read specifically by secondary damage; see [damage_and_defense.md](damage_and_defense.md#secondary-damage)). If the same side's second tower falls while the debuff is active, multipliers do not stack; instead, `isAdditiveMode` extends the remaining duration (`Buff.Reset`).
- **Shared death order**: `DeadEffectSystem` invokes callbacks in shared death order; if a tower resolves before a dying unit that triggers a Buff summon, the resulting summons do not inherit the tower-loss debuff, whereas technology death-summons are already enqueued in an earlier controller phase and do inherit it. Tower destruction follows normal unit-death semantics (unlike `FightConstruction`), allowing attackers to re-search normally. RVO stationary attacks still pass the fight-start `_maxSpeed`; only movement passes the slowed speed.

## Buildings Under Tower-Loss Debuff

- `FightTeam.activeActors` is initialized in the order: allied deployed units -> crystals -> constructions (each sorted by `ActorComparer`), with units added or converted mid-fight appended at the end; thus the tower-loss debuff is applied in "deployed units -> constructions -> mid-fight added units" order.
- When both the Buff row's `canAffectConstruction` and the construction row's `canBeEffectedByTowerBuff` are set (true for turrets, false for defensive walls), constructions also suffer the debuff: turret damage drops to 0.1× and incoming damage is amplified, and on death the debuff is cleared before `building_destroyed` (allowing still-airborne projectiles to read full damage on landing).

## Giant Ground Units Pathing Around Allied Towers

Non-flying giant units use `SimplePathFindingController`: while moving toward a locked target, if an alive allied tower lies within `3 × unit_radius` (edge-to-edge) of the unit and inside a corridor of width `max(unit_radius, tower_radius)` toward the target (tested via fixed-point `FVector2.AngleRad` / `FPoint.Sin` approximations), the unit steers to a detour point `2 × unit_radius` away, perpendicular to the tower and deflected toward it by at most `60°` (using the first matching tower in the list).

Because native code erroneously zeroes depth `z` when caching the target position (`FVector3.op_Implicit`), off-centerline targets recompute the detour point on every step; checks continue as long as any allied tower remains alive, stopping permanently (`checkCount = -1`) only after both allied towers are destroyed.

## Anchors

- Tower death order, Buff dispatch & clearing: `DeadEffectSystem.Update`, `FightTower.OnDead`, `FightCrystal.OnDead`, `FightMech.OnDead`, `BuffManager.OnMechDead`, `DeadSummonController.PerformDeadEffect`, `FightConstruction.OnDead`, `FightConstruction.ExitFight`, `FightConstruction.Update`, `FightMech.Update`, `BuffManager.Clear`, `BuffManager.RemoveBuff`, `BuffManager.Update`, `BuffManager.AddData`, `BuffManager.IsTowerBuff`, `BuffManager.GetAmplifyDamageAddRate`, `BuffManager.GetTowerBuffDamageChangeAddRate`, `Buff.RemoveEffect`, `Buff.Reset`
- Entity registration order & module order: `FightTeam.PrepareActors`, `FightTeam.AddActor`, `FightTeam.ActiveMech`, `FightTeam.DeactiveMech`, `FightTeamController.OnTowerDestoryed`, `BuildingSystem.OnTowerDestroyed`, `BuildingSystem.SetAddTowerBuffTarget`, `TowerDefaultData.addBufToOwner`, `BuffData.canAffectTower`, `BuffData.canAffectConstruction`, `ConstructionData.CanBeEffectedByTowerBuff`, `FightActor.ReduceLife`, `DeadEffectSystem.OnActorDead`, `DeadEffectSystem.deadActors`, `FightController.AddModules`, `FightingState.Update`
- Giant-unit tower avoidance pathfinding: `MotionController.MotionController`, `MotionController.Move`, `ISkillOwner.IsEnableAvoidanceAssist`, `MechData.IsEnableAvoidanceAssist`, `MechData.mechType`, `MechData.isFly`, `PathFindingController.CalculateNextPoint`, `IMoveBehaviour.IsStaticTarget`, `SimplePathFindingController.CalculateNextPoint`, `SimplePathFindingController.IsAvoidancePointAvaliable`, `SimplePathFindingController.FindAvoidanceActor`, `SimplePathFindingController.GetNeighbours`, `SimplePathFindingController.CalculateAvoidancePoint`, `SimplePathFindingController.checkCount`, `SimplePathFindingController.EnableAvoidanceCheck`, `LineRange.Contains`, `FPlane.GetSide`, `FQuaternion.AngleAxis`, `FVector3.op_Implicit`, `FVector2.ToVector3XZ`, `FVector2.AngleRad`, `FPoint.RawSqrt`, `FPoint.Acos`, `FPoint.Sin`, `FightUtility.Radian90`

## Unresolved

- Exact callers triggering `SimplePathFindingController.EnableAvoidanceCheck` and the fight-end Buff-clearing sequence are not yet closed in the call graph.
- Towers receiving Buffs themselves, non-turret buildings receiving the tower-loss debuff, direct/melee hits on the tower-destruction frame having no debuff, and officers extending tower-loss debuff duration have not yet been live-tested.
