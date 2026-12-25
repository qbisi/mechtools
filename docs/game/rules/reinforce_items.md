# Reinforcement Cards

Starting from round 2, each round deals the same four reinforcement cards to both players, and each player selects one (or gives up). This rule covers the categories, pricing, and pool filtering of all five card types; dealing RNG is covered in [reinforcements.md](reinforcements.md), and config tables live under `mechpacks/packs/mechabellum/data/`.

## Five Card Types

| Type | State Change on Selection | Catalog Location |
| --- | --- | --- |
| Commander Skill | Added to the `battle_skills` panel | `commander_skills.*.card` |
| Equipment | Added to the `equipments` inventory | `equipments.*.card` |
| Officer | Added to `officers` | `officers.*.card` |
| Unit Reinforcement | Grants specified unit squads onto the board | `unit_reinforcements` |
| Advance Team | Round 0 opening choice (starting squads or specialist officer) | `advance_teams` and `officers.*.opening_reactor_core` |

For the first three types, the card ID is the granted object's ID directly (no secondary mapping). A unit card's ID identifies only the card itself; its config row specifies the unit type, squad count, arrival level, and active round (each card grants only one unit type).

## Opening Choice and Pricing

- **Opening (Round 0)**: When `BattleInfo.EnableAdvanceTeam` is enabled (enabled in standard ranked, disabled in training ground), each side picks one starting squad pack or opening specialist officer; neither costs supply, and instead adjusts initial core HP by `AdvanceTeamData.reactorCore`.
- **Card pricing**: When a card specifies a non-negative `supply`, that price is charged; when `-1`, it falls back to its tier price `reinforceItemPrices` (catalog `constants.economy.reinforce_levels`).

## Cards Excluded from Reinforcement Pools

Two fields jointly filter the standard 1v1 reinforcement pools:

- **`limitedScene`**: Cards with a non-empty list that does not contain the standard 1v1 scene are excluded; an empty list means unrestricted across modes (e.g., Field Recovery).
- **`scope`**: Applies only to commander skills, equipment, and officers (unit cards and advance teams use their own distinct `scope` values). The following two groups are never dealt from the normal reinforcement pool:
  - **Blueprint-granted commander skills** (such as Sticky Oil Bomb, Field Recovery, Mobile Beacon, Interference Beacon), obtainable only by activating the corresponding blueprint;
  - **Opening specialist officers** and non-standard-pool officers (such as Giant Hunter, Giant Slayer); opening specialists remain in the `officers` catalog so their economic discounts can be resolved.

## Ongoing Economic Effects of Officers

Officers are the only cards that continue to affect match economy after entry (`officers.*.economy`), including: buy/unlock/upgrade discounts for specific units or global tech research discounts, per-round/first-round/one-time supply income, bundled skills/equipment/opening squads, and per-round shop purchase count modifiers (`OfficerData.shopBuyCount`, such as `-1` for Mining Outpost, floored at 0).

## Anchors

- Card pricing, pool membership, and mode filtering: `ReinforceItemData.supply`, `ReinforceItemPrice.price`, `ReinforceItemData.scope`, `ItemData.limitedScene`
- Opening toggle, core HP adjustment, and officer shop purchase count modifier: `AdvanceTeamData.reactorCore`, `BattleInfo.EnableAdvanceTeam`, `OfficerData.shopBuyCount`

## Unresolved

- Whether `scope` alone determines all pool-inclusion boundaries has not been exhaustively verified on non-standard values (unit cards and advance teams inherently carry distinct `scope` values).
