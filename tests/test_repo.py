"""檢查 repo 本身的結構：skill、agent、playbook、README 互相對得上，而且沒有不該出現的詞。"""
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILLS = sorted(p.parent for p in (ROOT / "skills").glob("*/SKILL.md"))
AGENTS = sorted((ROOT / "agents").glob("*.md"))
PLAYBOOKS = sorted((ROOT / "playbooks").glob("*.md"))
PLAYBOOK_SECTIONS = ["## 什麼時候掛", "## 先問的事", "## 通常要做的選擇", "## 常見的坑", "## 文件上要多注意"]


def front_matter(path):
    lines = path.read_text(encoding="utf-8").split("\n")
    if lines[0] != "---":
        return {}
    meta = {}
    for line in lines[1:]:
        if line == "---":
            break
        key, _, value = line.partition(":")
        meta[key.strip()] = value.strip()
    return meta


def tracked_text_files():
    skip = {".git", "__pycache__", "private"}
    for p in ROOT.rglob("*"):
        if p.is_file() and not skip & set(p.relative_to(ROOT).parts) and p.name != ".DS_Store":
            yield p


class StructureTest(unittest.TestCase):
    def test_skills_have_matching_name_and_description(self):
        self.assertTrue(SKILLS)
        for d in SKILLS:
            meta = front_matter(d / "SKILL.md")
            self.assertEqual(meta.get("name"), d.name, d.name)
            self.assertGreater(len(meta.get("description", "")), 20, d.name)

    def test_agents_have_name_and_description(self):
        for p in AGENTS:
            meta = front_matter(p)
            self.assertEqual(meta.get("name"), p.stem)
            self.assertTrue(meta.get("description"), p.stem)

    def test_relative_links_resolve(self):
        link = re.compile(r"\]\((?!https?://|#)([^)]+)\)")
        for p in tracked_text_files():
            if p.suffix != ".md":
                continue
            for target in link.findall(p.read_text(encoding="utf-8")):
                self.assertTrue((p.parent / target.split("#")[0]).exists(), f"{p.relative_to(ROOT)} → {target}")

    def test_skills_name_only_existing_skills_and_agents(self):
        names = {d.name for d in SKILLS}
        agents = {p.stem for p in AGENTS}
        for d in SKILLS:
            text = (d / "SKILL.md").read_text(encoding="utf-8")
            for name in re.findall(r"用 ([a-z-]+) skill", text):
                self.assertIn(name, names, f"{d.name} 提到不存在的 skill {name}")
            for name in re.findall(r"`([a-z-]+)` agent", text):
                self.assertIn(name, agents, f"{d.name} 提到不存在的 agent {name}")

    def test_playbooks_follow_the_format(self):
        self.assertTrue(PLAYBOOKS)
        for p in PLAYBOOKS:
            meta = front_matter(p)
            text = p.read_text(encoding="utf-8")
            self.assertEqual(meta.get("name"), p.stem)
            self.assertTrue(meta.get("description"), p.stem)
            for section in PLAYBOOK_SECTIONS:
                self.assertIn(section, text, f"{p.stem} 少了 {section}")
            self.assertNotRegex(text, r"https?://", f"{p.stem}：playbook 不放網址與產品事實")

    def test_readme_lists_every_skill_and_playbook(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        for d in SKILLS:
            self.assertIn(f"`/archkit:{d.name}`", readme)
        for p in PLAYBOOKS:
            self.assertIn(f"`{p.stem}`", readme)
        for p in AGENTS:
            self.assertIn(f"`{p.stem}`", readme)

    def test_json_files_parse_and_versions_agree(self):
        for p in tracked_text_files():
            if p.suffix == ".json":
                json.loads(p.read_text(encoding="utf-8"))
        version = json.loads((ROOT / ".claude-plugin/plugin.json").read_text(encoding="utf-8"))["version"]
        self.assertIn(f"## {version}", (ROOT / "CHANGELOG.md").read_text(encoding="utf-8"))
        self.assertIn(f"目前是 {version}", (ROOT / "README.md").read_text(encoding="utf-8"))

    def test_example_config_uses_only_known_keys(self):
        import importlib.util

        spec = importlib.util.spec_from_file_location("archkit", ROOT / "scripts/archkit.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        example = json.loads((ROOT / "examples/archkit.example.json").read_text(encoding="utf-8"))
        self.assertLessEqual(set(example), set(mod.DEFAULT_CONFIG))
        self.assertLessEqual(set(mod.STARTER_CONFIG), set(mod.DEFAULT_CONFIG))
        config_doc = (ROOT / "docs/config.md").read_text(encoding="utf-8")
        for key in mod.DEFAULT_CONFIG:
            self.assertIn(f"`{key}", config_doc, f"docs/config.md 沒有說明 {key}")
        self.assertEqual(set(mod.SCHEMA), set(mod.DEFAULT_CONFIG), "SCHEMA 與 DEFAULT_CONFIG 的欄位要一致")
        for name, cfg in (("範例設定", example), ("STARTER_CONFIG", mod.STARTER_CONFIG), ("DEFAULT_CONFIG", mod.DEFAULT_CONFIG)):
            errs, warns = [], []
            mod.check_shape(cfg, mod.SCHEMA, name, errs, warns)
            self.assertEqual(errs + warns, [], f"{name} 不符合 SCHEMA")
        for key in mod.MERGE_KEYS:
            self.assertIsInstance(mod.DEFAULT_CONFIG[key], dict)
        for key in mod.SCHEMA:
            self.assertTrue(mod.EFFECTS.get(key), f"EFFECTS 沒有寫 {key} 改了會怎樣")
        for key in mod.EFFECTS:
            self.assertIsNone(mod.spec_at(key.replace("*", "x").split("."))[2], f"EFFECTS 的 {key} 不是設定欄位")


class DenylistTest(unittest.TestCase):
    def test_no_denied_terms(self):
        deny = ROOT / "private" / "denylist.txt"
        if not deny.is_file():
            self.skipTest("沒有 private/denylist.txt")
        terms = [t.strip().lower() for t in deny.read_text(encoding="utf-8").split("\n") if t.strip() and not t.startswith("#")]
        for p in tracked_text_files():
            try:
                text = p.read_text(encoding="utf-8").lower()
            except UnicodeDecodeError:
                continue
            for term in terms:
                self.assertNotIn(term, text, f"{p.relative_to(ROOT)} 出現不該出現的詞")


if __name__ == "__main__":
    unittest.main()
