---
name: pack-build
description: Assemble the eight versionless catalog shards, regenerate knowledge/terminology name tables, extract offline player assets, and bundle local Asset-only Overlay .mpack files.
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

## 2. Generated name tables (`knowledge/terminology/`)

Synchronize or verify every `<!-- names: <kind> -->` table in `knowledge/terminology/` from `packs/mechabellum/data/` (pure stdlib):

```sh
mct pack terminology
mct pack terminology --check
```

## 3. Offline player assets & local Asset-only Overlay `.mpack`

Client media generators live under `mct assets`, accept `--out DIR` / `--output-dir DIR` and `--data PATH` (defaulting to `MECHABELLUM_APP/Contents/Resources/Data`), and require optional extras (`assets`, `font`, `render`) when extracting from local Unity files.

```sh
mct assets hud
mct assets hud --check
mct assets hud --only officers --check
mct assets models --dimensions write
mct assets sandworm --write
mct assets font
nix-shell -p potrace --run 'mct assets skill-icons'
mct pack overlay --assets-dir <local-assets-dir> --out /tmp/mechabellum-assets.mpack
```

Install the generated local overlay with `mechcore pack add /tmp/mechabellum-assets.mpack` (rule `blake3` fingerprint remains identical).

## 4. Reference inspections (local only)

Render unit reference views, inspect Rhino/VFX prefabs, or generate the standalone 3D unit preview HTML into `<work_root>/scratch/`:

```sh
mct assets models [sprite...]
mct assets rhino-slash
mct assets shot-effects
mct assets preview work/scratch/units.html
```
