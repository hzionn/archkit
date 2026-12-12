"""文件清單、用語與 playbook。"""

import json
import subprocess
import sys
import tempfile
import unittest

from support import DOCS, SCRIPT, Project


class DocumentTest(unittest.TestCase):
    def test_docs_lists_templates_and_loose_files(self):
        p = Project(
            config=DOCS, extra={"templates/wbs.xlsx": "x", "src/sow/a.md": "內文\n"}
        )
        out = p.run("docs").stdout
        self.assertIn("→ sow｜工作說明書｜簽約｜對外", out)
        self.assertIn("給 it", out)
        self.assertIn("範本 templates/sow.docx（還沒放）", out)
        self.assertIn("原始檔 src/sow（有）", out)
        self.assertIn("templates/wbs.xlsx", out)

    def test_docs_says_plugin_ships_no_templates(self):
        out = Project(config=DOCS).run("docs").stdout
        self.assertIn("archkit 不附文件範本", out)

    def test_lint_checks_document_config(self):
        bad = json.loads(json.dumps(DOCS))
        bad["documents"][1]["output"] = "deliverables/estimate"
        bad["documents"][0]["sharing"] = "customer"
        bad["documents"][0]["readers"] = ["主管"]
        bad["stage"] = "規劃"
        bad["playbooks"] = ["沒有這一份"]
        bad["stagee"] = "打錯的 key"
        r = Project(config=bad).run("lint")
        self.assertEqual(r.returncode, 1)
        self.assertIn("範本 templates/sow.docx 還不存在", r.stdout)
        self.assertNotIn("原始檔", r.stdout)
        for text in (
            "內部文件，產出卻放在外寄範圍",
            "sharing 要寫 external 或 internal",
            "讀者「主管」沒有定義",
            "stage「規劃」",
            "找不到「沒有這一份」",
            "不認得的欄位「stagee」",
        ):
            self.assertIn(text, r.stdout)

    def test_terminology_is_a_warning_and_skips_readonly(self):
        cfg = {"terminology": {"甲方": "範例銀行"}}
        p = Project(
            config=cfg,
            extra={"src/a.md": "甲方應提供帳號\n", "inbound/x.md": "甲方原文\n"},
        )
        r = p.run("--today", "2030-01-03", "lint")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("「甲方」要寫成「範例銀行」：src/a.md:1", r.stdout)
        self.assertNotIn("inbound/x.md", r.stdout)

    def test_status_and_brief_show_stage(self):
        p = Project(config=DOCS)
        self.assertIn("階段：簽約", p.run("status").stdout)
        brief = p.run("brief", env={"CLAUDE_PROJECT_DIR": str(p.root)}).stdout
        self.assertIn("階段 簽約", brief)
        self.assertIn("Q 還沒結 1（1 沒問出去", brief)
        self.assertEqual(len(brief.strip().split("\n")), 1)

    def test_brief_is_silent_outside_project_and_on_broken_config(self):
        with tempfile.TemporaryDirectory() as d:
            r = subprocess.run(
                [sys.executable, "-B", str(SCRIPT), "brief"],
                cwd=d,
                stdin=subprocess.DEVNULL,  # 不繼承外面的 stdin，外面是開著的管線時會卡住
                capture_output=True,
                text=True,
                env={"PATH": "/usr/bin:/bin"},
            )
            self.assertEqual((r.returncode, r.stdout, r.stderr), (0, "", ""))
        p = Project()
        p.write("archkit.json", "{ 壞掉")
        r = p.run("brief")
        self.assertEqual((r.returncode, r.stdout), (0, ""))


class PlaybookTest(unittest.TestCase):
    def test_lists_bundled_and_project_playbooks(self):
        bundled = sorted(
            x.stem for x in (SCRIPT.parent.parent / "playbooks").glob("*.md")
        )
        self.assertTrue(bundled)
        local = "---\nname: ours\ndescription: 公司自己的做法\n---\n\n# 我們的\n"
        p = Project(
            config={"playbooks": [bundled[0], "playbooks/ours.md"]},
            extra={"playbooks/ours.md": local},
        )
        out = p.run("playbooks").stdout
        self.assertIn(f"* {bundled[0]}", out)
        self.assertIn("* playbooks/ours.md　公司自己的做法", out)
        self.assertIn("# 我們的", p.run("playbooks", "playbooks/ours.md").stdout)
        self.assertEqual(p.run("lint").returncode, 0)

    def test_works_outside_a_project(self):
        with tempfile.TemporaryDirectory() as d:
            r = subprocess.run(
                [sys.executable, "-B", str(SCRIPT), "playbooks"],
                cwd=d,
                capture_output=True,
                text=True,
            )
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("archkit 附的", r.stdout)
