# Commander Skill Cooldowns

The two round-based cooldown fields for standard 1v1 commander skills are stored in `mechpacks/packs/mechabellum/data/commander_skills.json` (`commander_skills.*.cooldown`): `initial_cooldown` corresponds to `initialCoolDown`, and `cooldown` corresponds to `releaseInterval`.

## Cooldown Counting Rules

- **Added to panel**: When a skill slot is added to the panel, it starts with `initial_cooldown` (when greater than 0, it unlocks after that many rounds have elapsed since the round it was added).
- **Start-of-round update**: At the start of each round, slots consumed in the previous round reset to `cooldown`; all other slots decrement by 1 (floored at 0). Deployment skills (such as Intensive Training and Redeploy) likewise consume their slot; skills with `cooldown = 0` (such as Field Recovery and Mobile Beacon) can be released every round.
- **Replay snapshot timing**: Round snapshots are captured before the current round's cooldown decrement, so a snapshot records end-of-previous-round cooldown values and marks slots consumed in the previous round as active.
- **Release validation difference**: Unit- and building-targeted releases check that the slot is neither active nor on cooldown; area-targeted releases bypass this slot cooldown check.

## Anchors

- Cooldown fields and initial-cooldown check: `CommanderSkillData.initialCoolDown`, `CommanderSkillData.releaseInterval`, `CommanderSkillBase.IsInInitialCoolDown`
- Release flag and legality checks: `CommanderSkillManager.ReleaseCommanderSkill`, `PAP_ReleaseCommanderSkill.Check`, `CommanderSkillManager.CanReleaseCommanderSkill`

## Unresolved

- The getter for `cooldown = -1` (such as Unit Recycle) is inlined in the build, so its exact behavior is unresolved.
