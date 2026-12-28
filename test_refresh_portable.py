import unittest

from scripts import refresh_portable as refresh


class PortableSkillsTest(unittest.TestCase):
    def test_self_contained_skills(self):
        for folder in (refresh.ROOT / "skills").glob("founder-*"):
            with self.subTest(skill=folder.name):
                skill = (folder / "SKILL.md").read_text(encoding="utf-8")
                rules = (folder / "references/conventions.md").read_text(encoding="utf-8")
                self.assertIn("(references/conventions.md)", skill)
                self.assertNotIn("${CLAUDE_", skill + rules)
                if "evidence-ledger.md" in rules:
                    self.assertIn("(evidence-ledger.md)", rules)
                    self.assertTrue((folder / refresh.LEDGER).is_file())
                    self.assertIn("append-only", rules)
                if folder.name == "founder-status":
                    self.assertIn('Skip the "When you finish" steps', skill)
                    self.assertIn("- Saves to: nothing", skill)

    def test_evidence_writers(self):
        skills = refresh.ROOT / "skills"
        if not (skills / "founder-evidence").exists():
            self.skipTest("Upstream predates the evidence ledger")
        for name in ("evidence", "validate-idea", "user-interviews"):
            folder = skills / ("founder-" + name)
            skill = (folder / "SKILL.md").read_text(encoding="utf-8")
            self.assertIn("(references/evidence-ledger.md)", skill)
            self.assertIn("Add, never erase.", (folder / refresh.LEDGER).read_text(encoding="utf-8"))

    def test_missing_ledger_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "Missing upstream evidence ledger"):
            refresh.portable_rules("Read `shared/evidence-ledger.md` in this plugin", False)
