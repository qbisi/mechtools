---
name: capture-and-align
description: Drive the live macOS Mechabellum process through the Adapter to record fights, inspect sidecar probe channels, and run the tracked fixture alignment ledger.
---

# Live-Game Capture and Fixture Alignment

> Guardrails: one game is shared by turns (`--level 0` for background batches; never raise level to cut in line). Pinned fixture hashes come only from live-game recordings, never from the simulator.

`mechtools` coordinates live captures against the running macOS game through the in-process Adapter (`libmechcore_adapter.dylib`). See the [CLI contract](../../docs/cli.md), [game session lifecycle](../../docs/session.md), and [Adapter protocol](../../docs/adapter.md) for wire semantics, queue priorities, and error exit codes.

## Preflight

Run `mct doctor` to verify `mechtools`, `libmechcore_adapter.dylib`, `mechcore`, and the active pack path. Always run `mct decomp adapter-check` before launching against a new game build.

## One-shot capture and game session

```sh
mechtools game start [--gui] [--online] [--level 0]
mechtools game status
mechtools capture <layout-or-replay> --to mcfr /tmp/mechcore/out.mcfr [--seed SEED] [--round N] [--probe target_refs]
mechtools capture <layout-or-replay> --to fight tests/mechabellum/mechanics/<domain>/<name>.yaml [--seed SEED]
mechtools probe query /tmp/mechcore/out.mcfr --schema
mechtools game stop [--match]
```

Use `mechtools game watch` for live spectator captures and `mechtools game tournament <list|page|download>` for server tournament downloads (orchestrated by the [corpus skill](../corpus/SKILL.md)).

## Tracked fixture alignment (`fixtures`)

Run from the pack/fixture repository root (`mechpacks` or `mechcore`) with release builds of both `mechcore` and `mechtools`. During fast simulator iteration, pass `--mechcore target/release-fast/mechcore` (or set `MECHCORE_BIN`).

```sh
mechtools fixtures plan --all
mechtools fixtures run --all --level 0 --jobs 4
mechtools fixtures status --diffs
mechtools fixtures diff PATH
mechtools fixtures retry --level 0
mechtools fixtures review
mechtools fixtures review --group GROUP
mechtools fixtures review --accept DIGEST
mechtools fixtures apply --approved
mechtools fixtures gc --dry-run
```

- `fixtures run` checkpoints game and simulator recordings in `<work_root>/fixtures/index.sqlite` (local only; never commit `work/`).
- `--simulate-only` runs offline workers without touching the game; it cannot verify old pins or authorize publication.
- Inspect every `SIM_DIFF` with `fixtures diff PATH` and `mechcore query`. Approve only explained candidates in `fixtures review`, then publish with `fixtures apply --approved`.

## Sidecar probe channels & reading recordings

What a recording does not hash, a sidecar probe channel writes into the sibling `<stem>.probes/` directory beside it (`--probe <channels>` on `capture` or `fixtures run`):

| Channel | What it shows |
| --- | --- |
| `target_refs` | Each skill's state and attack phase, tick by tick |
| `target_search`, `target_candidate` | What a search scored and its best candidates |
| `skill_attackable_checker` | Every `Check` call with the slot that made it and its lock before and after |
| `rvo_solve`, `rvo_neighbour`, `rvo_vo` | RVO solve inputs, neighbour list, VOs, and gradient traces |
| `projectile_reach` | Each projectile's `IsInRange3D` reach check against `CalculateMaxMoveDistance` |
| `exp_range` | Formations sharing experience before and added by `ExpSystem.AddRangeUnit` |

Query sidecar probes joined with the pure `.mcfr` archive (auto-discovering `<stem>.probes/` and verifying `recording_result_hash`) via `mechtools probe query <recording.mcfr> --sql ...` or `mct probe query <recording.mcfr> --sql ...` (use `--probes game=<dir> --probes sim=<dir>` to compare multiple probe sets, or pass `<probe-dir>` standalone).

Common `mechcore query <recording>` reading notes (run `mechcore query <recording> --schema` for full table schema):

- Battle skill sub-effects reference `skill_id` in `identities_skills`; air-drop direct hits name that release, while summoned units' subsequent attacks name the unit.
- Control beam turning hits have no damage row; inspect `ev_unit_team_changed` and preceding `control` progress (`formation` is null while controlled; `identities_units` retains original deployment).
- Missile projectiles have no launcher in `projectile_released`; look up `identities_missiles` for the contraption index.
- Reborn units keep their ID: `rebirths` holds the waiting task, and `rebirth_count` increments on re-entry without a new creation event.
- `identities_buildings__members` maps building IDs to placement and segment ordinal; a construction's recorder uses the smallest member ID.
- Kill-triggered explosions appear as `damage` naming the unit with no skill.

## Mechanism research & witness verification

1. **Locate and read the real method first.** Use the [decomp skill](../decomp/SKILL.md) to find the C# method, read its decompiled C, and verify exact execution order and fixed-point arithmetic before editing simulator code.
2. **Capture a live witness.** Run `mechtools capture <layout> --to mcfr <out.mcfr> --probe <channels>` (or `--to fight`) to observe the exact tick where the mechanism fires.
3. **Compare with the simulator.** Run `mechcore verify` / `mechcore diff` and `mct probe query` to compare game vs simulator side by side, checking every field the recording does not hash.
4. **Pin the regression.** Save the minimal deterministic fight document under `tests/`, verify it passes `mechcore verify`, and record the rule + `## 锚点` in `knowledge/rules/`.
