---
name: corpus
description: Sync, collect, download, verify, replay-compare, and analyze match documents in the append-only mechcore-replay corpus.
---

# Replay Corpus Operations

> Guardrails: use `--level 0` for background collection/downloads. Match documents are always generated and never hand-corrected; native GRBR inputs remain local under `<work_root>/`.

Collected match documents are published to `qbisi/mechcore-replay` under `matches/<version>/<BattleID>-rN.yaml` (spectator captures) and `tournaments/<date>-<region>/<BattleID>.yaml` (server tournament downloads).

## Sync and verify matches

```sh
mct corpus replay sync
mct corpus replay path
mct corpus verify
mct corpus verify --build current --json-out work/scratch/coverage.json
```

- `mct corpus replay sync` fetches `qbisi/mechcore-replay` at `master` into `<work_root>/replay/`.
- `mct corpus verify` runs `mechcore verify` in parallel batches over `tournaments/` and `matches/` (or `--match-dir <dir>`), reporting transition coverage, unequal leaves, diverging rounds, refused rounds, and per-build pass counts.

## Collect live spectator captures

Requires an online game (started automatically at `--level 0` when none is running):

```sh
mct corpus collect --duration-seconds 120 --output-dir work/scratch/watch
mct corpus replay publish --source work/scratch/watch --dry-run
mct corpus replay publish --source work/scratch/watch
```

`mct corpus collect` invokes `mechtools game watch --level 0` to enter live standard 1v1 rooms at round 2+, converts each GRBR into `BattleID-rN.yaml` and anonymizes player names to `blue`/`red`, removes GRBR on success, and tracks a 60-second room cooldown in `.watch-visits.json`. `mct corpus replay publish` files each match under `matches/<build>/` using its header's `build`, verifies the final state matches round `N` and that player names are anonymized, skips identical bytes, and refuses conflicting bytes.

## Download and publish server tournaments

Requires an online game for `list` and `download` (via `mechtools game tournament <list|page|download>`, defaulting to `--level 0`):

```sh
mechtools game start --online --level 0
mct corpus tournament list
mct corpus tournament download --id 12345 --output-dir work/scratch/tournaments --publish
mct corpus tournament publish --source work/scratch/tournaments --dry-run
mct corpus tournament publish --source work/scratch/tournaments
```

- Pass `--timezone Asia/Shanghai` before the subcommand for repeatable `YYYY-MM-DD-region` directory dates across machines.
- Native GRBRs, original `.rep` protobuf downloads (supplying opening `elo_score`), tournament metadata, and resumable manifests stay under `<output-dir>/<date>-<region>/.downloads/`. Opening-only replays and pre-round-limit double-positive-core endings are recorded as `skipped` (`opening_only` / `early_termination`) and do not block publication.
- Only validated, anonymized (`blue`/`red` player names) `<BattleID>.yaml` match files are published to `tournaments/<date>-<region>/`.

## Local GRBR round-trip, live replay comparison, and loadout stats

```sh
mct corpus export --replay-dir <grbr-dir>
mct corpus match --replay-dir <grbr-dir>
mct corpus match --recordings <mcfr-dir>
mct corpus default-loadout work/replay
```

- `mct corpus export` converts local `.grbr` files into anonymized match YAML (`blue`/`red` player names) and verifies GRBR round-trip byte identity.
- `mct corpus match` fights every round from both the original GRBR and the match-written GRBR via `mechtools capture`, comparing MCFR content hashes and verifying fight-decided leaves (`core_damage`, `exp`, `contraptions`, `standing`); `--recordings` checks those leaves offline over existing `mNN-rRR.mcfr` files.
- `mct corpus default-loadout` ranks current-version player technology choices across `matches/` and `tournaments/`.
