"""Unit tests for `mct.rules_anchors` section and anchor parsing."""

from __future__ import annotations

from pathlib import Path
import tempfile
import unittest

from mct import rules_anchors


class RulesAnchorsParsingTest(unittest.TestCase):
    def test_parses_compact_anchor_section(self) -> None:
        doc = """\
# Sample Rule

Body text does not parse `IgnoredType.IgnoredMethod`.

## Anchors

- Core update: `FightingState.Update`, `FightCoreSystem.TeamUpdate`,
  and explicit interface `FightMech.GameRiver.Fight.IAttacker.IsAttackingEnergyShield`
- Nested class: `Outer.Inner.Run`

## Unresolved

- Mentioning `Unresolved.SkipMe` here is not treated as an anchor.
"""
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "sample.md"
            path.write_text(doc, encoding="utf-8")
            items = rules_anchors.read_items(path)

        self.assertEqual(len(items), 2)
        self.assertEqual(
            items[0][1],
            [
                ("FightingState", "Update"),
                ("FightCoreSystem", "TeamUpdate"),
                ("FightMech.GameRiver.Fight.IAttacker", "IsAttackingEnergyShield"),
            ],
        )
        self.assertEqual(items[1][1], [("Outer.Inner", "Run")])

    def test_ignores_non_anchor_sections(self) -> None:
        doc = """\
# Non-anchor Sections Only

## Notes

- `Ignored.InBody`

## Unresolved

- `Ignored.InUnresolved`
"""
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "other.md"
            path.write_text(doc, encoding="utf-8")
            items = rules_anchors.read_items(path)

        self.assertEqual(items, [])


if __name__ == "__main__":
    unittest.main()
