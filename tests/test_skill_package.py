"""Agent Skill 包的契约：frontmatter 合法、能力表与注册表一致。"""
import pathlib
import re
import unittest

from adapters.bilibili.capabilities import CAPABILITIES


ROOT = pathlib.Path(__file__).resolve().parent.parent / "skills" / "cn-reach"


class SkillPackageTest(unittest.TestCase):
    def setUp(self):
        self.skill = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        self.ref = (ROOT / "references" / "capabilities.md").read_text(encoding="utf-8")

    def test_frontmatter(self):
        m = re.match(r"^---\n(.*?)\n---\n", self.skill, re.S)
        self.assertIsNotNone(m)
        self.assertIn("name: cn-reach", m.group(1))
        self.assertIn("description:", m.group(1))

    def test_skill_lists_all_capabilities(self):
        self.assertEqual(len(CAPABILITIES), 29)
        for name in CAPABILITIES:
            self.assertIn(name, self.skill)
        self.assertIn("29 项", self.skill)

    def test_reference_covers_all_capabilities(self):
        for name in CAPABILITIES:
            self.assertIn(f"| `{name}` |", self.ref)

    def test_reference_counts_29(self):
        rows = [ln for ln in self.ref.splitlines() if ln.startswith("| `")]
        self.assertEqual(len(rows), 29)

    def test_skill_zip_layout_is_flat(self):
        wf = (ROOT.parent.parent / ".github" / "workflows" / "build-skill.yml").read_text(encoding="utf-8")
        self.assertIn('z.write(p, p.relative_to(root).as_posix())', wf)
        self.assertNotIn('pathlib.Path("cn-reach") / p.relative_to(root)', wf)


if __name__ == "__main__":
    unittest.main()
