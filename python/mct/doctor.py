"""Environment and health diagnostics for standalone `mechtools`.

    mct doctor [--json]
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

from . import config as mct_config
from . import env, gc, rules


def _symlink_status(link_path: Path, expected_target: Path) -> str:
    if not link_path.exists() and not link_path.is_symlink():
        return "missing"
    try:
        resolved = link_path.resolve()
    except OSError:
        return "broken"
    if resolved == expected_target.resolve():
        return "ok"
    return f"other ({resolved})"


def collect_diagnostics() -> dict[str, object]:
    troot = env.tools_root()
    cfg_path = mct_config.config_path()
    cfg = mct_config.load_config(cfg_path)
    kver, tver, iver, stale = rules.freshness_report()

    try:
        droot: str | None = str(env.data_root())
    except FileNotFoundError:
        droot = None

    wroot = env.work_root()
    decomp_dir = wroot / "decomp"
    decomp_builds = (
        sorted(p.name for p in decomp_dir.iterdir() if p.is_dir() and p.name[0].isdigit())
        if decomp_dir.is_dir()
        else []
    )

    tools_bin = env.tools_bin()
    adapter_candidates = [
        tools_bin.parent / "libmechcore_adapter.dylib",
        tools_bin.parent.parent / "lib" / "libmechcore_adapter.dylib",
    ]
    adapter_found = next((str(p) for p in adapter_candidates if p.is_file()), None)

    try:
        mc_bin = env.mechcore_bin()
        mc_bin_str: str | None = str(mc_bin) if mc_bin.is_file() else f"missing ({mc_bin})"
    except FileNotFoundError:
        mc_bin_str = "missing"

    home = Path.home()
    skill_names = sorted(p.parent.name for p in (troot / "skills").glob("*/SKILL.md"))
    agents_skills_dir = home / ".agents" / "skills"
    agent_links = {
        "antigravity_plugin": _symlink_status(home / ".gemini" / "config" / "plugins" / "mechtools", troot),
        "agents_skills": {
            name: _symlink_status(agents_skills_dir / name, troot / "skills" / name)
            for name in skill_names
        },
    }

    return {
        "tools_root": str(troot),
        "config_path": str(cfg_path),
        "config_exists": cfg_path.is_file(),
        "config": cfg.as_dict(),
        "data_root": droot,
        "work_root": str(wroot),
        "work_root_bytes": gc._path_size(wroot) if wroot.is_dir() else 0,
        "decomp_builds": decomp_builds,
        "knowledge_version": kver,
        "target_version": tver,
        "installed_game_version": iver,
        "knowledge_stale": stale,
        "mechtools_bin": str(tools_bin) if tools_bin.is_file() else f"missing ({tools_bin})",
        "adapter_dylib": adapter_found or "missing",
        "mechcore_bin": mc_bin_str,
        "agent_links": agent_links,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="mct doctor", description=__doc__)
    parser.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    args = parser.parse_args(argv)

    diag = collect_diagnostics()
    if args.json:
        print(json.dumps(diag, indent=2, ensure_ascii=False))
        return 1 if diag["knowledge_stale"] else 0

    print(f"tools_root    : {diag['tools_root']}")
    print(f"config        : {diag['config_path']} ({'present' if diag['config_exists'] else 'missing'})")
    print(f"data_root     : {diag['data_root'] or '(not configured)'}")
    print(
        f"work_root     : {diag['work_root']} "
        f"({gc.format_bytes(int(diag['work_root_bytes']))}, {len(diag['decomp_builds'])} decomp builds)"
    )
    print(f"mechtools bin : {diag['mechtools_bin']}")
    print(f"adapter dylib : {diag['adapter_dylib']}")
    print(f"mechcore bin  : {diag['mechcore_bin']}")
    print(
        f"versions      : knowledge={diag['knowledge_version']}  "
        f"target={diag['target_version']}  installed={diag['installed_game_version']}"
    )
    if diag["knowledge_stale"]:
        print(
            f"  WARNING: knowledge base is STALE; run `mct decomp rules-anchors --since {diag['knowledge_version']}`",
            file=sys.stderr,
        )
    links = diag["agent_links"]
    print(f"antigravity   : {links['antigravity_plugin']}")
    skill_summary = ", ".join(f"{k}={v}" for k, v in links["agents_skills"].items())
    print(f"codex/t3code  : {skill_summary}")
    return 1 if diag["knowledge_stale"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
