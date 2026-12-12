"""status、open、next-id、init、add、set，以及備忘。"""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from support import NOTE_ROWS, NOTES, QUESTIONS, SCRIPT, Project


class CommandTest(unittest.TestCase):
    def test_status_counts(self):
        out = Project().run("--today", "2030-01-03", "status").stdout
        self.assertIn("還沒問出去：1", out)
        self.assertIn("KD-01 區域：1 題（Q001）", out)

    def test_open_filters_by_audience(self):
        p = Project()
        self.assertIn("Q001", p.run("open", "Q").stdout)
        self.assertNotIn("Q002", p.run("open", "Q").stdout)
        self.assertEqual(p.run("open", "Q", "--to", "原廠").stdout.strip(), "")

    def test_next_id(self):
        p = Project()
        self.assertEqual(
            p.run("next-id", "Q", "--count", "2").stdout.split(), ["Q003", "Q004"]
        )
        self.assertEqual(p.run("next-id", "KD").stdout.strip(), "KD-02")

    def test_init_does_not_overwrite(self):
        with tempfile.TemporaryDirectory() as d:

            def run():
                return subprocess.run(
                    [sys.executable, "-B", str(SCRIPT), "init"],
                    cwd=d,
                    capture_output=True,
                    text=True,
                )

            self.assertIn("archkit.json", run().stdout)
            self.assertIn("沒有動任何檔案", run().stdout)
            lint = subprocess.run(
                [sys.executable, "-B", str(SCRIPT), "lint"],
                cwd=d,
                capture_output=True,
                text=True,
            )
            self.assertEqual(lint.returncode, 0, lint.stdout)

    def test_init_writes_only_project_keys(self):
        with tempfile.TemporaryDirectory() as d:
            subprocess.run(
                [sys.executable, "-B", str(SCRIPT), "init", "--layout"],
                cwd=d,
                capture_output=True,
                text=True,
            )
            cfg = json.loads((Path(d) / "archkit.json").read_text(encoding="utf-8"))
            self.assertNotIn("registers", cfg)
            self.assertNotIn("external_tools", cfg)
            self.assertIn("templates/*", cfg["readonly"])
            for name in ("inbound", "templates", "deliverables", "internal"):
                self.assertTrue((Path(d) / name).is_dir(), name)
            self.assertIn(
                "目前狀態", (Path(d) / "README.md").read_text(encoding="utf-8")
            )
            lint = subprocess.run(
                [sys.executable, "-B", str(SCRIPT), "lint"],
                cwd=d,
                capture_output=True,
                text=True,
            )
            self.assertEqual(lint.returncode, 0, lint.stdout)
            self.assertIn("0 個提醒", lint.stdout)

    def test_init_follows_an_existing_config(self):
        with tempfile.TemporaryDirectory() as d:
            regs = {
                "D": {
                    "path": "log/decisions.tsv",
                    "id": "D\\d{3}",
                    "title": "decision",
                    "date": "date",
                },
                "Q": {
                    "path": "log/open.tsv",
                    "id": "Q\\d{3}",
                    "title": "問題",
                    "status": "狀態",
                    "closed": ["已回覆"],
                },
            }
            (Path(d) / "archkit.json").write_text(
                json.dumps({"registers": regs, "links": []}), encoding="utf-8"
            )
            r = subprocess.run(
                [sys.executable, "-B", str(SCRIPT), "init"],
                cwd=d,
                capture_output=True,
                text=True,
            )
            self.assertFalse((Path(d) / "tracking").exists())
            self.assertFalse((Path(d) / "log/decisions.tsv").exists())
            self.assertIn("要自己建：log/decisions.tsv、log/open.tsv", r.stdout)

    def test_layout_keeps_existing_state_file(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "README.md").write_text("我的現況\n", encoding="utf-8")
            subprocess.run(
                [sys.executable, "-B", str(SCRIPT), "init", "--layout"],
                cwd=d,
                capture_output=True,
                text=True,
            )
            self.assertEqual(
                (Path(d) / "README.md").read_text(encoding="utf-8"), "我的現況\n"
            )


class WriteTest(unittest.TestCase):
    def test_add_fills_id_status_and_keeps_column_count(self):
        p = Project()
        r = p.run("add", "Q", "to=客戶", "question=備援要不要跨區\t含 tab\n和換行")
        self.assertEqual(r.stdout.strip(), "Q003", r.stderr)
        last = p.read("tracking/questions.tsv").rstrip("\n").split("\n")[-1].split("\t")
        self.assertEqual(len(last), 7)
        self.assertEqual(last[0], "Q003")
        self.assertEqual(last[2], "備援要不要跨區 含 tab / 和換行")
        self.assertEqual(last[6], "new")

    def test_add_fills_date_and_lint_stays_clean(self):
        p = Project()
        r = p.run("--today", "2030-01-03", "add", "D", "decision=線路先用單一條")
        self.assertEqual(r.stdout.strip(), "D002")
        self.assertIn(
            "D002\t2030-01-03\t線路先用單一條", p.read("tracking/decisions.tsv")
        )
        self.assertEqual(p.run("--today", "2030-01-03", "lint").returncode, 0)

    def test_add_rejects_unknown_column_and_markdown_register(self):
        p = Project()
        before = p.read("tracking/questions.tsv")
        r = p.run("add", "Q", "問題=打錯欄名")
        self.assertEqual(r.returncode, 2)
        self.assertIn("沒有「問題」這一欄", r.stderr)
        self.assertEqual(p.read("tracking/questions.tsv"), before)
        self.assertEqual(p.run("add", "KD", "狀態=提案").returncode, 2)

    def test_set_changes_one_cell_and_reports_it(self):
        p = Project()
        r = p.run("set", "Q001", "status=answered")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("Q001 status：new → answered", r.stdout)
        self.assertIn(
            "Q001\t客戶\t有沒有既有的網路\tKD-01\t架構師\t2030-01-05\tanswered\n",
            p.read("tracking/questions.tsv"),
        )
        self.assertEqual(p.run("set", "Q009", "status=answered").returncode, 2)
        self.assertEqual(p.run("set", "Q001", "id=Q777").returncode, 2)

    def test_write_keeps_bom_and_crlf(self):
        p = Project()
        f = p.root / "tracking/questions.tsv"
        f.write_bytes(b"\xef\xbb\xbf" + QUESTIONS.replace("\n", "\r\n").encode("utf-8"))
        p.run("add", "Q", "question=新的一題")
        raw = f.read_bytes()
        self.assertTrue(raw.startswith(b"\xef\xbb\xbf"))
        self.assertEqual(raw.count(b"\r\n"), 4)
        self.assertEqual(raw.count(b"\n"), 4)


class NotesTest(unittest.TestCase):
    def project(self):
        return Project(config=NOTES, extra={"tracking/notes.tsv": NOTE_ROWS})

    def test_add_fills_status_and_start_date(self):
        p = self.project()
        r = p.run(
            "--today",
            "2030-03-10",
            "add",
            "N",
            "note=這週先不要寄東西給客戶",
            "until=2030-03-14",
        )
        self.assertEqual(r.stdout.strip(), "N001")
        self.assertIn(
            "N001\t這週先不要寄東西給客戶\t\t2030-03-10\t2030-03-14\t有效",
            p.read("tracking/notes.tsv"),
        )

    def test_expired_note_is_flagged_and_open_ended_note_is_not(self):
        p = self.project()
        p.run(
            "--today",
            "2030-03-01",
            "add",
            "N",
            "note=窗口休假先找代理商",
            "until=2030-03-05",
        )
        p.run("--today", "2030-03-01", "add", "N", "note=客戶主管只看一頁摘要")
        out = p.run("--today", "2030-03-10", "lint").stdout
        self.assertIn("N：1 則過了到期日還標成有效（N001）", out)
        self.assertNotIn("沒填期限", out.split("N：")[1])
        p.run("set", "N001", "status=失效")
        self.assertNotIn("過了到期日", p.run("--today", "2030-03-10", "lint").stdout)

    def test_session_start_lists_active_notes(self):
        p = self.project()
        p.run("add", "N", "note=這週先不要寄東西給客戶", "until=2999-01-01")
        p.run("add", "N", "note=已經過期的事", "until=2000-01-01")
        p.run("add", "N", "note=不再算數的事", "status=失效")
        out = p.run("brief", env={"CLAUDE_PROJECT_DIR": str(p.root)}).stdout
        self.assertIn("目前有效的備忘（2 則）", out)
        self.assertIn("- N001 這週先不要寄東西給客戶（到 2999-01-01）", out)
        self.assertIn("- N002 已經過期的事（已過到期日，先確認還算不算數）", out)
        self.assertNotIn("不再算數的事", out)
        self.assertNotIn("N 還沒結", out)

    def test_init_creates_the_notes_register(self):
        with tempfile.TemporaryDirectory() as d:
            subprocess.run(
                [sys.executable, "-B", str(SCRIPT), "init"],
                cwd=d,
                capture_output=True,
                text=True,
            )
            self.assertEqual(
                (Path(d) / "tracking/notes.tsv").read_text(encoding="utf-8"), NOTE_ROWS
            )
            r = subprocess.run(
                [sys.executable, "-B", str(SCRIPT), "add", "AI", "action=確認規格"],
                cwd=d,
                capture_output=True,
                text=True,
            )
            self.assertEqual(r.stdout.strip(), "AI-001")
            self.assertIn(
                "AI-001\t確認規格\t\t\t\topen\t",
                (Path(d) / "tracking/actions.tsv").read_text(encoding="utf-8"),
            )

    def test_layout_uses_custom_state_file_and_brief_reads_stdin_cwd(self):
        p = Project(config={"state_file": "docs/STATE.md"})
        r = p.run("init", "--layout")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue((p.root / "docs/STATE.md").is_file())
        brief = subprocess.run(
            [sys.executable, "-B", str(SCRIPT), "brief"],
            input=json.dumps({"cwd": str(p.root)}),
            cwd=tempfile.gettempdir(),
            capture_output=True,
            text=True,
            env={"PATH": "/usr/bin:/bin"},
        )
        self.assertEqual(brief.returncode, 0)
        self.assertIn("archkit｜", brief.stdout)
