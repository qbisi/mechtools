# Landing

This rule defines automatic placement for new squads without player-specified coordinates (shop purchases, reinforcement-card squads, opening squads, and officer grants), as well as legal-region validation for manual moves and contraption placement (supporting `mechcore/docs/spec/document/action.md` and `mechcore/docs/spec/document/match.md`).

## Automatic Placement Rules

New units land in the owner's main deployment region by default (computed in world coordinates; red's region is blue's rotated by 180°):

1. **Preferred position**: Take the main deployment region center (see `catalogs/opening`) and align the squad's minimum corner to the 10 m grid—i.e., divide `(center - half_footprint) / 10`, round via **round half to even**, and multiply by 10. Consequently, footprints whose width is an odd multiple of 10 m shift by 5 m (world `x = 5`, corresponding to blue local `5` and red local `-5`).
2. **Conflict search**: If the preferred position is free, place directly; otherwise scan all 10 m grid points with world `x` ascending as the outer loop and world `y` ascending as the inner loop, selecting the strictly closest legal free slot to the preferred position (on ties, the first visited point wins).

**Free definition**: The rotated footprint lies completely inside the region and has zero positive-area overlap (touching edges do not overlap) with existing units, buildings, non-shield/non-missile contraptions in that region, and the player's two energy towers (modeled as squares with half-width equal to the `MapData` radius). Multiple squads granted in the same batch land one by one, with later squads avoiding earlier ones.

## Movement and Contraption Placement

- Moving requires the target deployment region (main region or either flank; flank orientations differ, so rotation swaps width and depth accordingly) to fully contain the rotated footprint without overlapping any object in that region other than units moving in the same batch; otherwise it is rejected with `RegionLimit`.
- Movement validates only the destination region and can jump directly between any two regions; squads in a single batch move do not block each other and may swap positions directly.
- Contraption placement follows the same region and overlap checks (shields and missiles occupy no collision footprint).

## Anchors

- Automatic placement and round-half-to-even grid alignment: `TerritoryManager.GetAvailiblePositionForNewActor`, `PlayerTerritory.GetStartPosition`, `MapUtility.AlignToGrid`, `MapUtility.WorldToGrid`, `FPoint.RoundToInt`, `FPoint.Round`
- Nearest free slot search and strict overlap test: `MapRegion.GetAvailiblePositionForElement`, `MapRegion.IsAvailible`, `MapRect.Overlaps`
- Movement and contraption placement checks: `PAP_MoveUnit.Check`, `TerritoryManager.CanMoveUnits`, `TerritoryManager.CanMoveUnitToPosition`, `MapUtility.IsAlignToGrid`, `ContraptionManager.CanRelease`

## Unresolved

- Fallback behavior when the main deployment region is completely full with no free slots has not been verified by recording.
- Flank rectangle bounds and unlock rounds are stored directly in map assets, currently recorded in the repository with no out-of-bounds samples in existing replays.
- Which deployment operations deactivate grid cells checked by the extra "grid cell active state" test in `MapRegion.IsAvailible` has not been traced.
