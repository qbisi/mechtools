# Reinforcement Dealing

This rule covers all per-round reinforcement dealing in standard 1v1 matches after [opening initialization](opening.md). The seed determines the initial RNG stream and card pools; subsequent deals also depend on both sides' fielded units, unlocked units, active technologies/officers, and prior selections. Config comes from `mechpacks/packs/mechabellum/data/reinforcements.json` (exported from the build via `mct pack catalog`).

## RNG Stream and Pool Lifecycle

- Round 1 deals no cards; starting from round 2, `ReinforcementSystem.OnEnterDeployment` continues using the RNG stream carried over from opening (without reseeding) and deals via `ReinforcementRandomObject_Common.Generate`.
- The unit-reinforcement round schedule chosen at opening (`UnitReinforceRoundPool`) determines whether the current round runs **normal reinforcement** or **unit reinforcement**; unit-reinforcement rounds skip normal pool refresh and drawing.
- Pools are sorted by tier ascending, then ID ascending:
  - **Normal pool** (`scope = 1`, `limitedScene` empty or containing scene `1`): contains officers, commander skills, and equipment (levels 1–5). Officers with positive `typeID` enter with only one representative per type group drawn at opening, while remaining variants stay in a replacement pool; officers with `typeID = 0` and all skills/equipment enter individually.
  - **Unit pool** (`scope = 0`, same scene filter): matched against the current unit-reinforcement round by `activeRound`.
- Selecting a non-repeatable card (`!canRepeated`) removes it from the pool and clears remaining replacement variants in the same positive `typeID` group; giving up or selecting a repeatable card does not modify the pool. Neither selecting nor giving up consumes RNG.
- The pool maintains a mutation log from opening: `(0, id)` remove / `(1, id)` add (refresh logs each removal followed immediately by its replacement in tier-ascending, ID-ascending order; selections log removals in the order of both players' picks). Round snapshots copy the whole pool before refresh; replay restoration replays the log and re-sorts.

## Normal Reinforcement

1. **Condition refresh (`ReinforcePool.OnNewRound`)**: Iterates all officers in the pool in tier and original-ID ascending order and calls `CheckReinforeCondition`:
   - `0 (None)`: always passes;
   - `1 (NonexistUnit)`: none of the unit types in the officer's `unitID` list are present on either side of the board;
   - `2 (SupplyPercent)`: satisfies the investment-share constraint in the next section.
   Failed officers are removed and replaced by drawing uniformly from remaining passing variants in their type group (still consumes one RNG call when only one variant remains); if no qualified variant exists, no replacement is added. After iteration, all replacements are appended together and re-sorted.
2. **Tier weights and dealing**: `GetCurrentReinforceItemProbabilityData` takes the last row of `reinforceItemProbabilityDatas` whose round number does not exceed the current round (integer weights for levels 1–5), and `GenLvProbs` zeroes the weight of any tier with no available candidates (candidates must satisfy `earliestRound` and positive `latestRound`).
3. **`RoundRand`**: Draws `Config.reinforceItemCount` cards. For each card, first draws a tier weighted by remaining tier weights, then uses `RandOnce` to draw within that tier's candidate window and swap with the current start position (when only 1 card remains in the window, no RNG is consumed and no swap occurs); when a tier is exhausted its weight is zeroed, and the pool is re-sorted after drawing.
4. **Level-4 commander skill mutual exclusion**: Whenever any level-4 commander skill **appears** in a deal (regardless of whether either player selects it), all level-4 commander skills are excluded on the next numbered round (a unit-reinforcement round does not defer this exclusion).

## Investment Share Condition (`SupplyPercent`)

Unit-modification officers carry `appearCondition = 2` and parameters `[p0, p1]` (standard cards are all single-unit `[0, 15]`). `CollectPlayerUnitEconomies` computes each real player's fielded unit value per unit type at round start:
- For each squad of that type, adds `UnitUtility.CalculateUpgradeLevelCost` (buy price + per-level upgrade price; standard units have identical upgrade cost per level, i.e., buy price + `(n - 1) × upgrade_price`);
- Adds `CardData.unlockPrice` once for that type;
- Adds `UnitTechnologyManager.CalculateUpgradeCost` for active technologies of that type.

When `TotalValue > 0` and `p0 ≤ p1`, both players must satisfy `TotalValue × p0 ≤ 100 × sum ≤ TotalValue × p1` (zero investment passes only when `p0 ≤ 0`); if either player fails, the officer is disqualified.

## Unit Reinforcement

`GenerateUnitReinforceItems` requests `unit_reinforcement_quantity` unit cards whose `activeRound` equals the current round; active officers' `preventUnitReinforcements` lists exclude matching units throughout, and a single deal never repeats the same unit type.

1. **`UnitFirstRand`**: Additionally excludes unit types already on either player's board, sorts by card ID, and draws uniformly. The counter initializes to `min(requested, candidates)`, and **decrements once per draw plus once for each removed same-unit variant**, so it may terminate early even while other eligible units remain.
2. **`UnitSecondRand`**: Fills remaining slots using a separate combined two-player investment score (each fielded squad counts `CardData.baseMoney` ignoring level, each shop-unlocked unit counts `unlockPrice`, and units in the combination table add both players' active tech costs via `CalculateUpgradeTechnologyCost`, ignoring officer discounts). Sorted by investment score ascending, then card ID ascending (absent units score 0), each slot draws uniformly from the lowest-score candidates and removes all variants of that unit (a single candidate still consumes one RNG call).
3. **Supply replacement**: If the current round is at or past the schedule's `supplyRound`, the last dealt card is replaced with `supplyReinforceID[clamp(round - supplyRound)]` (the RNG draw for the replaced card has already occurred).

## Give-Up Refund

On every round, players may give up the deal for supply: normal rounds grant the map's `MatchSetting.giveUpSupply`; unit-reinforcement rounds grant the selected schedule's `UnitReinforceRoundPool.GetGiveUpSupply(round)` for that round. For cards never dealt from any pool, see [reinforce_items.md](reinforce_items.md#cards-excluded-from-reinforcement-pools).

## Anchors

- Pool membership, windows, and mutual exclusion: `ReinforceItemData.scope`, `ItemData.limitedScene`, `OfficerData.typeID`, `ReinforcementRandomObject_Common.RandomTypeGroup`, `UnitReinforceData`, `ReinforceItemData.earliestRound`, `ReinforceItemData.latestRound`, `ReinforceItemData.canRepeated`, `OfficerData.preventUnitReinforcements`
- Round dispatch and pool log: `ReinforcementSystem.OnEnterDeployment`, `ReinforcementSystem.GenerateReinforceItems`, `ReinforcementRandomObject_Common.Generate`, `UnitReinforceRoundPool.RoundGroup`, `ReinforcementRandomObject_Common.GenerateUnitReinforceItems`, `ReinforcePool.OnNewRound`, `ReinforcePool.CheckReinforeCondition`, `ReinforcePool.SelectReinforce`, `ReinforcePool.m_ReinforceOperation`, `ReinforcePool.ApplayOperation`, `ReinforcementSystem.TakeRefinforcePoolSnapshot`, `ReinforcementSystem.ApplyRefinforcePoolSnapshot`
- Weighted draws and level-4 skill exclusion: `ReinforcementRandomObject_Common.GetCurrentReinforceItemProbabilityData`, `ReinforcePool.GenLvProbs`, `ReinforcePool.RoundRand`, `ReinforcePool.RandOnce`, `Config.reinforceItemCount`, `ReinforcePool.CheckAppear`
- Investment share and two-pass unit reinforcement draws: `ReinforcementRandomObject_Common.CollectPlayerUnitEconomies`, `PlayerUnitEconomy.TotalValue`, `UnitUtility.CalculateUpgradeLevelCost`, `OfficerData.appearConditionParameter`, `ReinforcementRandomObject_Common.UnitFirstRand`, `ReinforcementRandomObject_Common.UnitSecondRand`, `UnitTechnologyManager.CalculateUpgradeCost`, `UnitUtility.CalculateUpgradeTechnologyCost`
- Supply replacement and give-up refund: `UnitReinforceRoundPool.supplyRound`, `UnitReinforceRoundPool.supplyReinforceID`, `MatchSetting.giveUpSupply`, `UnitReinforceRoundPool.GetGiveUpSupply`, `ReinforcementSystem.m_RoundGiveUpSupply`

## Unresolved

- Exact call site for round snapshot capture and post-deal RNG stream on the final round have not been verified.
- The iteration interface used by `CollectPlayerUnitEconomies` is unnamed in the dump; distinction between sold and destroyed squads has not been isolated in dedicated samples.
- `p0 > p1` (exclusion range), `supplyRound` replacement, give-up refund on the final unit-reinforcement round, and non-standard modes/negative seeds have not yet been hit in observed samples.
