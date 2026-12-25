---
name: decomp
description: Prepare local Mechabellum build decompilation artifacts, query C# declarations, arm64 call graphs, decompiled C, config tables, and docs/game/rules anchors, and compare builds.
---

# Local Game Decompilation

> Guardrails: keep dumps, indexes, and cached C local under `<work_root>/decomp/<build>/` (never commit `work/`). Check `mct rules status` before citing `docs/game/rules/` docs.

Commands use the installed `mct` CLI (`scripts/setup.sh`). Pass `--data-root PATH` (or set `MECHTOOLS_DATA_ROOT`) when overriding `~/.config/mechtools/config.toml`.

## Query first

`mct decomp query` defaults to the active build version. Pass `--build BUILD` or `--json` before the subcommand.

```sh
mct decomp query --json symbols BuffItemController --assembly GRFight
mct decomp query cs BuffItemController
mct decomp query calls BuffItemController.Add --direction both
mct decomp query calls BuffItemController.Add --native --direction both
mct decomp query c FogSandController.PerformItemEffect
mct decomp query data buffDatas --id 4007 --describe
mct decomp query skills 3003001
```

- `symbols`, `cs`, and default `calls` read `index.sqlite` and `il2cppdumper/dump.cs` (types, arm64 field offsets, properties, method signatures, and direct arm64 `BL`/`B` edges). Use `mct decomp fight-structure` to summarize `GameRiver.Fight` modules and derived-property dependencies.
- `calls --native` queries full arm64 xrefs via `zword` (including data references and indirect/vtable sites). Use `mct decomp zword` directly for `callers`, `callees`, or batch `decompile`.
- `data` reads AssetRipper's typed config tables with localized English names; rows whose `limitedScene` contains only `8` and `9` belong to Interstellar Expedition (outside standard 1v1). `skills` prints `MechSkillGroupData` rows with Q32.32 `FPoint` values converted to units.

## Query private rule docs from any workspace

```sh
mct rules status
mct rules list
mct rules grep BuffItemController
mct rules show combat
mct rules path combat
mct rules anchors --since OLD
```

## Prepare an installed build

Only a machine with the matching macOS game installed can prepare a fresh dump. Select a non-default install with `--game PATH` or `MECHABELLUM_APP`.

```sh
mct decomp run
```

Pinned tools (Il2CppDumper, private arm64 .NET runtime, `zword`, AssetRipper) are fetched into `<work_root>/tools/` and verified by SHA-256 on first use. Completed steps are skipped automatically; redo specific steps with `--force dylib,zword,config,manifest,index` or `--force all`.

| Step | Inputs and outputs under `<work_root>/decomp/<build>/` |
| --- | --- |
| `dylib` | Extract the arm64 slice of universal `GameAssembly.dylib` into `<work_root>/inputs/<build>/GameAssembly-arm64.dylib`. |
| `zword` | Run Il2CppDumper (`il2cppdumper/{dump.cs,script.json,il2cpp.h}`), flatten C structs into `zword/meta.sqlite`, import the slice and symbols into the shared `<work_root>/decomp/zword-store-*/`, and write `zword-manifest.json`. |
| `config` | Load the full `.app` in headless AssetRipper and export `config-data-container.json` plus `<file>/<Class>.json`. |
| `manifest` | Write `game-manifest.json` with artifact SHA-256 hashes, Steam `buildid`, tools, and export inventory. |
| `index` | Build `index.sqlite` from `dump.cs` declarations and direct arm64 `BL`/`B` call edges. |

For arm64 preparation alone, run `mct decomp zword prepare`. If Steam updates files under the same game version, `mct decomp run` refuses partial reuse; review the recorded vs installed Steam `buildid` before running `--force all`.

## Compare builds, check anchors, and reclaim disk space

```sh
mct decomp diff OLD NEW
mct decomp diff OLD NEW --config
mct decomp query --build NEW c FogSandController.PerformItemEffect --since OLD
mct rules anchors --since OLD
mct check adapter --build NEW
mct gc --dry-run
```

- `mct check adapter` verifies every literal IL2CPP class, field, method, and `Dictionary`/`SyncDictionary` lookup in `crates/adapter/src/` against `dump.cs` before launching the game.
- `mct rules anchors --since OLD` classifies moved anchors as `[RED]` (declaration changed / removed) or `[YELLOW]` (arm64 body changed only).
- `mct gc` enforces the N / N-1 full-decomp window (slimming older builds to ~28 MiB config snapshots) and cleans stale scratch/target caches.
