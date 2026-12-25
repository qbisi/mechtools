# Reactor Damage

This rule covers damage dealt to both players' reactor cores after combat ends in standard 1v1 core-reduction mode (non-async, non-other scoring modes). Per-level unit base scores are in `catalogs/units.json` (`units.*.reactor_score` and `extra_reactor_scores`), and the three discount multipliers are in `constants.reactor_score_rates`.

## Per-Unit Scoring

Units that are still alive at fight end and present in a team's `activeMeches` score for the team they currently serve; dead units do not score. A unit's score is its level base score multiplied by all applicable multipliers, **floored once**:

```text
score(unit) = floor(score_at_level(unit) × Π applicable_multipliers)
```

- **Summoned units (`support`)**: Any unit not produced by the team's own squad deployment (skill summons, mid-fight production lines / death spawns, or units attached at match setup by officers or technologies; natively identified as `mechCreateType` not equal to the default deployment type).
- **Rebirthed units (`rebirth`)**: Units that died during the fight and were revived by rebirth technology (`rebirthCount > 0`; rebirth does not create a new entity and preserves the original unit).
- **Team-changed units (`team_changed`)**: Units serving a team other than their initial team at fight end; they score for their current controller.

Multiple multipliers stack multiplicatively (e.g., a summoned unit that was also mind-controlled or rebirthed). Levels beyond the level table clamp to the last row.

## Team Total Score and Core Deduction

A team's total score is the sum of its surviving units' scores; each team with a total score > 0 deducts that exact amount directly from the opposing reactor core, with no min/max clamping, no round bonus, and no contribution from destroyed energy towers (supply crates picked up mid-fight are added to the report and then subtracted back out, not affecting reactor damage):

- **Only one side survives**: Only the losing side loses core HP;
- **Both sides survive** (e.g., timeout): Both sides deduct each other's total score;
- **Mutual annihilation**: Neither side loses core HP.

## Anchors

- Post-fight scoring and core-deduction pipeline: `BattleSystem.OnFightOver`, `FightResultController.CalculateResult`, `FightResultController.CalculateScore`, `FightOverStateController.Enter`, `TeamSystem.CalculateFightScore`, `TeamScoreCalculator.Perform`, `TeamScoreCalculator.CalculateTeamScore`, `TeamScoreCalculatorReduce.Perform`, `TeamScoreGaugeReduce.ChangeScore`, `FightTeam.activeMeches`, `FightReport.Score`, `FightReport.DestroyedCrystalCount`, `FightRecord.Bonus`, `Player.reactorCore`, `Player.reactorCoreReduceValue`, `BattleSetting.ScoreMode`, `Match.IsAsyncMode`
- Per-unit score and three multipliers: `FightMech.GetScore`, `FightMech.mechCreateType`, `FightMech.rebirthCount`, `FightMech.AddRebirthCount`, `MechExpData.GetScore`, `MechExpData.scoreLv1`, `MechExpData.GetData`, `Config.supportUnitScoreRate`, `Config.rebirthUnitScoreRate`, `Config.teamChangedUnitScoreRate`, `RebirthTech.GetRebirthCount`, `RebirthTech.GetUnitID`, `DeadRebirthController.PerformDeadEffect`, `RebirthTask.RebirthMech`

## Unresolved

- Summoned unit levels are not separately recorded in documents (in current tables, summoned units have identical scores across levels; if a future row varies by level, this will need an explicit definition).
- The simulator currently approximates the native `mechCreateType` check as "spawned mid-fight rather than squad-deployed", with no dedicated fixture distinguishing the two.
