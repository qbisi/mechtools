# 1v1 Maps

Standard 1v1 layouts select a `ConfigDataContainer.matchSettings` row and its referenced `MapData` by `map_id` (defaulting to `1021`; see `mechpacks/packs/mechabellum/data/maps.json`):

| MapID | Map | Variant | MapData |
| ---: | --- | --- | --- |
| `1001` / `1031` / `1032` | Railway Town | Day / Dusk / Night | `map_1V1Desert_default` (includes 73 priority-3 crystals, all in blue's half) |
| `1011` / `1012` | Forest Eye | Normal / Tournament (differs only in round limit) | `map_1V1Grass` (all priority-1 crystals) |
| `1021` | Training Base | Normal mode | `map_1V1MilitaryBase` (all priority-1 crystals) |

`1022` is tutorial mode and is explicitly rejected in standard 1v1. Maps sharing the same `MapData` (such as `1001`/`1031`/`1032`) produce identical combat results.

## Board Regions and Map Bounds

All standard 1v1 maps share `map_layout_1V1_default` (3 deployment regions per side, all unlocked on Round 2; standard maps do not enable `newMapMode` region expansion). Blue's coordinate frame (the world coordinate frame) is shown below; red's is rotated 180°:

| Region | `x` | `y` | Size | Facing |
| --- | --- | --- | --- | --- |
| Main region | `-300..300` | `-310..-10` | `600 × 300` | Forward (`+y`) |
| Left flank | `-360..-300` | `10..310` | `60 × 300` | Right (`+x`) |
| Right flank | `300..360` | `10..310` | `60 × 300` | Left (`-x`) |

The 20 m midline strip (`-10..10`) belongs to no deployment region. **Full map bounds** are the unpadded union of all six regions: `x ∈ [-360, 360]`, `y ∈ [-310, 310]` (`720 × 620 m`). Battlefield skill castable bounds inset each edge by the skill's effective `subEffectRange` (extended-area skills use the full map; see [battle_skill.md](battle_skill.md#geometric-areas-and-target-regions)). For landing rules see [landing.md](landing.md); for squad facing see `mechcore/docs/spec/simulation/unit-rules.md`.

## Neutral Map Crystals and Collision Avoidance

- Apart from the four fixed energy towers, remaining map building entries with `teamType = -1` are neutral `FightCrystal` entities whose coordinates are floored to integer meters via `CrystalElement.GetPosition` (`MapVector`).
- **Priority `>= 2` enters the RVO tree**: Registered as immovable agents at their odd-bit layer from `pathfindingColliderPriority` (only `map_1V1Desert_default` has priority-3 crystals, which block priority `<= 3` units such as Fang, Crawler, and Mustang); priority-`1` crystals do not enter the RVO tree but still participate in trampling and projectile checks below.
- **Tree insertion order**: Blue towers -> blue buildings -> red towers -> red buildings -> crystals in map-table order -> units (directly affecting RVO quadtree expansion and split timing).
- **Removal of crystals overlapped by squads**: Crystals whose circle strictly intrudes into any deployed squad's rotated footprint do not enter combat (edge tangency is kept).

## Ground Trampling and Projectile Crystal Destruction

- **Ground unit trampling (`BuildingCollideController`)**: Live ground units whose collision priority strictly exceeds the building's (effective visibility up to `Disappear`; air units cannot trample) directly call `ReduceLife` to destroy the crystal on edge contact (`Distance2D <= 0`). The collision tree is built once during `BattleSystem.Init` preprocessing and excludes walls placed later; each building maintains a countdown to its next check based on max speed and tree depth (max depth 7). Because `BuildingSystem` updates after `DeadEffectSystem`, a trampled crystal stays in the death queue and **delays combat termination by one extra frame**.
- **In-flight projectile destruction (`BuildingDamageController`)**: On creation, a projectile caches live positive-strength crystals along its path and computes the initial check delay; when projectile attack strength **strictly exceeds** crystal strength (positive skill strength overrides owner strength; missiles use `Int32.MaxValue`) and hits, the candidate is removed and directly takes damage without interrupting projectile flight. This path runs before `DeadEffectSystem`, so the crystal dequeues on the same frame.

## Anchors

- Map regions and bounds: `MapData.layoutName`, `MapLayout.playerTerritories`, `PlayerTerritory.mainRegionID`, `MapRegion.activeRound`, `Map.RefreshBound`, `PlayerTerritory.RefreshBound`, `MapRegion.MapRegion`, `PlayerController.GetRegionForCommanderSkill`, `CommanderSkillBase.IsEnableAreaExtend`, `MatchSetting.get_RegionSizeOffset`, `MapSystem.TryLoadNewMapData`, `MatchSetting.mapData`
- Crystal creation, flooring, and RVO registration: `MapData.buildingDatas`, `BuildingData.teamType`, `BuildingData.enablePathfinding`, `BuildingData.pathfindingColliderPriority`, `FightCrystal.FightCrystal`, `RVOControllerFixed.SetRadius`, `RVOControllerFixed.RefreshCollideInfo`, `CrystalElement.GetPosition`, `MapVector.MapVector`, `FightBuildingLoader.Load`, `FightController.CreateFightTower`, `FightController.CreateFightBuilding`
- Ground trampling and end-of-fight gating: `BuildingCollideController.IsAvailableBuilding`, `BuildingCollideController.Update`, `BuildingCollideController.Check`, `BuildingCollideController.IsMechMoveIntoBuilding`, `BuildingFunctionController.Init`, `BuildingSystem.Preprocess`, `BuildingSystem.OnFightStart`, `BuildingSystem.AddBuilding`, `BattleSystem.Init`, `BuildingSystem.Update`, `FightController.AddModules`, `FightActor.ReduceLife`, `DeadEffectSystem.IsStepFinish`, `FightCrystal.OnDead`
- In-flight projectile destruction: `BuildingDamageController.IsAvailableBuilding`, `ProjectileController.GenerateTargetBuildings`, `ProjectileController.IsHitBuilding`, `ProjectileController.OnHitBuilding`, `FightProjectile.Update`, `FightProjectile.GetAttackStrength`, `FightProjectileSkill.GameRiver.Fight.IProjectileDataSource.GetAttackStrength`, `FightLandMine.GameRiver.Fight.IProjectileDataSource.GetAttackStrength`, `ConstructionData.ConstructionData`, `ConstructionData.GetAttackStrenth`, `LineRange.Contains`, `FightUtility.IsLineCrossSphere`

## Unresolved

- The exact native filtering methods excluding priority-1 crystals from the RVO tree, culling squad-overlapped crystals, and inserting towers ahead of crystals have not each been pinpointed in code (currently established via live-game comparison).
- Paths where projectiles are blocked by high-strength crystals or where area splash hits crystals, as well as casting battlefield skills flush against map edges, do not yet have live-game samples.
