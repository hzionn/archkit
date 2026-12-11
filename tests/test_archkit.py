"""用編出來的小專案測 archkit.py。跑法：python3 -m unittest discover -s tests -v"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "archkit.py"

CONFIG = {
    "registers": {
        "D": {"path": "tracking/decisions.tsv", "id": "D\\d{3}", "title": "decision", "date": "date"},
        "Q": {
            "path": "tracking/questions.tsv", "id": "Q\\d{3}", "title": "question", "to": "to",
            "owner": "owner", "due": "need_by", "status": "status",
            "unasked": ["new"], "closed": ["answered"],
        },
        "KD": {"path": "tracking/key-decisions.md", "id": "KD-\\d{2}", "status": "狀態", "closed": ["已定案"]},
    },
    "links": [{"from": "Q", "col": "blocks", "to": "KD", "field": "關聯"}],
    "confidential_terms": ["範例銀行", "Example Bank"],
    "readonly": ["inbound/*"],
}

DECISIONS = "id\tdate\tdecision\nD001\t2030-01-02\t區域選 A\n"
QUESTIONS = (
    "id\tto\tquestion\tblocks\towner\tneed_by\tstatus\n"
    "Q001\t客戶\t有沒有既有的網路\tKD-01\t架構師\t2030-01-05\tnew\n"
    "Q002\t原廠\t功能在這個區域有沒有\tKD-01\t\t\tanswered\n"
)
KEY_DECISIONS = "# 關鍵決策\n\n### KD-01 區域\n\n- **狀態**：提案\n- **關聯**：D001；Q001、Q002\n"


_PROJECTS = []


def tearDownModule():
    for p in _PROJECTS:
        p.tmp.cleanup()


class Project:
    def __init__(self, questions=QUESTIONS, key_decisions=KEY_DECISIONS, extra=None):
        self.tmp = tempfile.TemporaryDirectory()
        _PROJECTS.append(self)
        self.root = Path(self.tmp.name).resolve()
        self.write("archkit.json", json.dumps(CONFIG, ensure_ascii=False))
        self.write("tracking/decisions.tsv", DECISIONS)
        self.write("tracking/questions.tsv", questions)
        self.write("tracking/key-decisions.md", key_decisions)
        for rel, body in (extra or {}).items():
            self.write(rel, body)

    def write(self, rel, body):
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(body, encoding="utf-8")

    def run(self, *args, stdin=None):
        return subprocess.run(
            [sys.executable, "-B", str(SCRIPT), *args],
            cwd=self.root, input=stdin, capture_output=True, text=True,
            env={"PATH": "/usr/bin:/bin"},
        )

    def guard(self, tool, tool_input):
        payload = json.dumps({"tool_name": tool, "tool_input": tool_input, "cwd": str(self.root)})
        return self.run("guard", stdin=payload)


class LintTest(unittest.TestCase):
    def test_clean_project_passes(self):
        r = Project().run("--today", "2030-01-03", "lint")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("0 個錯誤", r.stdout)

    def test_dangling_reference(self):
        r = Project(extra={"notes.md": "這裡提到 Q009 和 KD-07。\n"}).run("lint")
        self.assertEqual(r.returncode, 1)
        self.assertIn("Q009 不存在", r.stdout)
        self.assertIn("KD-07 不存在", r.stdout)

    def test_link_mismatch(self):
        r = Project(key_decisions=KEY_DECISIONS.replace("、Q002", "")).run("lint")
        self.assertEqual(r.returncode, 1)
        self.assertIn("Q002 兩邊對不上", r.stdout)

    def test_duplicate_id_and_column_count(self):
        q = QUESTIONS + "Q002\t原廠\t重複的編號\n"
        r = Project(questions=q).run("lint")
        self.assertEqual(r.returncode, 1)
        self.assertIn("Q002 出現 2 次", r.stdout)
        self.assertIn("有 3 欄，表頭是 7 欄", r.stdout)

    def test_overdue_is_a_warning(self):
        r = Project().run("--today", "2030-02-01", "lint")
        self.assertEqual(r.returncode, 0)
        self.assertIn("逾期", r.stdout)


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
        self.assertEqual(p.run("next-id", "Q", "--count", "2").stdout.split(), ["Q003", "Q004"])
        self.assertEqual(p.run("next-id", "KD").stdout.strip(), "KD-02")

    def test_init_does_not_overwrite(self):
        with tempfile.TemporaryDirectory() as d:
            run = lambda: subprocess.run([sys.executable, "-B", str(SCRIPT), "init"], cwd=d, capture_output=True, text=True)
            self.assertIn("archkit.json", run().stdout)
            self.assertIn("沒有動任何檔案", run().stdout)
            lint = subprocess.run([sys.executable, "-B", str(SCRIPT), "lint"], cwd=d, capture_output=True, text=True)
            self.assertEqual(lint.returncode, 0, lint.stdout)


class GuardTest(unittest.TestCase):
    def test_blocks_confidential_term_in_external_query(self):
        r = Project().guard("WebSearch", {"query": "example bank private link 限制"})
        self.assertEqual(r.returncode, 2)
        self.assertIn("保密詞", r.stderr)

    def test_allows_generic_external_query(self):
        self.assertEqual(Project().guard("WebSearch", {"query": "private link limitations"}).returncode, 0)

    def test_external_mcp_tool_is_checked(self):
        r = Project().guard("mcp__abc__microsoft_docs_search", {"query": "範例銀行 landing zone"})
        self.assertEqual(r.returncode, 2)

    def test_internal_tool_may_mention_the_term(self):
        r = Project().guard("mcp__abc__search_files", {"query": "範例銀行 會議紀錄"})
        self.assertEqual(r.returncode, 0)

    def test_readonly_blocks_existing_file_only(self):
        p = Project(extra={"inbound/vendor/deck.md": "原件\n"})
        existing = p.guard("Edit", {"file_path": str(p.root / "inbound/vendor/deck.md")})
        self.assertEqual(existing.returncode, 2)
        self.assertIn("唯讀", existing.stderr)
        new = p.guard("Write", {"file_path": str(p.root / "inbound/vendor/new.md")})
        self.assertEqual(new.returncode, 0)
        elsewhere = p.guard("Edit", {"file_path": str(p.root / "tracking/decisions.tsv")})
        self.assertEqual(elsewhere.returncode, 0)

    def test_broken_config_blocks_external_but_not_writes(self):
        p = Project()
        p.write("archkit.json", "{ 壞掉的 json")
        self.assertEqual(p.guard("WebSearch", {"query": "anything"}).returncode, 2)
        self.assertEqual(p.guard("Edit", {"file_path": str(p.root / "tracking/decisions.tsv")}).returncode, 0)

    def test_noop_outside_archkit_project(self):
        with tempfile.TemporaryDirectory() as d:
            payload = json.dumps({"tool_name": "WebSearch", "tool_input": {"query": "範例銀行"}, "cwd": d})
            r = subprocess.run(
                [sys.executable, "-B", str(SCRIPT), "guard"], input=payload, capture_output=True, text=True,
                env={"PATH": "/usr/bin:/bin"},
            )
            self.assertEqual(r.returncode, 0)


if __name__ == "__main__":
    unittest.main()
