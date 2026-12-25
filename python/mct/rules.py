"""Cross-workspace query & freshness checker for `docs/game/rules/` and `docs/game/terminology/`.

    mct rules status
    mct rules list
    mct rules path [TOPIC]
    mct rules grep PATTERN
    mct rules show TOPIC
    mct rules anchors [--since OLD] [--build NEW]
"""

from __future__ import annotations

import argparse
from pathlib import Path
import re
import sys

from . import env, rules_anchors


def freshness_report() -> tuple[str | None, str | None, str | None, bool]:
    """Return `(knowledge_ver, target_ver, installed_ver, is_stale)`."""
    try:
        kver = env.knowledge_version()
    except (OSError, ValueError):
        kver = None
    try:
        tver = env.game_version()
    except (OSError, ValueError, FileNotFoundError):
        tver = None
    iver = env.installed_game_version()
    stale = bool(kver and tver and kver != tver)
    return kver, tver, iver, stale


def warn_if_stale() -> bool:
    kver, tver, _, stale = freshness_report()
    if stale:
        print(
            f"warning: STALE knowledge base (knowledge={kver}, target={tver}); "
            f"run `mct rules anchors --since {kver}` to inspect drift",
            file=sys.stderr,
        )
    return stale


def _resolve_topic(topic: str) -> Path:
    rdir = env.rules_dir()
    name = topic[:-3] if topic.endswith(".md") else topic
    candidate = rdir / f"{name}.md"
    if candidate.is_file():
        return candidate
    raise FileNotFoundError(f"no rule document for topic {topic!r} under {rdir}")


def _title_of(path: Path) -> str:
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("# "):
            return line[2:].strip()
    return path.stem


def _cmd_status(_args: argparse.Namespace) -> int:
    kver, tver, iver, stale = freshness_report()
    print(f"knowledge_root: {env.knowledge_root()}")
    print(f"knowledge_ver : {kver or '(missing)'}")
    print(f"target_ver    : {tver or '(unavailable)'}")
    print(f"installed_ver : {iver or '(not installed)'}")
    if stale:
        print(
            f"status        : STALE (knowledge={kver}, target={tver}) — "
            f"run `mct rules anchors --since {kver}`"
        )
        return 1
    if kver is None:
        print("status        : MISSING docs/game/GAME_VERSION")
        return 1
    print("status        : OK")
    return 0


def _cmd_list(_args: argparse.Namespace) -> int:
    warn_if_stale()
    rdir = env.rules_dir()
    if not rdir.is_dir():
        print(f"error: rules directory not found: {rdir}", file=sys.stderr)
        return 1
    for path in sorted(rdir.glob("*.md")):
        if path.name == "README.md":
            continue
        lines = path.read_text(encoding="utf-8").splitlines()
        anchors = sum(len(a) for _, a in rules_anchors.read_items(path))
        print(f"{path.stem:<28} {len(lines):>4}L  {anchors:>3} anchors  {_title_of(path)}")
    return 0


def _cmd_path(args: argparse.Namespace) -> int:
    warn_if_stale()
    if not args.topic:
        print(env.rules_dir())
        return 0
    try:
        print(_resolve_topic(args.topic))
        return 0
    except FileNotFoundError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


def _cmd_show(args: argparse.Namespace) -> int:
    warn_if_stale()
    try:
        path = _resolve_topic(args.topic)
    except FileNotFoundError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    sys.stdout.write(path.read_text(encoding="utf-8"))
    return 0


def _cmd_grep(args: argparse.Namespace) -> int:
    warn_if_stale()
    flags = 0 if args.case_sensitive else re.IGNORECASE
    try:
        regex = re.compile(args.pattern, flags)
    except re.error as exc:
        print(f"error: invalid regex {args.pattern!r}: {exc}", file=sys.stderr)
        return 2
    roots = [env.rules_dir(), env.terminology_dir()]
    base = env.knowledge_root()
    matches = 0
    for root in roots:
        if not root.is_dir():
            continue
        for path in sorted(root.rglob("*.md")):
            rel = path.relative_to(base)
            for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                if regex.search(line):
                    print(f"{rel}:{lineno}: {line}")
                    matches += 1
                    if args.limit and matches >= args.limit:
                        return 0
    return 0 if matches else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="mct rules", description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)

    p_status = sub.add_parser("status", help="check docs/game/GAME_VERSION freshness")
    p_status.set_defaults(func=_cmd_status)

    p_list = sub.add_parser("list", help="list all rule documents")
    p_list.set_defaults(func=_cmd_list)

    p_path = sub.add_parser("path", help="print absolute path to rules dir or topic")
    p_path.add_argument("topic", nargs="?", default=None)
    p_path.set_defaults(func=_cmd_path)

    p_show = sub.add_parser("show", help="print a rule document")
    p_show.add_argument("topic")
    p_show.set_defaults(func=_cmd_show)

    p_grep = sub.add_parser("grep", help="search rules and terminology")
    p_grep.add_argument("pattern")
    p_grep.add_argument("-s", "--case-sensitive", action="store_true")
    p_grep.add_argument("-n", "--limit", type=int, default=0)
    p_grep.set_defaults(func=_cmd_grep)

    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
