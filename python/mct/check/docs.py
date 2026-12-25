"""Verify relative markdown links and heading anchors across README.md, rules/, and docs/.

    mct check docs [--docs-dir DIR]
"""

from __future__ import annotations

import argparse
from pathlib import Path
import re
import sys

from .. import env

LINK_RE = re.compile(r"\[[^\]]*\]\(([^)]+)\)")
FENCE_RE = re.compile(r"^\s*```")
HEADING_RE = re.compile(r"^(#{1,6})\s+(.*?)\s*$")


def slug(title: str) -> str:
    """GitHub heading anchor: lowercased, punctuation dropped, spaces hyphened."""
    text = title.replace("`", "")
    text = re.sub(r"[^\w\s-]", "", text, flags=re.UNICODE)
    return re.sub(r"\s+", "-", text.strip()).lower()


def outside_fences(text: str):
    """Yield `(line_number, line)` for lines outside fenced code blocks."""
    fenced = False
    for number, line in enumerate(text.splitlines(), 1):
        if FENCE_RE.match(line):
            fenced = not fenced
            continue
        if not fenced:
            yield number, line


def headings(path: Path) -> set[str]:
    text = path.read_text(encoding="utf-8")
    return {
        slug(m.group(2))
        for _, line in outside_fences(text)
        for m in [HEADING_RE.match(line)]
        if m
    }


def check_markdown_links(
    md_path: Path,
    *,
    rel_base: Path,
    heading_cache: dict[Path, set[str]],
    fail,
    text: str | None = None,
) -> None:
    """Verify every relative markdown link and `#anchor` outside fenced code blocks."""
    content = md_path.read_text(encoding="utf-8") if text is None else text
    rel = md_path.relative_to(rel_base) if md_path.is_relative_to(rel_base) else md_path
    for number, line in outside_fences(content):
        for match in LINK_RE.finditer(line):
            target = match.group(1).strip()
            if not target or target.startswith(("http://", "https://", "mailto:")):
                continue
            file_part, _, anchor = target.partition("#")
            where = f"{rel}:{number}"
            if not file_part:
                if anchor:
                    own_headings = heading_cache.setdefault(md_path, headings(md_path))
                    if anchor not in own_headings:
                        fail(f"{where}: no heading for anchor #{anchor}")
                continue
            resolved = (md_path.parent / file_part).resolve()
            if not resolved.exists():
                fail(f"{where}: broken relative link {target}")
                continue
            if anchor and resolved.is_file() and resolved.suffix.lower() == ".md":
                target_headings = heading_cache.setdefault(resolved, headings(resolved))
                if anchor not in target_headings:
                    fail(f"{where}: {file_part} has no heading for #{anchor}")


def check_docs(docs_dir: Path | None = None, *, tools_root: Path | None = None) -> tuple[int, list[str]]:
    """Run relative-link and anchor checks over repo docs. Returns `(checked_count, problems)`."""
    troot = (tools_root or env.tools_root()).resolve()
    problems: list[str] = []
    md_files: list[Path] = []
    if docs_dir is not None:
        ddir = docs_dir.resolve()
        if not ddir.is_dir():
            problems.append(f"docs directory does not exist: {ddir}")
            return 0, problems
        md_files = sorted(ddir.rglob("*.md"))
        rel_base = ddir
    else:
        readme = troot / "README.md"
        if readme.is_file():
            md_files.append(readme)
        rules_root = troot / "rules"
        if rules_root.is_dir():
            md_files.extend(sorted(rules_root.rglob("*.md")))
        ddir = troot / "docs"
        if not ddir.is_dir():
            problems.append(f"docs directory does not exist: {ddir}")
            return 0, problems
        md_files.extend(sorted(ddir.rglob("*.md")))
        rel_base = troot

    if not md_files:
        problems.append(f"no markdown files found under {ddir}")
        return 0, problems

    heading_cache: dict[Path, set[str]] = {}
    for md_path in md_files:
        check_markdown_links(
            md_path,
            rel_base=rel_base,
            heading_cache=heading_cache,
            fail=problems.append,
        )
    return len(md_files), problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="mct check docs",
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--docs-dir",
        type=Path,
        default=None,
        help="docs directory to check (defaults to README.md, rules/, and docs/)",
    )
    args = parser.parse_args(argv)
    count, problems = check_docs(args.docs_dir)
    for problem in problems:
        print(f"error: {problem}", file=sys.stderr)
    print(f"{count} markdown files checked")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
