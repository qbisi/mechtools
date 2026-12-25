"""Single source of truth for mechtools paths, knowledge root, and external binaries.

Separates:
- `tools_root()`     the `mechtools` repository (`crates/`, `python/`, `skills/`, `docs/`)
- `knowledge_root()` the fast-moving game knowledge base (`docs/game/{GAME_VERSION,rules,terminology}`)
- `data_root()`      the versioned pack/fixture repository (`packs/mechabellum/`, `tests/`, optional `GAME_VERSION`)
- `work_root()`      shared local cache storage (`decomp/`, `tools/`, `fixtures/`, `replay/`, `scratch/`)
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

from . import config as mct_config

DEFAULT_STEAM_APP = Path.home() / (
    "Library/Application Support/Steam/steamapps/common/Mechabellum/Mechabellum.app"
)
_VERSION_RE = re.compile(r"[0-9]+(\.[0-9]+)+")
_active_data_root: Path | None = None


def tools_root() -> Path:
    """Return the `mechtools` repository root, independent of where game data lives."""
    for var in ("MECHTOOLS_ROOT", "MECHCORE_TOOLS_ROOT"):
        override = os.environ.get(var)
        if override:
            return Path(override).expanduser().resolve()
    # mechtools/python/mct/env.py -> parents[2] == mechtools/
    return Path(__file__).resolve().parents[2]


def knowledge_root() -> Path:
    """Return the game-version knowledge directory (`<tools_root>/docs/game`)."""
    override = os.environ.get("MECHTOOLS_KNOWLEDGE_ROOT")
    if override:
        return Path(override).expanduser().resolve()
    return tools_root() / "docs" / "game"


def rules_dir() -> Path:
    """Return `<knowledge_root>/rules`."""
    return knowledge_root() / "rules"


def terminology_dir() -> Path:
    """Return `<knowledge_root>/terminology`."""
    return knowledge_root() / "terminology"


def knowledge_version() -> str:
    """Read and validate the game version pinned by `<knowledge_root>/GAME_VERSION`."""
    version_file = knowledge_root() / "GAME_VERSION"
    version = version_file.read_text(encoding="utf-8").strip()
    if not _VERSION_RE.fullmatch(version):
        raise ValueError(f"{version_file} names no game version ({version!r})")
    return version


def set_data_root(path: Path | str | None) -> Path | None:
    """Set (or clear) the process-wide explicit `--data-root` override."""
    global _active_data_root
    if path is None:
        _active_data_root = None
    else:
        _active_data_root = Path(path).expanduser().resolve()
    return _active_data_root


def _is_data_root(candidate: Path) -> bool:
    return (candidate / "GAME_VERSION").is_file() or (
        candidate / "packs" / "mechabellum" / "pack.json"
    ).is_file()


def _find_data_ancestor(start: Path) -> Path | None:
    cur = start.resolve()
    for candidate in (cur, *cur.parents):
        if _is_data_root(candidate):
            return candidate
    return None


def data_root(explicit: Path | str | None = None) -> Path:
    """Locate the game-data root (`GAME_VERSION` or `packs/mechabellum/pack.json`).

    Resolution order:
    1. `explicit` argument
    2. active `--data-root` set via `set_data_root()`
    3. `MECHTOOLS_DATA_ROOT` / `MECHCORE_DATA_ROOT` environment variable
    4. walk up from current working directory
    5. `~/.config/mechtools/config.toml` (`mechpacks_repo`)
    6. fallback: walk up from `tools_root()` (monorepo compatibility)
    """
    if explicit is not None:
        return Path(explicit).expanduser().resolve()
    if _active_data_root is not None:
        return _active_data_root
    for var in ("MECHTOOLS_DATA_ROOT", "MECHCORE_DATA_ROOT"):
        env_val = os.environ.get(var)
        if env_val:
            return Path(env_val).expanduser().resolve()
    found = _find_data_ancestor(Path.cwd())
    if found is not None:
        return found
    cfg = mct_config.load_config()
    if cfg.mechpacks_repo is not None and _is_data_root(cfg.mechpacks_repo):
        return cfg.mechpacks_repo.resolve()
    found = _find_data_ancestor(tools_root())
    if found is not None:
        return found
    raise FileNotFoundError(
        "cannot locate game data root (missing GAME_VERSION or packs/mechabellum/pack.json); "
        "pass --data-root PATH, set MECHTOOLS_DATA_ROOT, or run scripts/setup.sh"
    )


def default_cache_work_root() -> Path:
    """Platform-idiomatic shared cache location for standalone `work/` storage."""
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Caches" / "mechtools" / "work"
    xdg = os.environ.get("XDG_CACHE_HOME")
    if xdg:
        return Path(xdg).expanduser() / "mechtools" / "work"
    return Path.home() / ".cache" / "mechtools" / "work"


def work_root(data: Path | str | None = None) -> Path:
    """Locate the shared local `work/` directory.

    When `data` is omitted:
    1. `MECHTOOLS_WORK_ROOT` / `MECHCORE_WORK_ROOT`
    2. `~/.config/mechtools/config.toml` (`work_root`)
    3. `<git-common-dir-parent>/work` for the discovered `data_root()` if available
    4. platform cache default (`~/Library/Caches/mechtools/work` on macOS)
    """
    if data is None:
        for var in ("MECHTOOLS_WORK_ROOT", "MECHCORE_WORK_ROOT"):
            env_val = os.environ.get(var)
            if env_val:
                return Path(env_val).expanduser().resolve()
        cfg = mct_config.load_config()
        if cfg.work_root is not None:
            return cfg.work_root.resolve()
        try:
            base = data_root()
        except FileNotFoundError:
            return default_cache_work_root()
    else:
        base = data_root(data)
    try:
        result = subprocess.run(
            ["git", "rev-parse", "--path-format=absolute", "--git-common-dir"],
            cwd=base,
            check=True,
            capture_output=True,
            text=True,
        )
        common = Path(result.stdout.strip())
        if common.name == ".git":
            return common.parent / "work"
    except (OSError, subprocess.CalledProcessError):
        pass
    return base / "work"


def decomp_root(data: Path | str | None = None) -> Path:
    """Return `<work_root>/decomp`."""
    return work_root(data) / "decomp"


def pack_dir(data: Path | str | None = None, name: str = "mechabellum") -> Path:
    """Return `<data_root>/packs/<name>`."""
    return data_root(data) / "packs" / name


def catalogs_dir(data: Path | str | None = None) -> Path:
    """Return `<data_root>/packs/mechabellum/data` (the active game pack's data shards)."""
    return pack_dir(data, "mechabellum") / "data"


def game_version(data: Path | str | None = None) -> str:
    """Read and validate the active game version from `<data_root>/GAME_VERSION`
    or `<data_root>/packs/mechabellum/pack.json`."""
    root = data_root(data)
    version_file = root / "GAME_VERSION"
    if version_file.is_file():
        version = version_file.read_text(encoding="utf-8").strip()
        if not _VERSION_RE.fullmatch(version):
            raise ValueError(f"{version_file} names no game version ({version!r})")
        return version
    pack_manifest = root / "packs" / "mechabellum" / "pack.json"
    if pack_manifest.is_file():
        manifest = json.loads(pack_manifest.read_text(encoding="utf-8"))
        version = str(manifest.get("version", "")).strip()
        if not _VERSION_RE.fullmatch(version):
            raise ValueError(f"{pack_manifest} names no game version ({version!r})")
        return version
    raise FileNotFoundError(
        f"cannot read game version under {root} (missing GAME_VERSION and packs/mechabellum/pack.json)"
    )


def steam_app(explicit: Path | str | None = None) -> Path:
    """Locate the installed macOS `Mechabellum.app` bundle."""
    if explicit is not None:
        return Path(explicit).expanduser()
    env_val = os.environ.get("MECHABELLUM_APP")
    if env_val:
        return Path(env_val).expanduser()
    cfg = mct_config.load_config()
    if cfg.game_app is not None:
        return cfg.game_app
    return DEFAULT_STEAM_APP


def steam_data_dir(explicit: Path | str | None = None) -> Path:
    """Locate `Mechabellum.app/Contents/Resources/Data`."""
    if explicit is not None:
        return Path(explicit).expanduser()
    return steam_app() / "Contents/Resources/Data"


def installed_game_version(app: Path | str | None = None) -> str | None:
    """Read `CFBundleShortVersionString` from `Mechabellum.app/Contents/Info.plist`, if installed."""
    plist = steam_app(app) / "Contents" / "Info.plist"
    if not plist.is_file():
        return None
    try:
        import plistlib

        with plist.open("rb") as fh:
            data = plistlib.load(fh)
        val = str(data.get("CFBundleShortVersionString", "")).strip()
        return val if _VERSION_RE.fullmatch(val) else None
    except Exception:
        return None


def mechcore_bin(explicit: Path | str | None = None, *, data: Path | str | None = None) -> Path:
    """Locate `mechcore`: explicit -> MECHCORE_BIN -> config mechcore_repo -> PATH -> `<data_root>/target/release/mechcore`."""
    if explicit is not None:
        return Path(explicit).expanduser()
    env_val = os.environ.get("MECHCORE_BIN")
    if env_val:
        return Path(env_val).expanduser()
    if data is None:
        cfg = mct_config.load_config()
        if cfg.mechcore_repo is not None:
            candidate = cfg.mechcore_repo / "target/release/mechcore"
            if candidate.is_file():
                return candidate
    in_path = shutil.which("mechcore")
    if in_path:
        return Path(in_path)
    return data_root(data) / "target/release/mechcore"


def share_tools_bin() -> Path:
    """Internal native `mechtools` binary location installed by `scripts/setup.sh`."""
    return Path.home() / ".local" / "share" / "mechtools" / "bin" / "mechtools"


def tools_bin(explicit: Path | str | None = None) -> Path:
    """Locate the native `mechtools` backend:
    explicit -> MECHTOOLS_BIN/MECHCORE_TOOLS_BIN -> ~/.local/share/mechtools/bin/mechtools
    -> cargo_target_dir/release/mechtools -> PATH -> `<tools_root>/target/release/mechtools`.
    """
    if explicit is not None:
        return Path(explicit).expanduser()
    for var in ("MECHTOOLS_BIN", "MECHCORE_TOOLS_BIN"):
        env_val = os.environ.get(var)
        if env_val:
            return Path(env_val).expanduser()
    installed = share_tools_bin()
    if installed.is_file():
        return installed
    cfg = mct_config.load_config()
    if cfg.cargo_target_dir is not None:
        candidate = cfg.cargo_target_dir / "release/mechtools"
        if candidate.is_file():
            return candidate
    for name in ("mechtools", "mechcore-tools"):
        in_path = shutil.which(name)
        if in_path:
            return Path(in_path)
    return tools_root() / "target/release/mechtools"


def mechabellum_assets_src() -> Path:
    """Checked-in hand-authored Mechabellum visual sources in `mechtools`."""
    return tools_root() / "assets" / "mechabellum"


def mechbench_repo() -> Path:
    """Locate the standalone workbench checkout used by player tools."""
    override = os.environ.get("MECHBENCH_REPO")
    if override:
        return Path(override).expanduser().resolve()
    return (mct_config.load_config().mechbench_repo or Path.home() / "mechbench").resolve()


def default_player_out(data: Path | str | None = None, build: str | None = None) -> Path:
    """Default local work directory for client-extracted offline player assets.

    Extracted client media (`unit-panels.json`, `arsenal.json`, `tower-cards.json`,
    `officers.json`, `hud-font.css`, `model-sizes.js`, `sandworm-motion.js`,
    `skill-icons.js`) stays under `<work_root>/player/<build>/` and is bundled
    into a local Asset-only Overlay `.mpack` via `mct pack overlay`.
    """
    _ = data
    ver = build or game_version()
    return work_root() / "player" / ver


def extract_data_root_arg(argv: list[str] | None) -> tuple[Path | None, list[str]]:
    """Strip `--data-root PATH` / `--data-root=PATH` before `--` from an argv list."""
    if argv is None:
        return None, []
    found: Path | None = None
    rest: list[str] = []
    idx = 0
    while idx < len(argv):
        token = argv[idx]
        if token == "--":
            rest.extend(argv[idx:])
            break
        if token == "--data-root":
            if idx + 1 >= len(argv):
                raise ValueError("--data-root requires a path")
            found = Path(argv[idx + 1])
            idx += 2
            continue
        if token.startswith("--data-root="):
            found = Path(token.split("=", 1)[1])
            idx += 1
            continue
        rest.append(token)
        idx += 1
    return found, rest
