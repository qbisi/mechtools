# mechtools

Private Mechabellum alignment toolkit, game-version knowledge base, and Agent skill/plugin repository.

The public repositories [`qbisi/mechcore`](https://github.com/qbisi/mechcore) and [`qbisi/mechpacks`](https://github.com/qbisi/mechpacks) keep zero dependency on this repository; authorized developers assemble it one-way on their local machine.

## Repository Layout

| Path | Cadence | Contents |
| --- | --- | --- |
| `plugin.json`, `mcp_config.json`, `rules/AGENTS.md`, `skills/*/SKILL.md` | Slow-moving | Antigravity native plugin manifest, `mechbench` MCP App side-pane registration, minimal always-on invariants, and 5 general-purpose skills (compatible with Codex / T3 Code) |
| `crates/{adapter,protocol,mechtools}` | Slow-moving | macOS in-process Adapter (`libmechcore_adapter.dylib`), probe protocol, and internal native backend binary |
| `python/mct/`, `pyproject.toml` | Slow-moving | Unified `mct` CLI (`game` / `capture` / `fixtures` / `probe` / `bench` / `decomp` / `rules` / `pack` / `assets` / `corpus` / `check` / `doctor` / `gc`) |
| `docs/tooling/{cli,adapter,session}.md` | Slow-moving | `mct` and Adapter protocol contracts (see [`docs/README.md`](docs/README.md)) |
| `assets/mechabellum/` | Fast-moving | Hand-authored Mechabellum visual sources (`visuals.json`, `unit-codex.json`, `sprites-mechabellum.js`, `models/*.js`) bundled with local `mct assets` outputs into `mechabellum-assets.mpack` by `mct pack overlay` |
| `docs/game/{GAME_VERSION,rules/,terminology/}` | Fast-moving | Private game-version rule manuals, build anchors, and generated terminology tables |

## One-Command Bootstrap

```sh
gh repo clone qbisi/mechtools ~/mechtools
~/mechtools/scripts/setup.sh
```

`setup.sh` automates:

1. **Registering Agent integrations**:
   - Antigravity: `~/.gemini/config/plugins/mechtools -> ~/mechtools` (full plugin bundle, toggleable in the UI)
   - Codex / T3 Code: `~/.agents/skills/<skill> -> ~/mechtools/skills/<skill>` (also linked into `~/.codex/skills/` when `~/.codex` exists)
2. **Installing the unified `mct` CLI**: installed editable into `~/.local/bin/mct` via `uv tool install` (`git pull` takes effect immediately; pass `--extras assets,font,render` for offline asset extraction).
3. **Installing the internal native backend (`mechtools` + `libmechcore_adapter.dylib`)**: downloads the prebuilt macOS arm64 tarball from private GitHub Releases (`tools-v*`) into `~/.local/share/mechtools/bin/` for transparent delegation by `mct` with zero local `target/`; pass `--from-source` when no release is available or when developing `crates/` (build artifacts are isolated in `~/Library/Caches/mechtools/target`); pass `--skills-only` on Linux or machines without the game.
4. **Writing `~/.config/mechtools/config.toml`** and running `mct doctor`.

To remove all local symlinks: `~/mechtools/scripts/setup.sh --unlink`.

## Standalone workbench

Build the UI and release binary in `~/mechbench`. For other locations pass
`--mechbench PATH` to setup or set `mechbench_repo` in config.toml. Update this
setting when moving a checkout. `MECHBENCH_REPO` overrides it for the MCP
launcher, `mct assets preview` and `node --test tests/player/*.test.mjs` (uses uv).
The launcher also accepts `MECHBENCH_BIN` for an installed binary. Preview and
player tests read source files from the checkout and local extracted media
from `<work_root>/player/<GAME_VERSION>/` or `MECHTOOLS_PLAYER_OUT`.

## Cross-Repo Development & `MECHCORE_REV`

- `Cargo.toml` pins core dependencies via `git = "https://github.com/qbisi/mechcore", rev = "..."` (matching root [`MECHCORE_REV`](MECHCORE_REV)).
- To test against uncommitted local `mechcore` changes, create a gitignored `.cargo/config.toml`:

```toml
[patch."https://github.com/qbisi/mechcore"]
mechcore-document = { path = "/Users/<you>/mechcore/crates/document" }
mechcore-mcfr = { path = "/Users/<you>/mechcore/crates/mcfr" }
```

## Cache & `work/` Hygiene

Large local artifacts live under `work_root` (configured via `~/.config/mechtools/config.toml` or `MECHTOOLS_WORK_ROOT`, never committed to Git):

- **`decomp/<build>/` & `inputs/<build>/`**: keep only the latest **N and N-1** full decompilations; older builds are slimmed by `mct gc` to ~28 MiB config snapshots (removing `zword/`, `il2cppdumper/`, `index.sqlite`, `inputs/<ver>/`, and legacy `ghidra/`/`cpp2il/`).
- **`tools/` & `replay/`**: shared across versions.
- **`fixtures/`**: reclaimed by reference count via `mct fixtures gc`.
- **`scratch/`**: temporary investigation directory with a 14-day default TTL.
- **Rust `target/`**: skipped by default when using prebuilt releases; reclaim local `target/debug` anytime via `mct gc --debug-target`.

```sh
mct gc --dry-run                                        # inspect disk usage and reclaimable items (no deletions)
mct gc --execute --keep-decomp 2 --keep-configs         # slim old decomp builds
mct gc --execute --scratch --debug-target --fixtures    # clean scratch, debug target, and stale fixtures
```

## Knowledge Base & Dual-Track Tagging

See [`docs/game/README.md`](docs/game/README.md) (and [`docs/README.md`](docs/README.md) for the full documentation index):

- `mct rules status` / `mct rules list` / `mct rules grep <pattern>` / `mct rules show <topic>` / `mct rules anchors` query and verify rules from any workspace and emit a `STALE` warning whenever `docs/game/GAME_VERSION` trails the target pack.
- **Dual-track tags**:
  - `tools-v<semver>`: tooling and prebuilt binary releases (run `scripts/release.sh tools-v<semver>` locally to upload the macOS arm64 tarball).
  - `game-v<GAME_VERSION>`: immutable snapshot after aligning `docs/game/` to a game release (does not trigger Rust builds), corresponding 1:1 with `mechabellum-v<GAME_VERSION>` in `mechpacks`.
