# `docs/` — Documentation Index

Documentation in this repository is split into two layers by lifecycle and purpose:

| Directory | Cadence | Contents |
| --- | --- | --- |
| [`tooling/`](tooling/) | Slow-moving (`tools-v*`) | `mct` native CLI contract ([`cli.md`](tooling/cli.md)), live-game session acquisition ([`session.md`](tooling/session.md)), and in-process Adapter protocol ([`adapter.md`](tooling/adapter.md)) |
| [`game/`](game/README.md) | Fast-moving (`game-v*`) | Private game-version mechanics manuals ([`game/rules/`](game/rules/)), version pointer ([`game/GAME_VERSION`](game/GAME_VERSION)), and bilingual glossary / generated entity name tables ([`game/terminology/`](game/terminology/README.md)) |

## Query & Self-Check Commands

- Query and validate game mechanics rules: `mct rules status` / `list` / `show <topic>` / `grep <pattern>` / `path [topic]` / `anchors`
- Sync or verify generated entity name tables: `mct pack terminology --check`
- Validate relative links and heading anchors across docs and skills: `mct check docs` / `mct check skills`

## Cross-Repository Documentation

To keep public repositories free of reverse dependencies, the following live outside `mechtools`:

- **Engine-neutral specs, document schemas, and MCFR format**: `mechcore/docs/spec/` (such as `docs/spec/document/layout.md`, `docs/spec/document/action.md`, `docs/spec/mcfr/mcfr.md`, and `docs/spec/simulation/architecture.md`).
- **Versioned data catalogs and live-game regression fixtures**: `mechpacks/packs/mechabellum/data/` and `mechpacks/tests/`.
- **Agent plugin invariants and skills**: repository root [`rules/AGENTS.md`](../rules/AGENTS.md) and [`skills/`](../skills/) (kept at root so the repository remains a valid Antigravity native plugin).
