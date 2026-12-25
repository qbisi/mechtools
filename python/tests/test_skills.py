"""Unit tests for `mct.check.skills`."""

from __future__ import annotations

from pathlib import Path
import tempfile
import unittest

from mct.check import skills


class SkillsCheckTest(unittest.TestCase):
    def test_real_mechtools_skills_pass(self) -> None:
        count, problems = skills.check_skills()
        self.assertEqual(count, 5)
        self.assertEqual(problems, [])

    def test_detects_broken_links_anchors_frontmatter_and_unknown_or_deprecated_commands(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            skill_dir = root / "skills" / "broken"
            skill_dir.mkdir(parents=True)
            (root / "docs").mkdir()
            (root / "docs" / "real.md").write_text("# Real Doc\n\n## Valid Heading\n", encoding="utf-8")

            (skill_dir / "SKILL.md").write_text(
                """\
---
name: broken
---

See [missing](../../docs/missing.md) and [bad anchor](../../docs/real.md#nope).

Run `mct decomp nonexistent` and `mct fixtures bogus`.

```sh
mct bogus-group sub
mct game bogus-verb
mct game tournament bogus-action
mechtools game start
uv run scripts/benchmark.py foo.yaml
```
""",
                encoding="utf-8",
            )

            count, problems = skills.check_skills(root / "skills")
            self.assertEqual(count, 1)
            joined = "\n".join(problems)
            self.assertIn("frontmatter missing `description`", joined)
            self.assertIn("broken relative link ../../docs/missing.md", joined)
            self.assertIn("no heading for #nope", joined)
            self.assertIn("unknown mct subcommand `mct decomp nonexistent`", joined)
            self.assertIn("unknown mct subcommand `mct fixtures bogus`", joined)
            self.assertIn("unknown mct command group 'bogus-group'", joined)
            self.assertIn("unknown mct subcommand `mct game bogus-verb`", joined)
            self.assertIn("unknown mct subcommand `mct game tournament bogus-action`", joined)
            self.assertIn("direct `mechtools game start` invocation is deprecated", joined)
            self.assertIn("retired standalone script `scripts/benchmark.py`", joined)


if __name__ == "__main__":
    unittest.main()
