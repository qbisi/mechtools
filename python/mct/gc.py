"""Tiered cache and artifact garbage collection for `mechtools`.

    mct gc [--dry-run] [--execute] [--keep-decomp 2] [--keep-configs|--no-keep-configs]
           [--scratch] [--scratch-days 14] [--debug-target] [--all-target] [--fixtures]

Defaults to `--dry-run` so running `mct gc` with no flags reports current disk
usage and reclaimable candidates without deleting anything.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

from . import config as mct_config
from . import env

_VERSION_DIR_RE = re.compile(r"^\d+(?:\.\d+)+$")
_LEGACY_DECOMP_SUBDIRS: tuple[str, ...] = ("ghidra", "cpp2il")
_HEAVY_DECOMP_ITEMS: tuple[str, ...] = ("zword", "il2cppdumper", "index.sqlite", "zword-manifest.json")
_SCRATCH_SUBDIRS: tuple[str, ...] = ("scratch", "check", "tournaments")


@dataclass(frozen=True)
class ReclaimItem:
    category: str
    path: Path
    bytes: int
    reason: str


def _version_key(name: str) -> tuple[int, ...]:
    return tuple(int(part) for part in name.split("."))


def _path_size(path: Path) -> int:
    if path.is_symlink():
        return 0
    if path.is_file():
        try:
            return path.stat().st_size
        except OSError:
            return 0
    total = 0
    if path.is_dir():
        for root, _, files in os.walk(path, followlinks=False):
            for fname in files:
                try:
                    total += os.lstat(os.path.join(root, fname)).st_size
                except OSError:
                    pass
    return total


def format_bytes(num: int) -> str:
    value = float(num)
    for unit in ("B", "KiB", "MiB", "GiB", "TiB"):
        if value < 1024.0 or unit == "TiB":
            return f"{value:.1f} {unit}" if unit != "B" else f"{int(value)} B"
        value /= 1024.0
    return f"{num} B"


def _delete_path(path: Path) -> None:
    if path.is_symlink() or path.is_file():
        path.unlink(missing_ok=True)
    elif path.is_dir():
        shutil.rmtree(path)


def plan_gc(
    *,
    work_root: Path,
    keep_decomp: int = 2,
    keep_configs: bool = True,
    include_scratch: bool = False,
    scratch_days: int = 14,
    include_debug_target: bool = False,
    include_all_target: bool = False,
    target_dirs: list[Path] | None = None,
    now: float | None = None,
) -> list[ReclaimItem]:
    """Compute reclaimable artifacts without mutating disk."""
    items: list[ReclaimItem] = []
    now_ts = time.time() if now is None else now

    # 1. Decomp builds: keep newest `keep_decomp` full; prune legacy subdirs everywhere;
    #    slim or drop builds older than the window plus their `inputs/<ver>`.
    decomp_dir = work_root / "decomp"
    inputs_dir = work_root / "inputs"
    kept_versions: set[str] = set()
    if decomp_dir.is_dir():
        version_dirs = sorted(
            (p for p in decomp_dir.iterdir() if p.is_dir() and _VERSION_DIR_RE.fullmatch(p.name)),
            key=lambda p: _version_key(p.name),
            reverse=True,
        )
        kept = version_dirs[: max(0, keep_decomp)]
        older = version_dirs[max(0, keep_decomp) :]
        kept_versions = {p.name for p in kept}

        for vdir in kept:
            for legacy in _LEGACY_DECOMP_SUBDIRS:
                cand = vdir / legacy
                if cand.exists():
                    items.append(
                        ReclaimItem("decomp-legacy", cand, _path_size(cand), f"obsolete {legacy} artifact")
                    )

        for vdir in older:
            if keep_configs:
                for sub in (*_LEGACY_DECOMP_SUBDIRS, *_HEAVY_DECOMP_ITEMS):
                    cand = vdir / sub
                    if cand.exists():
                        items.append(
                            ReclaimItem(
                                "decomp-slim",
                                cand,
                                _path_size(cand),
                                f"older than N-{keep_decomp - 1} window (keeping config snapshot)",
                            )
                        )
            else:
                items.append(
                    ReclaimItem(
                        "decomp-old",
                        vdir,
                        _path_size(vdir),
                        f"older than N-{keep_decomp - 1} window",
                    )
                )

    if inputs_dir.is_dir():
        for entry in sorted(inputs_dir.iterdir()):
            if entry.is_dir() and _VERSION_DIR_RE.fullmatch(entry.name) and entry.name not in kept_versions:
                items.append(
                    ReclaimItem(
                        "inputs-old",
                        entry,
                        _path_size(entry),
                        "arm64 slice outside active decomp window",
                    )
                )

    # 2. Scratch directories older than `scratch_days`.
    if include_scratch:
        cutoff = now_ts - max(0, scratch_days) * 86400
        for name in _SCRATCH_SUBDIRS:
            sdir = work_root / name
            if not sdir.is_dir():
                continue
            for entry in sorted(sdir.iterdir()):
                try:
                    mtime = entry.stat().st_mtime
                except OSError:
                    continue
                if scratch_days == 0 or mtime <= cutoff:
                    items.append(
                        ReclaimItem(
                            "scratch",
                            entry,
                            _path_size(entry),
                            f"temporary artifact (>{scratch_days}d)" if scratch_days else "temporary artifact",
                        )
                    )

    # 3. Rust target/ directories.
    if include_debug_target or include_all_target:
        seen: set[Path] = set()
        for tdir in target_dirs or []:
            resolved = tdir.expanduser().resolve()
            if resolved in seen or not resolved.is_dir():
                continue
            seen.add(resolved)
            if include_all_target:
                items.append(ReclaimItem("rust-target", resolved, _path_size(resolved), "full Cargo target/ cache"))
            elif include_debug_target:
                dbg = resolved / "debug"
                if dbg.is_dir():
                    items.append(ReclaimItem("rust-target", dbg, _path_size(dbg), "Cargo target/debug cache"))

    return items


def _discover_target_dirs() -> list[Path]:
    candidates: list[Path] = [env.tools_root() / "target"]
    env_target = os.environ.get("CARGO_TARGET_DIR")
    if env_target:
        candidates.append(Path(env_target))
    cfg = mct_config.load_config()
    if cfg.cargo_target_dir is not None:
        candidates.append(cfg.cargo_target_dir)
    if sys.platform == "darwin":
        candidates.append(Path.home() / "Library" / "Caches" / "mechtools" / "target")
    else:
        candidates.append(Path.home() / ".cache" / "mechtools" / "target")
    return candidates


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="mct gc", description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="report candidates without deleting (default)")
    parser.add_argument("--execute", action="store_true", help="actually delete planned items")
    parser.add_argument("--keep-decomp", type=int, default=2, help="number of recent full decomp builds to retain (default: 2)")
    parser.add_argument(
        "--keep-configs",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="keep ~28 MiB config snapshots for older decomp builds (default: true)",
    )
    parser.add_argument("--scratch", action="store_true", help="include scratch/check/tournaments artifacts")
    parser.add_argument("--scratch-days", type=int, default=14, help="age threshold in days for --scratch (0 = all)")
    parser.add_argument("--debug-target", action="store_true", help="include Cargo target/debug directories")
    parser.add_argument("--all-target", action="store_true", help="include entire Cargo target/ directories")
    parser.add_argument("--fixtures", action="store_true", help="also invoke `mechtools fixtures gc`")
    args = parser.parse_args(argv)

    execute = args.execute and not args.dry_run
    work = env.work_root()
    plan = plan_gc(
        work_root=work,
        keep_decomp=args.keep_decomp,
        keep_configs=args.keep_configs,
        include_scratch=args.scratch,
        scratch_days=args.scratch_days,
        include_debug_target=args.debug_target,
        include_all_target=args.all_target,
        target_dirs=_discover_target_dirs(),
    )

    print(f"work_root: {work}")
    if work.is_dir():
        for child in sorted(work.iterdir()):
            if child.is_dir():
                print(f"  {child.name:<16} {format_bytes(_path_size(child)):>10}")

    total = sum(item.bytes for item in plan)
    if not plan:
        print("\nNothing to reclaim for the selected scope.")
    else:
        verb = "Reclaiming" if execute else "Would reclaim"
        print(f"\n{verb} {len(plan)} item(s), {format_bytes(total)} total:")
        for item in plan:
            print(f"  [{item.category:<13}] {format_bytes(item.bytes):>10}  {item.path}  ({item.reason})")
            if execute:
                _delete_path(item.path)
        if not execute:
            print("\nDry run only. Pass --execute to delete.")

    if args.fixtures:
        binary = env.tools_bin()
        if binary.is_file():
            cmd = [str(binary), "fixtures", "gc"]
            if not execute:
                cmd.append("--dry-run")
            res = subprocess.run(cmd, check=False)
            if res.returncode != 0:
                return res.returncode
        else:
            print(f"warning: skipping fixtures gc (mechtools binary not found at {binary})", file=sys.stderr)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
