"""Unified command-line entry point for mechtools (`mct`).

Usage:
    mct [--data-root PATH] <command> [subcommand] [args...]
"""

from __future__ import annotations

import importlib
import os
import subprocess
import sys
from typing import Callable

from . import env

# Dispatch target markers:
# - "@native:<cmd>"  -> delegate to internal Rust `mechtools` binary
# - "@node:preview"  -> run `python/mct/assets/preview_3d.mjs` via Node
# - "<module.path>"  -> invoke Python module's `main(argv)`

COMMANDS: dict[str, dict[str, tuple[str, str]]] = {
    "game": {
        "start": ("@native:game", "Start or reuse a game and leave it at the main menu"),
        "status": ("@native:game", "Print current game status and shared queue snapshot"),
        "stop": ("@native:game", "Stop the running game (or active match with --match)"),
        "watch": ("@native:game", "Capture one live standard 1v1 spectator partial replay"),
        "tournament": ("@native:game", "Query or download server tournament replays (list|page|download)"),
    },
    "fixtures": {
        "plan": ("@native:fixtures", "Validate tracked fixtures and report cache coverage"),
        "run": ("@native:fixtures", "Run live-game captures and offline simulator workers"),
        "retry": ("@native:fixtures", "Retry unfinished, failed, divergent, or simulation-only fixtures"),
        "status": ("@native:fixtures", "Show run counts, failures, or clustered SIM_DIFF summaries"),
        "diff": ("@native:fixtures", "Run `mechcore diff` on cached game vs simulator recordings"),
        "review": ("@native:fixtures", "Inspect grouped update candidates and record approvals"),
        "apply": ("@native:fixtures", "Preflight and write approved candidate updates"),
        "gc": ("@native:fixtures", "Delete unreferenced cached recordings and orphaned probes"),
    },
    "probe": {
        "query": ("@native:probe", "Query MCFR recordings joined with sidecar probe directories"),
    },
    "bench": {
        "run": ("mct.bench", "Compare native fast replay settlement against resident mechcore rpc"),
        "game": ("@native:bench", "Time one native fast-battle settlement round against a GRBR replay"),
    },
    "decomp": {
        "run": ("mct.decomp.decompile", "Decompile installed game into <work_root>/decomp/<build>"),
        "query": ("mct.decomp.query", "Query symbols, C# declarations, call graph, zword C, config tables, and skills"),
        "zword": ("mct.decomp.zword", "Prepare zword store, decompile methods, inspect native xrefs, diff C"),
        "diff": ("mct.decomp.decomp_diff", "Compare dump.cs declarations or --config tables between two builds"),
        "fight-structure": ("mct.decomp.fight_structure", "Summarize GameRiver.Fight architecture from index.sqlite"),
    },
    "rules": {
        "status": ("mct.rules", "Check docs/game/GAME_VERSION freshness against target pack and installed game"),
        "list": ("mct.rules", "List all rule documents under docs/game/rules/ with anchor counts"),
        "show": ("mct.rules", "Print a docs/game/rules/<topic>.md document with freshness check"),
        "grep": ("mct.rules", "Search across docs/game/rules/ and docs/game/terminology/"),
        "path": ("mct.rules", "Print absolute path to docs/game/rules/ or a specific rule topic"),
        "anchors": ("mct.rules_anchors", "Check docs/game/rules/ build anchors against dump.cs / arm64"),
    },
    "pack": {
        "catalog": ("mct.pack.build_catalog", "Assemble or --check the eight fixed catalog shards under packs/mechabellum/data/"),
        "terminology": ("mct.pack.name_tables", "Regenerate or --check generated name tables in docs/game/terminology/"),
        "overlay": ("mct.pack.overlay", "Bundle local offline player assets into an Asset-only Overlay .mpack"),
    },
    "assets": {
        "hud": ("mct.assets.hud_assets", "Extract or --check offline player HUD JSON assets"),
        "font": ("mct.assets.hud_font", "Subset Xolonium Regular numeric glyphs into hud-font.css"),
        "models": ("mct.assets.model_views", "Render unit model views or measure --dimensions into model-sizes.js"),
        "sandworm": ("mct.assets.sandworm_motion", "Extract or --check Sandworm 3D animation kinematics"),
        "skill-icons": ("mct.assets.skill_icons", "Trace native front-facing skill icons into skill-icons.js"),
        "rhino-slash": ("mct.assets.rhino_slash", "Print Rhino strike animation keyframes"),
        "shot-effects": ("mct.assets.shot_effects", "Inspect native weapon projectile VFX prefabs"),
        "preview": ("@node:preview", "Build standalone 3D unit preview HTML via Node"),
    },
    "corpus": {
        "sync": ("mct.corpus.replay", "Fetch qbisi/mechcore-replay at master into <work_root>/replay/"),
        "path": ("mct.corpus.replay", "Print local path to the synced replay corpus or a version subdir"),
        "collect": ("mct.corpus.collect_replays", "Collect partial matches from live standard 1v1 spectator rooms"),
        "publish": ("mct.corpus.replay", "Publish collected spectator match YAML files into matches/<build>/"),
        "tournament": ("mct.corpus.tournament_replays", "List, download, or publish server tournament replays"),
        "verify": ("mct.corpus.verify_matches", "Verify collected match YAML documents and summarize coverage"),
        "match": ("mct.corpus.match_replays", "Fight local replays vs match-written replays or check --recordings"),
        "export": ("mct.corpus.export_replay_corpus", "Convert local GRBR archive into match YAML and check round-trip"),
        "default-loadout": ("mct.corpus.default_loadout", "Rank default unit technology loadouts from the replay corpus"),
    },
    "check": {
        "docs": ("mct.check.docs", "Verify relative markdown links and heading anchors across README.md and docs/"),
        "skills": ("mct.check.skills", "Verify CLI commands and relative links across skills/*/SKILL.md"),
        "adapter": ("mct.check.adapter", "Verify Adapter IL2CPP class/field/method/container lookups against dump.cs"),
    },
}

# Top-level single-word commands that do not need a subcommand group.
TOP_COMMANDS: dict[str, tuple[str, str]] = {
    "capture": ("@native:capture", "Capture a live-game MCFR recording or fight document"),
    "doctor": ("mct.doctor", "Verify local mechtools setup, binaries, knowledge freshness, and Agent skill links"),
    "gc": ("mct.gc", "Inspect or reclaim disk space across decomp builds, scratch, fixtures, and Rust target/"),
    "help": ("@builtin:help", "Show help for mct or any command path (e.g. `mct help decomp query`)"),
}

# Subcommands whose Python module receives `[subcmd, *args]` under parent prog `mct <group>`.
_PASS_SUBCMD_MODULES: frozenset[str] = frozenset({"mct.rules", "mct.corpus.replay"})

# 3-level subcommands whose immediate child token can itself be `help`.
_NESTED_SUBCOMMANDS: dict[tuple[str, str], tuple[str, ...]] = {
    ("game", "tournament"): ("list", "page", "download"),
    ("decomp", "query"): ("symbols", "calls", "c", "cs", "data", "skills"),
    ("decomp", "zword"): ("prepare", "decompile", "callers", "callees", "diff"),
    ("corpus", "tournament"): ("list", "download", "publish"),
}


def _print_root_help() -> None:
    print("usage: mct [--data-root PATH] <command> [subcommand] [args...]\n")
    print("Command groups:")
    for group, subs in COMMANDS.items():
        names = ", ".join(subs)
        print(f"  {group:<10} {names}")
    print("\nTop-level commands:")
    for cmd, (_, summary) in TOP_COMMANDS.items():
        print(f"  {cmd:<10} {summary}")
    print("\nRun `mct <command> --help` or `mct help <command> [subcommand]` for details.")


def _print_group_help(group: str) -> None:
    print(f"usage: mct [--data-root PATH] {group} <subcommand> [args...]\n")
    print(f"{group} subcommands:")
    for name, (_, summary) in COMMANDS[group].items():
        print(f"  {name:<18} {summary}")
    print(f"\nRun `mct {group} <subcommand> --help` for subcommand options.")


def _child_env() -> dict[str, str]:
    child_env = dict(os.environ)
    child_env["MCT_PROG"] = "mct"
    try:
        root = env.data_root()
        child_env["MECHTOOLS_DATA_ROOT"] = str(root)
        child_env["MECHCORE_DATA_ROOT"] = str(root)
    except FileNotFoundError:
        pass
    return child_env


def _run_preview(argv: list[str]) -> int:
    script = env.tools_root() / "python" / "mct" / "assets" / "preview_3d.mjs"
    cmd = ["node", str(script), *argv]
    child_env = _child_env()
    # Node handles usage and invalid arguments before loading the catalog.
    if len(argv) == 1 and not argv[0].startswith("-") and "MECHCORE_DATA_ROOT" in child_env:
        child_env["MECHBENCH_REPO"] = str(env.mechbench_repo())
        if not child_env.get("MECHTOOLS_PLAYER_OUT"):
            child_env["MECHTOOLS_PLAYER_OUT"] = str(env.default_player_out())
    return subprocess.run(cmd, env=child_env, check=False).returncode


def _run_native(native_argv: list[str], *, use_exec: bool) -> int:
    binary = env.tools_bin()
    if not binary.is_file():
        cmd_label = " ".join(["mct", *native_argv[:2]])
        print(
            f"{cmd_label}: native mechtools binary not found at {binary}\n"
            "Install it with `scripts/setup.sh`, build with `cargo build --release`, "
            "or set MECHTOOLS_BIN.",
            file=sys.stderr,
        )
        return 5
    child_env = _child_env()
    if use_exec:
        os.execve(str(binary), [str(binary), *native_argv], child_env)
    return subprocess.run([str(binary), *native_argv], env=child_env, check=False).returncode


def _dispatch_python(module_name: str, argv: list[str]) -> int:
    module = importlib.import_module(module_name)
    entry: Callable[[list[str] | None], int | None] = module.main
    result = entry(argv)
    return 0 if result is None else int(result)


def _normalize_help(rest: list[str]) -> list[str]:
    """Normalize `help` subcommands into trailing `--help` without intercepting leaf operands."""
    if not rest:
        return ["--help"]
    if rest[0] == "help":
        tail = rest[1:]
        if not tail:
            return ["--help"]
        if any(tok in ("-h", "--help") for tok in tail):
            return tail
        return [*tail, "--help"]
    if rest[0] in COMMANDS and len(rest) >= 2 and rest[1] == "help":
        tail = rest[2:]
        if not tail:
            return [rest[0], "--help"]
        if any(tok in ("-h", "--help") for tok in tail):
            return [rest[0], *tail]
        return [rest[0], *tail, "--help"]
    if (
        len(rest) >= 3
        and (rest[0], rest[1]) in _NESTED_SUBCOMMANDS
        and rest[2] == "help"
    ):
        tail = rest[3:]
        if not tail:
            return [rest[0], rest[1], "--help"]
        if any(tok in ("-h", "--help") for tok in tail):
            return [rest[0], rest[1], *tail]
        return [rest[0], rest[1], *tail, "--help"]
    return rest


def main(argv: list[str] | None = None) -> int:
    use_exec = argv is None
    raw_argv = list(sys.argv[1:] if argv is None else argv)
    try:
        data_root, rest = env.extract_data_root_arg(raw_argv)
    except ValueError as exc:
        print(f"mct: {exc}", file=sys.stderr)
        return 2

    prev_root = env._active_data_root
    if data_root is not None:
        env.set_data_root(data_root)
    try:
        rest = _normalize_help(rest)
        if not rest or rest[0] in ("-h", "--help"):
            _print_root_help()
            return 0

        head = rest[0]
        if head in TOP_COMMANDS:
            target, _ = TOP_COMMANDS[head]
            if target.startswith("@native:"):
                native_cmd = target.split(":", 1)[1]
                return _run_native([native_cmd, *rest[1:]], use_exec=use_exec)
            return _dispatch_python(target, rest[1:])

        if head not in COMMANDS:
            choices = ", ".join([*COMMANDS, *TOP_COMMANDS])
            print(
                f"mct: unknown command {head!r}; choose from {choices}",
                file=sys.stderr,
            )
            return 2

        if len(rest) == 1 or rest[1] in ("-h", "--help"):
            _print_group_help(head)
            return 0

        subcmd = rest[1]
        if subcmd not in COMMANDS[head]:
            print(
                f"mct {head}: unknown subcommand {subcmd!r}; choose from {', '.join(COMMANDS[head])}",
                file=sys.stderr,
            )
            return 2

        target, _ = COMMANDS[head][subcmd]
        sub_args = rest[2:]
        if target.startswith("@native:"):
            native_cmd = target.split(":", 1)[1]
            return _run_native([native_cmd, subcmd, *sub_args], use_exec=use_exec)
        if target == "@node:preview":
            return _run_preview(sub_args)
        if target in _PASS_SUBCMD_MODULES:
            return _dispatch_python(target, [subcmd, *sub_args])
        return _dispatch_python(target, sub_args)
    finally:
        env.set_data_root(prev_root)


if __name__ == "__main__":
    raise SystemExit(main())
