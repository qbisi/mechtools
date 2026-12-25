# Visibility

This rule distinguishes two layers of mutual information visibility in the game: the **client data layer** and the **player UI layer**.

## Client Data Layer

Aside from an opponent's uncommitted in-progress actions during the current deployment phase, all committed state and historical board states for both sides are completely transparent bidirectionally at the client data layer. A replay recorded locally by either player carries complete per-round snapshots for both sides (including the opponent's supply, unlocked shop list `shop.unlockedUnits`, officers, and technologies). Information hiding is therefore purely a UI presentation responsibility rather than network-sync culling.

## Player UI Layer

- **Deployment fog of war (`FogOfWarController`)**: Before submitting deployment, the opponent's half is covered by fog, showing only the surviving board from the previous round (or Round 0 starting squads); submitting deployment triggers `FogOfWarController.OnTeamFinishDeploy`, lifting the fog and displaying the opponent's live board with all stacked actions applied.
- **Unit inspection & public panels**: Clicking an enemy unit on the board reveals its full loadout (level, equipped items, all unlocked unit technologies); reinforcement offerings and picks, both players' officers, commander-skill panels, inventory items, Research Center blueprints, and tower skill states are all publicly visible.
- **Information hidden from players**: The three RNG seeds (match seed and both players' seeds), the opponent's shop-unlocked but undeployed unit list (`shop.unlockedUnits`), and technology loadouts of units not on the board; in addition, the UI always renders the local player's half at the bottom of the screen (negative `y`), making Red/Blue seat identity not immediately obvious from the board alone.
- **Action sequence vs. board observation**: Replays and match documents store ordered action sequences, whereas players can only infer actions from before/after board diffs, where multiple distinct action orders can converge to the same board state (e.g., upgrade-then-equip vs. equip-then-upgrade, buy-research-sell, or multiple moves vs. a single placement).

## Anchors

- Deployment fog show/hide timing: `FogOfWarController.Hide`, `FogOfWarController.OnTeamFinishDeploy`
