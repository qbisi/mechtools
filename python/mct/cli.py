"""Unified command-line entry point for mechtools (`mct`).

Usage:
    mct [--data-root PATH] <group> <subcommand> [args...]
"""

from __future__ import annotations

import importlib
import os
import subprocess
import sys
from typing import Callable

from . import env

# Registry: group -> {subcommand: (module_path, help_summary)}
COMMANDS: dict[str, dict[str, tuple[str, str]]] = {
    "decomp": {
        "run": ("mct.decomp.decompile", "Decompile installed game into <work_root>/decomp/<build>"),
        "query": ("mct.decomp.query", "Query symbols, C# declarations, call graph, zword C, and config tables"),
        "zword": ("mct.decomp.zword", "Prepare zword store, decompile methods, inspect native xrefs, diff C"),
        "diff": ("mct.decomp.decomp_diff", "Compare dump.cs declarations or --config tables between two builds"),
        "rules-anchors": ("mct.decomp.rules_anchors", "Check knowledge/rules/ build anchors against dump.cs / arm64"),
        "anchors": ("mct.decomp.rules_anchors", "Alias for rules-anchors"),
        "adapter-check": ("mct.decomp.adapter_check", "Verify Adapter IL2CPP class/field/method/container lookups against dump.cs"),
        "fight-structure": ("mct.decomp.fight_structure", "Summarize GameRiver.Fight architecture from index.sqlite"),
    },
    "pack": {
        "catalog": ("mct.pack.build_catalog", "Assemble or --check the eight fixed catalog shards under packs/mechabellum/data/"),
        "rules": ("mct.pack.name_tables", "Regenerate or --check generated name tables in knowledge/terminology/"),
        "assets": ("mct.pack.hud_assets", "Extract or --check offline player HUD JSON assets"),
        "overlay": ("mct.pack.overlay", "Bundle local offline player assets into an Asset-only Overlay .mpack"),
        "hud-font": ("mct.pack.hud_font", "Subset Xolonium Regular numeric glyphs into hud-font.css"),
        "model-views": ("mct.pack.model_views", "Render unit model views or measure --dimensions into model-sizes.js"),
        "sandworm-motion": ("mct.pack.sandworm_motion", "Extract or --check Sandworm 3D animation kinematics"),
        "skill-icons": ("mct.pack.skill_icons", "Trace native front-facing skill icons into skill-icons.js"),
        "rhino-slash": ("mct.pack.rhino_slash", "Print Rhino strike animation keyframes"),
        "shot-effects": ("mct.pack.shot_effects", "Inspect native weapon projectile VFX prefabs"),
        "preview": ("mct.pack.preview", "Build standalone 3D unit preview HTML via Node"),
    },
    "corpus": {
        "replay": ("mct.corpus.replay", "Sync, locate, or publish spectator matches in mechcore-replay"),
        "collect": ("mct.corpus.collect_replays", "Collect partial matches from live standard 1v1 spectator rooms"),
        "tournament": ("mct.corpus.tournament_replays", "List, download, or publish server tournament replays"),
        "verify": ("mct.corpus.verify_matches", "Verify collected match YAML documents and summarize coverage"),
        "match": ("mct.corpus.match_replays", "Fight local replays vs match-written replays or check --recordings"),
        "export": ("mct.corpus.export_replay_corpus", "Convert local GRBR archive into match YAML and check round-trip"),
        "default-loadout": ("mct.corpus.default_loadout", "Rank default unit technology loadouts from the replay corpus"),
    },
    "probe": {
        "query": ("mct.probe.query", "Query MCFR recordings joined with sidecar probe directories"),
    },
    "rules": {
        "status": ("mct.rules", "Check knowledge/GAME_VERSION freshness against target pack and installed game"),
        "list": ("mct.rules", "List all rule documents under knowledge/rules/ with anchor counts"),
        "path": ("mct.rules", "Print absolute path to knowledge/rules/ or a specific rule topic"),
        "grep": ("mct.rules", "Search across knowledge/rules/ and knowledge/terminology/"),
        "show": ("mct.rules", "Print a knowledge/rules/<topic>.md document with freshness check"),
    },
    "check": {
        "skills": ("mct.check.skills", "Verify CLI commands and relative links across skills/*/SKILL.md"),
    },
}

# Top-level single-word commands that do not need a subcommand group.
TOP_COMMANDS: dict[str, tuple[str, str]] = {
    "doctor": ("mct.doctor", "Verify local mechtools setup, binaries, knowledge freshness, and Agent skill links"),
    "gc": ("mct.gc", "Inspect or reclaim disk space across decomp builds, scratch, fixtures, and Rust target/"),
}


def _print_root_help() -> None:
    print("usage: mct [--data-root PATH] <group> <subcommand> [args...]\n")
    print("Groups:")
    for group, subs in COMMANDS.items():
        names = ", ".join(subs)
        print(f"  {group:<8} {names}")
    print("\nTop-level commands:")
    for cmd, (_, summary) in TOP_COMMANDS.items():
        print(f"  {cmd:<8} {summary}")
    print("\nRun `mct <group> --help` for subcommand descriptions.")


def _print_group_help(group: str) -> None:
    print(f"usage: mct [--data-root PATH] {group} <subcommand> [args...]\n")
    print(f"{group} subcommands:")
    for name, (_, summary) in COMMANDS[group].items():
        print(f"  {name:<18} {summary}")


def _run_preview(argv: list[str]) -> int:
    script = env.tools_root() / "python" / "mct" / "pack" / "preview_3d.mjs"
    cmd = ["node", str(script), *argv]
    child_env = None
    try:
        root = env.data_root()
        child_env = dict(os.environ, MECHTOOLS_DATA_ROOT=str(root), MECHCORE_DATA_ROOT=str(root))
    except FileNotFoundError:
        pass
    return subprocess.run(cmd, env=child_env, check=False).returncode


def _dispatch_target(module_name: str, argv: list[str]) -> int:
    if module_name == "mct.pack.preview":
        return _run_preview(argv)
    module = importlib.import_module(module_name)
    entry: Callable[[list[str] | None], int | None] = module.main
    result = entry(argv)
    return 0 if result is None else int(result)


def main(argv: list[str] | None = None) -> int:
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
        if not rest or rest[0] in ("-h", "--help"):
            _print_root_help()
            return 0

        head = rest[0]
        if head in TOP_COMMANDS:
            module_name, _ = TOP_COMMANDS[head]
            return _dispatch_target(module_name, rest[1:])

        if head not in COMMANDS:
            choices = ", ".join([*COMMANDS, *TOP_COMMANDS])
            print(
                f"mct: unknown command group {head!r}; choose from {choices}",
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

        module_name, _ = COMMANDS[head][subcmd]
        if head == "rules":
            return _dispatch_target(module_name, [subcmd, *rest[2:]])
        return _dispatch_target(module_name, rest[2:])
    finally:
        env.set_data_root(prev_root)


if __name__ == "__main__":
    raise SystemExit(main())
