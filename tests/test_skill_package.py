# -*- coding: utf-8 -*-
"""Agent Skill 包的契约：frontmatter 合法、能力表与注册表一致。"""
import pathlib
import re
import unittest

from adapters.bilibili.capabilities import CAPABILITIES as BILI_CAPS
from adapters.heybox.capabilities import CAPABILITIES as HEYBOX_CAPS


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
        self.assertIn("小黑盒", m.group(1))

    def test_skill_lists_all_capabilities(self):
        total = len(BILI_CAPS) + len(HEYBOX_CAPS)
        self.assertEqual(total, 49)
        for name in set(BILI_CAPS) | set(HEYBOX_CAPS):
            self.assertIn(name, self.skill)
        self.assertIn("49 项", self.skill)
        self.assertIn("小黑盒", self.skill)
        self.assertIn("bilibili_search", self.skill)
        self.assertIn("heybox_search", self.skill)

    def test_reference_covers_all_capabilities(self):
        for name in set(BILI_CAPS) | set(HEYBOX_CAPS):
            self.assertIn(f"| `{name}` |", self.ref)

    def test_reference_counts_49(self):
        rows = [ln for ln in self.ref.splitlines() if ln.startswith("| `")]
        self.assertEqual(len(rows), 49)

    def test_skill_zip_layout_is_flat(self):
        wf = (ROOT.parent.parent / ".github" / "workflows" / "build-skill.yml").read_text(encoding="utf-8")
        self.assertIn('z.write(p, p.relative_to(root).as_posix())', wf)
        self.assertNotIn('pathlib.Path("cn-reach") / p.relative_to(root)', wf)


if __name__ == "__main__":
    unittest.main()
