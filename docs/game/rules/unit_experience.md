# Unit Experience

This rule describes per-level max-experience thresholds, the fill semantics of Intensive Training, and combat kill-experience generation together with officer and technology experience multipliers. Per-unit per-level experience tables live in `mechpacks/packs/mechabellum/data/units.json` (`units.*.experience`).

## Max-Exp Thresholds & Experience Table Formula

- **Threshold lookup**: `MechExpData.PreProcess` assembles `upgradeLv2..upgradeLv9` into `[0, upgradeLv2, …, upgradeLv9]` (indexed by `CardLevel`, `Level1 = 0`). All readers and writers query "current level + 1", and `MechExpData.GetData` clamps out-of-bounds indices to the last entry, so **level 9 shares the same max-exp threshold as level 8** (unless squad `DataSet` writes an `UpgradeExp` override).
- **Max-exp flag**: `MechTeam` independently maintains `hasEnterMaxExp` (returned by `IsExpMax`), read in three places: `ExpSystem.IsValidOwner` (max-exp units no longer share combat experience), `CS_AddExp.CheckAvaliable` (Intensive Training rejects max-exp units), and upgrade eligibility checks. Paid upgrades reset the new level's experience to 0 (see `mechcore/docs/spec/document/action.md` `upgrade_unit`).
- **Fitted table law**: Except for Vulcan, all standard units satisfy `upgrade_exp(unit, n) = round_half_up(base × F(n))` (`F(1..8) = 1, 2.25321, 3.5618, 4.49028, 5.21046, 5.79888, 6.29639, 6.72735`); Vulcan levels 2–8 use `1.1 × base` as the base. Runtime always looks up the table directly.
- **Intensive Training (`1100001`)**: Free deployment-phase skill that sets the target squad's current experience directly to its current level's max-exp threshold (does not change level; rejects level 9 or already max-exp targets).

## In-Combat Kill Experience

At fight start, each squad's experience initializes to sentinel `-1.0` (counting from `0` upon first gain). Dying units grant level-indexed `loot_exp`, Energy Towers grant `100`, and constructions grant their configured `exp`. Each kill's experience is **awarded in two shares**:

1. **Killer's full share**: If the killer is an alive, non-summoned, non-enemy-controlled unit that is not at max exp, its squad receives the full share; for non-unit kills (such as turrets or missiles), this share merges into the shared pool below.
2. **Equal split of the shared pool**: Split equally among all squads that are eligible to gain experience and satisfy either condition (multiple members of the same squad count as one slot; the killer's squad can receive both the full share and one shared slot):
   - Dealt **at least 1 actual damage** to the target during combat (0-damage hits do not count, e.g., incendiary bomb shells or Steel Ball beams whose first-hit multiplier truncates to 0);
   - Has a member of the killing side within 65 m (edge-to-center) of the target (first coarse-filtered by a 65 m square query on the team unit quadtree, then circle-tested—because the quadtree returns whole nodes, members within 65 m can still be missed when a team exceeds 20 units; dead members not yet removed from the node can also qualify their squad).
   - For non-unit kills where no squad meets the shared conditions, the pool splits across all exp-eligible squads of the killing side; summons neither occupy slots nor receive experience.
3. **Unowned kills, friendly fire & self-destruct**:
   - Airdrop landing damage is unowned; regardless of who cast it, its kills (including the airdropped unit itself being crushed) are credited to the victim's **enemy**;
   - Same-team friendly fire (e.g., allied explosion kills) awards the shared pool to enemy squads within 65 m of the victim and squads that previously damaged it;
   - `SuicideEffect` self-destruct yields no experience.

## Officer and Technology Experience Multipliers

- **Officer multiplier**: Written to the unit card's `UnitDataChangeFloatRate.ExpChangeRate` (additive for positive, multiplicative for negative); applies to both the squad's full and shared experience without changing the max-exp threshold.
- **Technology multiplier**: Written to the unit's own `MechDataChangeFloatRate.ExpChangeRate` (inactive when technology is disabled); the killer's full share reads the killer's multiplier, while the shared pool reads the squad's first unit's multiplier.
- **Composition & clamping**: Each gain computes `amount × (1 + card_add + unit_add) × card_reduce × unit_reduce`, clamped by `FPoint.Min` to the max-exp threshold (snapped to full when within 43 raw of max; max-exp squads still occupy proximity slots without actually receiving exp). At fight end, `MechTeam.PruneExp` truncates fractional experience to an integer for the next round.

## Anchors

- Max-exp table & status flags: `MechExpData.PreProcess`, `MechExpData.GetUpgradeExp`, `MechExpData.upgradeLv2`, `UnitSystem.ChangeLevel`, `UnitUtility.GetUpgradeExp`, `CardData.GetUpgradeExp`, `CardElement.GetNextLevelExp`, `MechTeam.hasEnterMaxExp`, `MechTeam.IsExpMax`, `CardElement.IsExpMax`, `ExpSystem.IsValidOwner`, `CS_AddExp.CheckAvaliable`
- Kill-exp distribution & quadtree range: `ExpSystem.OnActorHitted`, `ExpSystem.DoCalculateExp`, `ExpSystem.AddAttackData`, `ExpSystem.AddRangeUnit`, `Config.assistKillExpRate`, `Config.assistExpRange`, `RectRange.Overlaps`, `FightTeam.CreateQuadtree`, `GroupManager.GetOpponentGroups`, `SupportUnitCreator.PerformAirDropDamage`, `FightCalculator.CalculateHitActorDamage`, `FightCalculator.PerformHitTargetEffect`, `DamagePerformer.PerformHitTargetEffect`, `SuicideEffect.Perform`
- Exp yield, multiplier composition & post-fight truncation: `MechExpData.lootExpLv1`, `FightMech.GetProvideExp`, `FightCrystal.GetProvideExp`, `towerDefaultDatas.exp`, `MechTeam.AddExp`, `MechTeam.ChangeExpRate`, `MechTeam.PruneExp`, `MechTeam.MechTeam`, `MechTeam.meches`, `CardElement.RefreshExpRate`, `UnitDataChangeFloatRate.ExpChangeRate`, `MechDataChangeFloatRate.ExpChangeRate`, `TechnologyData.GetExpChangeRate`, `FightMech.GetDataFloatAddRate`, `FightMech.GetDataFloatReduceRate`, `OfficerData.get_ExpChangeRate`, `OfficerData.GetExpChangeRate`, `MechDataModifer.TryAddCommonData`, `BattleSystem.OnFightOver`, `FPoint.Min`

## Unresolved

- Whether damage completely absorbed by a personal energy shield (0 HP loss) is ignored by `ExpSystem.OnActorHitted` is not yet distinguished by live-game samples.
- Live-game fixtures for Intensive Training on levels 5–8 and max-level/max-exp rejection, as well as the exact post-fight trigger point converting max-exp to level-up eligibility, are not yet closed.
- Write sources for `UpgradeExp` overrides and combinations of multiple/negative experience multipliers on the same card lack live-game samples.
