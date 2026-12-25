# Seeded Opening Initialization

This rule covers opening initialization in standard 1v1 matches without special rules (maps `1001`, `1011`, `1021`, `1031`, `1032`): random stream splitting, reinforcement pre-initialization, opening defensive building layouts, option counts, and diversity lower bounds. For subsequent card dealing see [reinforcements.md](reinforcements.md); config tables reside in `mechpacks/packs/mechabellum/data/` (`opening`).

## Dual Random Streams and `GRRandom`

- `Match.random` serves as the opening and reinforcement random stream, initialized from `BattleInfo.SystemSeed`.
- `MapSystem.Init` creates an independent map random stream with the same `Match.random.seed` without consuming the match stream; consequently, building layout draws do not affect opening or reinforcement dealing.
- `GRRandom` delegates internally to Lua `RanState` (xoshiro256**, seeded with `[seed, 0xff, 0, 0]` followed by 16 discarded warm-up outputs, with range mapping via masked rejection sampling); `GRRandom.ServerRand(bottom, top)` returns `math_random(bottom + 1, top) - 1`.

## Pre-Opening Reinforcement Initialization

`ReinforcementSystem.Init` creates reinforcement objects and initializes them in a fixed order (`limitedScene` empty or containing standard scene `1`):

1. **`RandomTypeGroup` (opening specialists, `scope = 2`)**: Standard opening specialists all have `typeID = 0`, so no draw occurs.
2. **`RandomTypeGroup` (normal officers, `scope = 1`)**: Iterates positive `typeID` groups in ascending `typeID` order, with officers inside each group ordered by ascending ID; single-member groups are kept directly, while multi-member groups call `ServerRand(0, member_count)` once to retain one representative. `typeID = 0` is excluded.
3. **`InitUnitReinforce`**: Filters `unitReinforceRoundPool` by scene, sorts by ID, and calls `ServerRand(0, count)` once to select the match's unit reinforcement schedule.

After completion, the stream sits at the Round 0 start state, and `BattleOpeningController` deals opening choices to blue and then red.

## Defensive Building Layouts and Map Presets

- `MapSystem.LoadConstructionLayout` calls `RandomElementSync` on the map random stream to pick one building layout from the map's `MatchSetting.constructionGroupID` (all standard groups allow horizontal flipping with `isOnlyMirrorSymmetry = false` and `isCompact = false`).
- The map random stream then calls `GRRandom.NextBool` once for blue and once for red (equivalent to `Next(1000) < 500`, using rejection sampling); when true, that side's local `x` coordinates are mirrored.
- `MapRegion.ConvertToWorldPoint` rotates each building's local coordinates by the main region's facing and adds the main region center (blue facing `0`, red facing `2`; after rotating red by 180° in documents, both sides share the same center and integer document coordinates `(±local_x, local_y + center_y)`).
- Initial reactor core HP is read by `MatchSetting.GetReactorCore` from `reactorCores` by seat index (falling back to the first entry if length < 2). The round limit `maxRound` passes through `BattleSetting.Refresh`, and `GSCI_Round.IsOver` triggers `MaxRoundLimit` once reached (e.g., 40 rounds for normal Forest Eye `1011`, 13 rounds for Tournament `1012`). Neither side starts with default shop units or commander skills before the opening.

## Option Count and Diversity Check

- **Option count**: `BattleOpeningController.CalculateChooseCount` takes the minimum of `Config.advanceTeamSetting.chooseCount` and "each pool's capacity divided by the number of sharing players" (standard pools are large enough that this always equals `chooseCount`).
- **Diversity lower bound**: `BattleOpeningController.PrepareData` passes the map's `advanceSameUnitMaximum` into `ReinforcementSystem.RandAdvance` as `diffUnitLimit`—despite `Maximum` in the name, it acts as a **lower bound on distinct unit types**. For each price tier touched by a candidate, the sum of existing distinct types + new types added by the candidate + remaining picks after this one (`num - taken - 1`) is checked; if it is below `diffUnitLimit`, the candidate is rejected.

## Anchors

- Dual random streams and range sampling: `MapSystem.Init`, `GRRandom.ServerRand`, `GRRandom.NextBool`
- Reinforcement initialization order: `ReinforcementSystem.Init`, `ReinforcementRandomObject_Normal.Init`, `ReinforcementRandomObject_Common.RandomTypeGroup`, `ReinforcementRandomObject_Common.InitUnitReinforce`
- Building layouts, reactor HP, and round limit: `MapSystem.LoadConstructionLayout`, `MapSystem.LoadConstruction`, `MapRegion.ConvertToWorldPoint`, `MatchSetting.GetReactorCore`, `BattleSetting.Refresh`, `GameplayController.GetMaxRound`, `GSCI_Round.IsOver`, `ConfigDataContainer.matchSettings.maxRound`
- Opening option count and diversity lower bound: `BattleOpeningController.CalculateChooseCount`, `BattleOpeningController.PrepareData`, `ReinforcementSystem.RandAdvance`

## Unresolved

- Modified custom card pools, non-standard modes, and negative match seeds are out of scope.
