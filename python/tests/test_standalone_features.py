"""Unit tests for standalone mechtools features: config, gc, rules, doctor, pack.json discovery."""

from __future__ import annotations

import contextlib
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from mct import cli, config, env, gc, rules


class StandaloneFeaturesTest(unittest.TestCase):
    def test_config_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = Path(tmp) / "config.toml"
            original = config.Config(
                mechcore_repo=Path("/opt/mechcore"),
                mechpacks_repo=Path("/opt/mechpacks"),
                work_root=Path("/var/cache/mechtools/work"),
                cargo_target_dir=Path("/var/cache/mechtools/target"),
            )
            config.save_config(original, cfg_path)
            loaded = config.load_config(cfg_path)
            self.assertEqual(loaded, original)

    def test_game_version_reads_pack_json_when_game_version_file_absent(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            pdir = repo / "packs" / "mechabellum"
            pdir.mkdir(parents=True)
            (pdir / "pack.json").write_text(
                json.dumps({"id": "mechabellum", "version": "1.2.3.4"}),
                encoding="utf-8",
            )
            self.assertEqual(env.game_version(repo), "1.2.3.4")

    def test_gc_window_slims_old_decomp_and_prunes_legacy(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp) / "work"
            for ver in ("1.0.0.1", "1.1.0.2", "1.2.0.3"):
                vdir = work / "decomp" / ver
                for sub in ("zword", "il2cppdumper", "level0"):
                    (vdir / sub).mkdir(parents=True)
                    (vdir / sub / "data.bin").write_bytes(b"x" * 100)
                (vdir / "index.sqlite").write_bytes(b"y" * 50)
                (vdir / "config-data-container.json").write_text("{}", encoding="utf-8")
                inp = work / "inputs" / ver
                inp.mkdir(parents=True)
                (inp / "slice.dylib").write_bytes(b"z" * 40)
            # Legacy ghidra dir even on kept build
            (work / "decomp" / "1.1.0.2" / "ghidra").mkdir()
            (work / "decomp" / "1.1.0.2" / "ghidra" / "proj.gpr").write_bytes(b"g" * 80)

            plan = gc.plan_gc(work_root=work, keep_decomp=2, keep_configs=True)
            rel_paths = {str(item.path.relative_to(work)) for item in plan}
            self.assertIn("decomp/1.1.0.2/ghidra", rel_paths)
            self.assertIn("decomp/1.0.0.1/zword", rel_paths)
            self.assertIn("decomp/1.0.0.1/il2cppdumper", rel_paths)
            self.assertIn("decomp/1.0.0.1/index.sqlite", rel_paths)
            self.assertIn("inputs/1.0.0.1", rel_paths)
            # Config snapshot on old build and kept builds remain untouched
            self.assertNotIn("decomp/1.0.0.1/level0", rel_paths)
            self.assertNotIn("decomp/1.0.0.1/config-data-container.json", rel_paths)
            self.assertNotIn("decomp/1.2.0.3/zword", rel_paths)
            self.assertNotIn("inputs/1.2.0.3", rel_paths)

    def test_rules_status_detects_staleness_and_lists_topics(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            kroot = base / "knowledge"
            (kroot / "rules").mkdir(parents=True)
            (kroot / "terminology").mkdir(parents=True)
            (kroot / "GAME_VERSION").write_text("1.0.0.1\n", encoding="utf-8")
            (kroot / "rules" / "sample.md").write_text(
                "# Sample Rule\n\n## Anchors\n\n- Behavior: `Foo.Bar`\n",
                encoding="utf-8",
            )
            droot = base / "data"
            droot.mkdir()
            (droot / "GAME_VERSION").write_text("1.0.0.2\n", encoding="utf-8")

            with mock.patch.dict(
                os.environ,
                {
                    "MECHTOOLS_KNOWLEDGE_ROOT": str(kroot),
                    "MECHTOOLS_DATA_ROOT": str(droot),
                },
            ):
                out = io.StringIO()
                with contextlib.redirect_stdout(out):
                    rc = cli.main(["rules", "status"])
                self.assertEqual(rc, 1)
                self.assertIn("STALE", out.getvalue())

                out_list = io.StringIO()
                err_list = io.StringIO()
                with contextlib.redirect_stdout(out_list), contextlib.redirect_stderr(err_list):
                    rc_list = cli.main(["rules", "list"])
                self.assertEqual(rc_list, 0)
                self.assertIn("sample", out_list.getvalue())
                self.assertIn("1 anchors", out_list.getvalue())
                self.assertIn("STALE", err_list.getvalue())

                out_grep = io.StringIO()
                err_grep = io.StringIO()
                with contextlib.redirect_stdout(out_grep), contextlib.redirect_stderr(err_grep):
                    rc_grep = cli.main(["rules", "grep", "Foo\\.Bar"])
                self.assertEqual(rc_grep, 0)
                self.assertIn("rules/sample.md", out_grep.getvalue())


if __name__ == "__main__":
    unittest.main()
