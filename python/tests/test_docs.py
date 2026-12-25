"""Unit tests for `mct.check.docs`."""

from __future__ import annotations

from pathlib import Path
import tempfile
import unittest

from mct.check import docs


class DocsCheckTest(unittest.TestCase):
    def test_real_mechtools_docs_pass(self) -> None:
        count, problems = docs.check_docs()
        self.assertGreaterEqual(count, 50)
        self.assertEqual(problems, [])

    def test_detects_broken_links_and_anchors(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "docs").mkdir()
            (root / "docs" / "target.md").write_text("# Target\n\n## Existing\n", encoding="utf-8")
            (root / "docs" / "index.md").write_text(
                """\
# Index

See [ok](target.md#existing), [missing](missing.md), [bad](target.md#missing), and [self](#nope).
""",
                encoding="utf-8",
            )
            count, problems = docs.check_docs(root / "docs")
            self.assertEqual(count, 2)
            joined = "\n".join(problems)
            self.assertIn("broken relative link missing.md", joined)
            self.assertIn("target.md has no heading for #missing", joined)
            self.assertIn("no heading for anchor #nope", joined)


if __name__ == "__main__":
    unittest.main()
