"""Verify CLI commands and relative links cited in `mechtools/skills/*/SKILL.md`.

    mct check skills [--skills-dir DIR]

Checks every skill under `mechtools/skills/*/SKILL.md`:
1. YAML frontmatter defines `name` and `description`.
2. Every relative markdown link (and optional `#anchor`) resolves.
3. Every cited `mct <command> [<subcmd> [<action>]]` (or `python3 -m mct.cli ...`)
   exists in `mct.cli`.
4. No skill cites legacy direct `mechtools <...>` or `scripts/benchmark.py`
   invocations (everything must go through `mct`).
"""

from __future__ import annotations

import argparse
from pathlib import Path
import re
import shlex
import sys

from .. import cli, env

LINK_RE = re.compile(r"\[[^\]]*\]\(([^)]+)\)")
FENCE_RE = re.compile(r"^\s*```")
HEADING_RE = re.compile(r"^(#{1,6})\s+(.*?)\s*$")
INLINE_CODE_RE = re.compile(r"`([^`\n]+)`")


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


def _split_shell_segments(text: str) -> list[list[str]]:
    """Split a command line into tokenized simple-command segments."""
    segments: list[list[str]] = []
    for raw_seg in re.split(r"(?:&&|\|\||;|\|)", text):
        raw_seg = raw_seg.strip()
        if not raw_seg or raw_seg.startswith("#"):
            continue
        try:
            tokens = shlex.split(raw_seg, comments=True)
        except ValueError:
            tokens = raw_seg.split()
        if tokens:
            segments.append(tokens)
    return segments


def _is_placeholder(token: str) -> bool:
    return (
        token.startswith(("<", "[", "{", "$", "-"))
        or token.endswith((">", "]"))
        or token in ("...", "…")
    )


def _check_mct_invocation(tokens: list[str], where: str, fail) -> None:
    """Validate `mct [--data-root PATH] <command> [<subcmd> [<action>]]`."""
    idx = 0
    while idx < len(tokens):
        tok = tokens[idx]
        if tok == "--data-root":
            idx += 2
            continue
        if tok.startswith("--data-root="):
            idx += 1
            continue
        if tok in ("-h", "--help"):
            return
        break
    if idx >= len(tokens) or _is_placeholder(tokens[idx]):
        return

    head = tokens[idx]
    rest = tokens[idx + 1 :]
    if head == "help":
        if rest:
            _check_mct_invocation(rest, where, fail)
        return
    if head in cli.TOP_COMMANDS:
        return
    if head not in cli.COMMANDS:
        fail(f"{where}: unknown mct command group {head!r}")
        return

    if not rest or _is_placeholder(rest[0]):
        return
    subcmd = rest[0]
    if subcmd == "help":
        if len(rest) >= 2 and not _is_placeholder(rest[1]):
            subcmd = rest[1]
            tail = rest[2:]
        else:
            return
    else:
        tail = rest[1:]

    if subcmd not in cli.COMMANDS[head]:
        fail(f"{where}: unknown mct subcommand `mct {head} {subcmd}`")
        return

    nested = cli._NESTED_SUBCOMMANDS.get((head, subcmd))
    if not nested or not tail:
        return
    # Skip leading options before the 3rd-level action (e.g. `mct decomp query --json symbols`).
    pos = 0
    while pos < len(tail):
        tok = tail[pos]
        if tok in ("--build", "--timezone", "--socket", "--level", "--mechtools", "--mechcore-tools"):
            pos += 2
            continue
        if tok.startswith("-"):
            pos += 1
            continue
        break
    if pos >= len(tail) or _is_placeholder(tail[pos]):
        return
    action = tail[pos]
    if action == "help":
        if pos + 1 < len(tail) and not _is_placeholder(tail[pos + 1]):
            action = tail[pos + 1]
        else:
            return
    if action not in nested:
        fail(f"{where}: unknown mct subcommand `mct {head} {subcmd} {action}`")


def _inspect_command_tokens(
    tokens: list[str],
    tools_vars: set[str],
    where: str,
    fail,
) -> None:
    if not tokens:
        return
    idx = 0
    while idx < len(tokens) and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*=.*", tokens[idx]):
        idx += 1
    if idx >= len(tokens):
        return

    head = tokens[idx]
    rest = tokens[idx + 1 :]

    # Handle `nix-shell -p potrace --run '<inner>'`
    if head == "nix-shell" and "--run" in rest:
        run_idx = rest.index("--run")
        if run_idx + 1 < len(rest):
            for seg in _split_shell_segments(rest[run_idx + 1]):
                _inspect_command_tokens(seg, tools_vars, where, fail)
        return

    # Handle `uv run ... <inner>`
    if head == "uv" and rest and rest[0] == "run":
        pos = 1
        while pos < len(rest):
            tok = rest[pos]
            if tok in ("--project", "--extra", "--with", "--directory", "-C"):
                pos += 2
                continue
            if tok.startswith("-"):
                pos += 1
                continue
            break
        if pos < len(rest):
            _inspect_command_tokens(rest[pos:], tools_vars, where, fail)
        return

    # Handle `python3 -m mct.cli ...`
    if head in ("python", "python3") and len(rest) >= 2 and rest[0] == "-m" and rest[1] == "mct.cli":
        _check_mct_invocation(rest[2:], where, fail)
        return

    # Reject retired standalone scripts
    if head.endswith("scripts/benchmark.py") or any(tok.endswith("scripts/benchmark.py") for tok in rest):
        fail(f"{where}: retired standalone script `scripts/benchmark.py`; use `mct bench run`")
        return

    # Handle direct `mct ...`
    if head == "mct":
        _check_mct_invocation(rest, where, fail)
        return

    # Reject direct `mechtools <cmd>` invocations in skills; all user-facing commands go through `mct`.
    is_tools_bin = (
        (head == "mechtools" and bool(rest) and not rest[0].startswith(("(", "—", "–")))
        or head.endswith("/mechtools")
        or (head.startswith("$") and head.lstrip("${}") in tools_vars)
    )
    if is_tools_bin:
        cited = " ".join([head, *rest[:2]])
        fail(f"{where}: direct `{cited}` invocation is deprecated; use `mct` instead")


def check_frontmatter(path: Path, text: str, where_rel: str, fail) -> None:
    if not text.startswith("---\n"):
        fail(f"{where_rel}: missing YAML frontmatter")
        return
    end = text.find("\n---\n", 4)
    if end == -1:
        fail(f"{where_rel}: unterminated YAML frontmatter")
        return
    body = text[4:end]
    fields: dict[str, str] = {}
    for line in body.splitlines():
        if ":" in line and not line[0].isspace():
            key, val = line.split(":", 1)
            fields[key.strip()] = val.strip()
    if not fields.get("name"):
        fail(f"{where_rel}: frontmatter missing `name`")
    if not fields.get("description"):
        fail(f"{where_rel}: frontmatter missing `description`")


def check_skill_file(
    skill_path: Path,
    *,
    rel_base: Path,
    heading_cache: dict[Path, set[str]],
    fail,
) -> None:
    rel = str(skill_path.relative_to(rel_base)) if skill_path.is_relative_to(rel_base) else str(skill_path)
    text = skill_path.read_text(encoding="utf-8")
    check_frontmatter(skill_path, text, rel, fail)

    # 1. Check relative links and anchors outside code fences.
    for number, line in outside_fences(text):
        for match in LINK_RE.finditer(line):
            target = match.group(1).strip()
            if target.startswith(("http://", "https://", "mailto:")):
                continue
            file_part, _, anchor = target.partition("#")
            where = f"{rel}:{number}"
            if not file_part:
                if anchor:
                    own_headings = heading_cache.setdefault(skill_path, headings(skill_path))
                    if anchor not in own_headings:
                        fail(f"{where}: no heading for anchor #{anchor}")
                continue
            resolved = (skill_path.parent / file_part).resolve()
            if not resolved.exists():
                fail(f"{where}: broken relative link {target}")
                continue
            if anchor and resolved.suffix.lower() == ".md":
                target_headings = heading_cache.setdefault(resolved, headings(resolved))
                if anchor not in target_headings:
                    fail(f"{where}: {file_part} has no heading for #{anchor}")

    # 2. Check cited `mct` commands in fenced blocks and inline code.
    fenced = False
    tools_vars: set[str] = set()
    lines = text.splitlines()
    continued = ""
    continued_line = 0
    for number, line in enumerate(lines, 1):
        if FENCE_RE.match(line):
            if fenced and continued:
                for seg in _split_shell_segments(continued):
                    _inspect_command_tokens(seg, tools_vars, f"{rel}:{continued_line}", fail)
                continued = ""
            fenced = not fenced
            if not fenced:
                tools_vars.clear()
            continue

        if fenced:
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                continue
            var_match = re.fullmatch(r"([A-Za-z_][A-Za-z0-9_]*)=(.+)", stripped)
            if var_match and "mechtools" in var_match.group(2):
                tools_vars.add(var_match.group(1))
                continue
            if continued:
                continued += " " + stripped
            else:
                continued = stripped
                continued_line = number
            if continued.endswith("\\"):
                continued = continued[:-1].rstrip()
                continue
            for seg in _split_shell_segments(continued):
                _inspect_command_tokens(seg, tools_vars, f"{rel}:{continued_line}", fail)
            continued = ""
        else:
            for code in INLINE_CODE_RE.findall(line):
                for seg in _split_shell_segments(code):
                    _inspect_command_tokens(seg, set(), f"{rel}:{number}", fail)


def check_skills(skills_dir: Path | None = None, *, tools_root: Path | None = None) -> tuple[int, list[str]]:
    """Run all checks over `skills_dir/*/SKILL.md`. Returns `(checked_count, problems)`."""
    troot = (tools_root or env.tools_root()).resolve()
    sdir = (skills_dir or (troot / "skills")).resolve()
    problems: list[str] = []
    if not sdir.is_dir():
        problems.append(f"skills directory does not exist: {sdir}")
        return 0, problems

    skill_files = sorted(sdir.glob("*/SKILL.md"))
    if not skill_files:
        problems.append(f"no */SKILL.md files found under {sdir}")
        return 0, problems

    heading_cache: dict[Path, set[str]] = {}
    for skill_path in skill_files:
        check_skill_file(
            skill_path,
            rel_base=troot,
            heading_cache=heading_cache,
            fail=problems.append,
        )
    return len(skill_files), problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="mct check skills",
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--skills-dir",
        type=Path,
        default=None,
        help="skills directory to check (defaults to <tools_root>/skills)",
    )
    args = parser.parse_args(argv)
    count, problems = check_skills(args.skills_dir)
    for problem in problems:
        print(f"error: {problem}", file=sys.stderr)
    print(f"{count} skill files checked")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
