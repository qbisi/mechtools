"""Unit tests for `mct.cli` unified command tree, help contract, and `--data-root` plumbing."""

from __future__ import annotations

import contextlib
import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from mct import cli, env


def _run_mct_help_in_process(argv: list[str]) -> tuple[int, str, str]:
    out = io.StringIO()
    err = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            rc = cli.main(argv)
        except SystemExit as exc:
            rc = 0 if exc.code is None else int(exc.code)
    return rc, out.getvalue(), err.getvalue()


def _run_mct_subprocess(argv: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
    child_env = dict(os.environ, PYTHONPATH=str(env.tools_root() / "python"))
    return subprocess.run(
        [sys.executable, "-m", "mct.cli", *argv],
        cwd=cwd,
        env=child_env,
        capture_output=True,
        text=True,
        check=False,
    )


class CliTest(unittest.TestCase):
    def test_root_and_group_help(self) -> None:
        for root_args in ([], ["--help"], ["-h"], ["help"]):
            rc, out, err = _run_mct_help_in_process(root_args)
            self.assertEqual(rc, 0, f"root help failed for {root_args}")
            self.assertEqual(err, "")
            self.assertTrue(out.startswith("usage: mct "), out)
            for group in cli.COMMANDS:
                self.assertIn(group, out)
            for cmd in cli.TOP_COMMANDS:
                self.assertIn(cmd, out)

        for group, subs in cli.COMMANDS.items():
            for group_args in ([group], [group, "--help"], [group, "-h"], [group, "help"], ["help", group]):
                rc, out, err = _run_mct_help_in_process(group_args)
                self.assertEqual(rc, 0, f"group help failed for {group_args}")
                self.assertEqual(err, "")
                self.assertTrue(out.startswith(f"usage: mct [--data-root PATH] {group} "), out)
                for sub in subs:
                    self.assertIn(sub, out)

    def test_unknown_group_or_subcommand_exits_2(self) -> None:
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            self.assertEqual(cli.main(["nonexistent"]), 2)
            self.assertEqual(cli.main(["decomp", "nonexistent"]), 2)
            self.assertEqual(cli.main(["--data-root"]), 2)

    def test_help_normalization_preserves_leaf_positional_help(self) -> None:
        self.assertEqual(cli._normalize_help(["help"]), ["--help"])
        self.assertEqual(cli._normalize_help(["help", "decomp", "query"]), ["decomp", "query", "--help"])
        self.assertEqual(cli._normalize_help(["decomp", "help", "query"]), ["decomp", "query", "--help"])
        self.assertEqual(
            cli._normalize_help(["decomp", "query", "help", "symbols"]),
            ["decomp", "query", "symbols", "--help"],
        )
        # Leaf operands literally named "help" must never be rewritten into `--help`.
        self.assertEqual(cli._normalize_help(["rules", "grep", "help"]), ["rules", "grep", "help"])
        self.assertEqual(
            cli._normalize_help(["decomp", "query", "symbols", "help"]),
            ["decomp", "query", "symbols", "help"],
        )

    def test_all_python_commands_show_full_command_path_without_side_effects(self) -> None:
        paths: list[list[str]] = []
        for cmd, (target, _) in cli.TOP_COMMANDS.items():
            if not target.startswith("@"):
                paths.append([cmd])
        for group, subs in cli.COMMANDS.items():
            for sub, (target, _) in subs.items():
                if target.startswith("@"):
                    continue
                paths.append([group, sub])
                for nested in cli._NESTED_SUBCOMMANDS.get((group, sub), ()):
                    paths.append([group, sub, nested])

        with tempfile.TemporaryDirectory() as tmp:
            cwd = Path(tmp)
            prev_cwd = Path.cwd()
            os.chdir(cwd)
            try:
                for path in paths:
                    expected = f"usage: mct {' '.join(path)}"
                    variants = [
                        [*path, "--help"],
                        [*path, "-h"],
                        ["help", *path],
                    ]
                    if len(path) >= 2:
                        variants.append([path[0], "help", *path[1:]])
                    if len(path) == 3:
                        variants.append([path[0], path[1], "help", path[2]])
                    for argv in variants:
                        rc, out, err = _run_mct_help_in_process(argv)
                        self.assertEqual(rc, 0, f"{argv} failed (err={err!r})")
                        self.assertEqual(err, "", f"{argv} wrote to stderr: {err!r}")
                        self.assertTrue(
                            out.startswith(expected),
                            f"{argv} lost command path: expected {expected!r}, got:\n{out[:200]}",
                        )
                        self.assertEqual(list(cwd.iterdir()), [], f"{argv} created files in cwd")
            finally:
                os.chdir(prev_cwd)

    def test_assets_preview_help_has_no_side_effects_and_rejects_unknown_flags(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cwd = Path(tmp)
            for argv in (
                ["assets", "preview", "--help"],
                ["assets", "preview", "-h"],
                ["help", "assets", "preview"],
                ["assets", "help", "preview"],
            ):
                res = _run_mct_subprocess(argv, cwd)
                self.assertEqual(res.returncode, 0, f"{argv} failed: {res.stderr}")
                self.assertEqual(res.stderr, "")
                self.assertTrue(res.stdout.startswith("usage: mct assets preview "), res.stdout)
                self.assertEqual(list(cwd.iterdir()), [], f"{argv} created files: {list(cwd.iterdir())}")

            bad = _run_mct_subprocess(["assets", "preview", "--unknown-flag"], cwd)
            self.assertEqual(bad.returncode, 2)
            self.assertIn("unknown option", bad.stderr)
            self.assertEqual(list(cwd.iterdir()), [])

    def test_data_root_override_is_scoped_to_invocation(self) -> None:
        before = env._active_data_root
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = cli.main(["--data-root", "/tmp/scoped-root", "--help"])
        self.assertEqual(rc, 0)
        self.assertEqual(env._active_data_root, before)


if __name__ == "__main__":
    unittest.main()
