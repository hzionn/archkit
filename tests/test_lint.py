"""archkit lint 與查證過的事實。"""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from support import FACT_ROWS, FACTS, KEY_DECISIONS, QUESTIONS, SCRIPT, Project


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

    def test_alphanumeric_suffix_and_readonly_files_do_not_false_positive(self):
        p = Project(
            extra={
                "notes.md": "D365FO 與 Q200K 不算編號，但 Q001算。\n",
                "inbound/vendor.md": "客戶文件裡有 Q099 與 KD-88。\n",
            }
        )
        r = p.run("--today", "2030-01-03", "lint")
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_md_register_ignores_comments_and_code_fences(self):
        kd = (
            KEY_DECISIONS
            + "\n<!--\n### KD-99 註解範例\n- **狀態**：提案\n-->\n"
            + "```markdown\n### KD-98 程式碼範例\n- **狀態**：提案\n```\n"
        )
        p = Project(key_decisions=kd)
        self.assertEqual(p.run("--today", "2030-01-03", "lint").returncode, 0)
        self.assertNotIn("KD-99", p.run("status").stdout)
        self.assertNotIn("KD-98", p.run("status").stdout)

    def test_invalid_register_regex_is_rejected(self):
        p = Project()
        r = p.run("config", "--set", "registers.Q.id=[unclosed")
        self.assertEqual(r.returncode, 1)
        self.assertIn("正規表示式無效", r.stdout)


class FactsTest(unittest.TestCase):
    def test_optional_register_may_be_missing(self):
        p = Project(config=FACTS)
        self.assertEqual(p.run("--today", "2030-01-03", "lint").returncode, 0)
        r = p.run("add", "F", "claim=x")
        self.assertEqual(r.returncode, 2)
        self.assertIn("還沒建立", r.stderr)

    def test_stale_and_undated_facts_are_warnings(self):
        p = Project(
            config=FACTS,
            extra={"tracking/facts.tsv": FACT_ROWS, "src/sow.md": "依據 F001。\n"},
        )
        r = p.run("--today", "2030-01-03", "lint")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("F：1 列沒有查證日期（F002）", r.stdout)
        self.assertIn("F：1 列超過 30 天沒重查（最舊 F001，2029-11-01）", r.stdout)
        fresh = Project(
            config={**FACTS, "facts": {"max_age_days": 90}},
            extra={"tracking/facts.tsv": FACT_ROWS},
        )
        self.assertNotIn("沒重查", fresh.run("--today", "2030-01-03", "lint").stdout)

    def test_add_fact_fills_checked_date_and_dangling_fact_is_an_error(self):
        p = Project(
            config=FACTS,
            extra={"tracking/facts.tsv": FACT_ROWS, "src/sow.md": "依據 F009。\n"},
        )
        r = p.run(
            "--today",
            "2030-01-03",
            "add",
            "F",
            "claim=新的一句",
            "verdict=成立",
            "source=https://example.com/b",
        )
        self.assertEqual(r.stdout.strip(), "F003")
        self.assertIn(
            "F003\t新的一句\t成立\thttps://example.com/b\t\t2030-01-03",
            p.read("tracking/facts.tsv"),
        )
        self.assertIn("F009 不存在", p.run("lint").stdout)

    def test_init_creates_the_facts_register(self):
        with tempfile.TemporaryDirectory() as d:
            subprocess.run(
                [sys.executable, "-B", str(SCRIPT), "init"],
                cwd=d,
                capture_output=True,
                text=True,
            )
            self.assertTrue((Path(d) / "tracking/facts.tsv").is_file())
            r = subprocess.run(
                [sys.executable, "-B", str(SCRIPT), "add", "F", "claim=x"],
                cwd=d,
                capture_output=True,
                text=True,
            )
            self.assertEqual(r.stdout.strip(), "F001")
