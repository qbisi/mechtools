---
name: pack-build
description: Assemble the eight versionless catalog shards, regenerate docs/game/terminology name tables, extract offline player assets, and bundle local Asset-only Overlay .mpack files.
---

# Build Packing: Catalogs, Rule Name Tables, and Player Assets

> Guardrails: copyrighted client artwork, fonts, icons, and models must NEVER be committed to `mechpacks`; package them locally as an Asset-only Overlay `.mpack` via `mct pack overlay`.

All packing commands read local exports from `<work_root>/decomp/<build>/` (prepared by the [decomp skill](../decomp/SKILL.md)) and resolve the data repository via `--data-root`, `MECHTOOLS_DATA_ROOT`, CWD walk-up, or `~/.config/mechtools/config.toml`.

## 1. Static catalog shards (`packs/mechabellum/data/`)

Regenerate or byte-verify all eight compact-leaf JSON shards (`meta.json`, `units.json`, `technologies.json`, `maps.json`, `commander_skills.json`, `equipments.json`, `officers.json`, `reinforcements.json`):

```sh
mct pack catalog
mct pack catalog --check
```

Pass `--output-dir DIR` to write outside `<data_root>/packs/mechabellum/data/` or `--build BUILD` to target another local decompilation. Update `packs/mechabellum/compat/aliases.json` and `packs/mechabellum/compat/retired.json` by hand when entity slugs rename or reinforcement cards retire.

## 2. Generated name tables (`docs/game/terminology/`)

Synchronize or verify every `<!-- names: <kind> -->` table in `docs/game/terminology/` from `packs/mechabellum/data/` (pure stdlib):

```sh
mct pack terminology
mct pack terminology --check
```

## 3. Offline player assets & local Asset-only Overlay `.mpack`

Hand-authored Mechabellum visual sources (`visuals.json`, `unit-codex.json`, `sprites-mechabellum.js`, `models/*.js`) live under `mechtools/assets/mechabellum/`. Client-extracted media generators live under `mct assets`, write by default into `<work_root>/player/<GAME_VERSION>/` (never into `mechcore` or `mechpacks`), and require optional extras (`assets`, `font`, `render`) when extracting from local Unity files.

```sh
mct assets hud
mct assets hud --check
mct assets hud --only officers --check
mct assets models --dimensions write
mct assets sandworm --write
mct assets font
nix-shell -p potrace --run 'mct assets skill-icons'
mct pack overlay --install
```

`mct pack overlay` merges `mechtools/assets/mechabellum/` + `<work_root>/player/<GAME_VERSION>/` into a single `mechabellum-assets.mpack` (`kind: "overlay"`, `extends: "mechabellum"`), verifies HUD catalog coverage, and with `--install` registers it in the local Pack Store via `mechcore pack add` (rule `blake3` fingerprint remains identical). Keep extracted assets outside the standalone `mechbench_repo` checkout. Attach the overlay to a profile so `mechbench` loads all 2D/3D/HUD/VFX assets dynamically via `mechcore rpc`:

```sh
mechcore pack profile set mechabellum --base packs/mechabellum --overlay mechabellum-assets
```

## 4. Reference inspections (local only)

Render unit reference views, inspect Rhino/VFX prefabs, or generate the standalone 3D unit preview HTML into `<work_root>/scratch/`:

```sh
mct assets models [sprite...]
mct assets rhino-slash
mct assets shot-effects
mct assets preview work/scratch/units.html
```
