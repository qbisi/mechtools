---
name: upgrade-version
description: Orchestrate a full Mechabellum version upgrade across release auditing, decompilation, knowledge/rules refresh, catalog packing, mechanics/asset alignment, and live-game fixture re-recording.
---

# Upgrading to a New Game Version

> Guardrails: never write five-part game version strings in `mechcore` core crates or `docs/spec/`; keep pinned hashes sourced exclusively from live-game recordings; finish by tagging `game-v<NEW>` in `mechtools` and `mechabellum-v<NEW>` in `mechpacks`.

This skill orchestrates the four focused tool skills:
1. [decomp](../decomp/SKILL.md) — prepare the installed build, verify Adapter lookups, diff builds, and triage `knowledge/rules/` anchors (`RED` / `YELLOW` / `GREEN`).
2. [pack-build](../pack-build/SKILL.md) — regenerate `packs/mechabellum/data/` shards, `knowledge/terminology/` name tables, and local Asset-only Overlay `.mpack`.
3. [capture-and-align](../capture-and-align/SKILL.md) — re-record and review tracked fights and probes against the live game.
4. [corpus](../corpus/SKILL.md) — sync historical matches and smoke-test migration/verification.

## Stage 0 — Establish the release and scope

Run `mct doctor` first. For a notes-only request, report findings here and stop. For an upgrade, save the old version from `knowledge/GAME_VERSION` before editing. Inspect `Mechabellum.app/Contents/Info.plist` and Steam's `appmanifest_669330.acf` (`buildid` and branch). A new Steam `buildid` alone does not advance the version.

1. Review official Steam announcements (`https://steamcommunity.com/app/669330/announcements/?l=english`) and Steam News (`https://store.steampowered.com/news/app/669330`) from after the old release through the target, separating live from test-server notes and standard 1v1 from other modes. Cross-check `?l=schinese` when details conflict.
2. Map each announced change to the affected catalog table, C# method, rule document, or fixture. Treat notes as leads; verify everything against the build and recordings, including undocumented changes.

## Stage 1 — Decompile and audit the installed build

Follow the [decomp skill](../decomp/SKILL.md):

```sh
mct decomp run
mct decomp adapter-check --build <new-build>
mct decomp diff <old-build> <new-build>
mct decomp diff <old-build> <new-build> --config
```

Ignore config rows restricted exclusively to `limitedScene` values `8` and `9` (Interstellar Expedition). Reconcile all diffs with the Stage 0 checklist.

## Stage 2 — Advance version, triage anchors, and repack catalogs

1. Record renamed entity slugs in `packs/mechabellum/compat/aliases.json` and retired 1v1 reinforcement cards in `packs/mechabellum/compat/retired.json`.
2. Update `packs/mechabellum/pack.json` (and `GAME_VERSION` if still in monorepo transition) to `<new-build>`.
3. Triage moved rule anchors (`[RED]` mandatory, `[YELLOW]` inspect C diff, `[GREEN]` skip):
   ```sh
   mct decomp rules-anchors --since <old-build> --build <new-build>
   ```
4. Update extractors in `mechtools/python/mct/pack/` and `mechcore` catalog structs if new 1v1 tables or semantic fields appeared.
5. Regenerate and verify catalogs via the [pack-build skill](../pack-build/SKILL.md):
   ```sh
   mct pack catalog
   mct pack catalog --check
   ```

## Stage 3 — Mechanics, knowledge, assets, fixtures, and finalization

1. Implement combat, equipment, layout, or economy mechanics changes in `mechcore` by mirroring the build (`ISkillOwner`, `IAttacker`).
2. Update `knowledge/rules/` for every `[RED]` and functionally changed `[YELLOW]` anchor, update `knowledge/GAME_VERSION` to `<new-build>`, verify anchors, and refresh `knowledge/terminology/`:
   ```sh
   mct decomp rules-anchors
   mct pack rules
   mct rules status
   ```
3. Refresh offline player assets and optionally bundle a local overlay per [pack-build](../pack-build/SKILL.md) (`mct pack assets`, `mct pack overlay`).
4. Migrate renamed slugs in tracked tests, ensure release builds of `mechcore` and `mechtools`, and re-record every tracked fight and probe via [capture-and-align](../capture-and-align/SKILL.md):
   ```sh
   mechtools fixtures plan --all
   mechtools fixtures run --all --level 0
   mechtools fixtures status --diffs
   mechtools fixtures review
   mechtools fixtures apply --approved
   ```
5. Run final checks across affected repos:
   - `mct check skills` and `mct doctor`
   - `mechcore`: `cargo fmt --all -- --check`, `cargo clippy --workspace --all-targets -- -D warnings`, `cargo test --workspace`
   - `mechpacks`: conformance suite + `mechabellum-v<new-build>` Release `.mpack`
   - `mechtools`: commit updated `knowledge/` and tag `game-v<new-build>`
   - Corpus smoke check: `mct corpus replay sync` and `mechcore migrate` on prior-version match documents
   - Cache hygiene: `mct gc --dry-run` (then `--execute` with `--keep-decomp 2 --keep-configs --fixtures` once merged)
