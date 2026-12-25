"""Unit tests for native Rust backend dispatch (`game`, `capture`, `fixtures`, `probe`, `bench game`)."""

from __future__ import annotations

import contextlib
import io
import os
from pathlib import Path
import stat
import tempfile
import unittest
from unittest import mock

from mct import cli


class NativeDispatchTest(unittest.TestCase):
    def test_missing_binary_reports_helpful_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "no-such-mechtools"
            err = io.StringIO()
            with (
                mock.patch.dict(os.environ, {"MECHTOOLS_BIN": str(missing)}),
                contextlib.redirect_stderr(err),
            ):
                rc = cli.main(["probe", "query", "--schema", "recording.mcfr"])
            self.assertEqual(rc, 5)
            msg = err.getvalue()
            self.assertIn("not found", msg)
            self.assertIn("MECHTOOLS_BIN", msg)

    def test_delegates_arguments_and_mct_prog_to_native_backend(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            stub = Path(tmp) / "mechtools"
            log = Path(tmp) / "args.txt"
            prog_log = Path(tmp) / "prog.txt"
            stub.write_text(
                f"#!/bin/sh\nprintf '%s' \"$MCT_PROG\" > {prog_log!s}\nprintf '%s\\n' \"$@\" > {log!s}\nexit 0\n",
                encoding="utf-8",
            )
            stub.chmod(stub.stat().st_mode | stat.S_IXUSR)

            cases = [
                (
                    ["probe", "query", "fight.mcfr", "--probes", "sim=sim.probes", "--sql", "SELECT 1"],
                    ["probe", "query", "fight.mcfr", "--probes", "sim=sim.probes", "--sql", "SELECT 1"],
                ),
                (
                    ["capture", "in.yaml", "--to", "mcfr", "out.mcfr", "--level", "0"],
                    ["capture", "in.yaml", "--to", "mcfr", "out.mcfr", "--level", "0"],
                ),
                (
                    ["game", "start", "--online", "--level", "0"],
                    ["game", "start", "--online", "--level", "0"],
                ),
                (
                    ["fixtures", "run", "--all", "--level", "0"],
                    ["fixtures", "run", "--all", "--level", "0"],
                ),
                (
                    ["bench", "game", "in.grbr", "--round", "5", "--mode", "bare"],
                    ["bench", "game", "in.grbr", "--round", "5", "--mode", "bare"],
                ),
            ]
            with mock.patch.dict(os.environ, {"MECHTOOLS_BIN": str(stub)}):
                for argv, expected in cases:
                    rc = cli.main(argv)
                    self.assertEqual(rc, 0, f"failed for {argv}")
                    self.assertEqual(prog_log.read_text(encoding="utf-8"), "mct")
                    self.assertEqual(log.read_text(encoding="utf-8").splitlines(), expected)

    def test_propagates_nonzero_exit_code(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            stub = Path(tmp) / "mechtools"
            stub.write_text("#!/bin/sh\nexit 3\n", encoding="utf-8")
            stub.chmod(stub.stat().st_mode | stat.S_IXUSR)
            with mock.patch.dict(os.environ, {"MECHTOOLS_BIN": str(stub)}):
                rc = cli.main(["probe", "query", "fight.mcfr", "--sql", "SELECT 1"])
            self.assertEqual(rc, 3)


if __name__ == "__main__":
    unittest.main()
