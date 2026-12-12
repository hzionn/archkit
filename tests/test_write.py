"""寫登記表防呆：日期驗證、狀態提醒、Markdown 登記表 set 與雙向關聯同步。"""

import unittest

from support import Project


class WriteValidationAndSyncTest(unittest.TestCase):
    def test_rejects_mistyped_date_and_warns_unknown_status(self):
        p = Project()
        for bad_date in ("2030-02-30", "2030/3/5", "2030-3-5"):
            bad = p.run("set", "Q001", f"need_by={bad_date}")
            self.assertEqual(bad.returncode, 2, bad_date)
            self.assertIn("看起來是日期但不對", bad.stderr)
        self.assertIn("2030-01-05", p.read("tracking/questions.tsv"))
        typo = p.run("set", "Q001", "status=answred")
        self.assertEqual(typo.returncode, 0)
        self.assertIn("不在已知狀態", typo.stderr)

    def test_date_columns_accept_not_yet_decided(self):
        p = Project()
        for text in ("待定", "TBD", "下週五", "2030 Q1"):
            r = p.run("set", "Q001", f"need_by={text}")
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stderr, "")
        r = p.run("add", "Q", "question=測試", "need_by=待定")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("\t待定\t", p.read("tracking/questions.tsv"))

    def test_set_markdown_register_field(self):
        p = Project()
        r = p.run("set", "KD-01", "狀態=已定案（客戶書面同意）")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("KD-01 狀態：提案 → 已定案（客戶書面同意）", r.stdout)
        self.assertIn(
            "- **狀態**：已定案（客戶書面同意）", p.read("tracking/key-decisions.md")
        )
        self.assertEqual(p.run("--today", "2030-01-03", "lint").returncode, 0)
        bad_field = p.run("set", "KD-01", "不存在=值")
        self.assertEqual(bad_field.returncode, 2)
        self.assertIn("沒有「不存在」這一欄", bad_field.stderr)
        bad_id = p.run("set", "KD-99", "狀態=取消")
        self.assertEqual(bad_id.returncode, 2)

    def test_add_and_set_sync_bidirectional_links(self):
        p = Project()
        r = p.run("add", "Q", "to=客戶", "question=雙線備援", "blocks=KD-01")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("同步  KD-01 關聯：加上 Q003", r.stdout)
        self.assertIn("D001；Q001、Q002、Q003", p.read("tracking/key-decisions.md"))
        self.assertEqual(p.run("--today", "2030-01-03", "lint").returncode, 0)

        r2 = p.run("set", "Q003", "blocks=")
        self.assertEqual(r2.returncode, 0, r2.stderr)
        self.assertIn("同步  KD-01 關聯：移除 Q003", r2.stdout)
        kd = p.read("tracking/key-decisions.md")
        self.assertIn("D001；Q001、Q002", kd)
        self.assertNotIn("Q003", kd)
        self.assertEqual(p.run("--today", "2030-01-03", "lint").returncode, 0)

    def test_set_markdown_skips_code_blocks_and_comments(self):
        kd = (
            "# 關鍵決策\n\n### KD-01 區域\n\n"
            "<!-- - **狀態**：註解裡的範例 -->\n"
            "- **狀態**：提案 <!-- 等客戶回覆 -->\n"
            "- **關聯**：D001；Q001、Q002\n\n"
            "```\n- **狀態**：程式碼區塊裡的範例\n```\n"
        )
        p = Project(key_decisions=kd)
        r = p.run("set", "KD-01", "狀態=已定案")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("KD-01 狀態：提案 → 已定案", r.stdout)
        after = p.read("tracking/key-decisions.md")
        self.assertIn("- **狀態**：已定案 <!-- 等客戶回覆 -->", after)
        self.assertIn("註解裡的範例", after)
        self.assertIn("程式碼區塊裡的範例", after)
        self.assertIn("KD-01 區域｜已定案", p.run("status").stdout)

    def test_sync_adds_missing_link_field_to_markdown(self):
        p = Project(
            questions="id\tto\tquestion\tblocks\towner\tneed_by\tstatus\n",
            key_decisions="# 關鍵決策\n\n### KD-01 區域\n\n- **狀態**：提案\n\n說明文字。\n",
        )
        r = p.run("add", "Q", "to=客戶", "question=雙線備援", "blocks=KD-01")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("同步  KD-01 關聯：加上 Q001", r.stdout)
        self.assertIn(
            "- **狀態**：提案\n- **關聯**：Q001\n\n說明文字。",
            p.read("tracking/key-decisions.md"),
        )
        self.assertNotIn("對不上", p.run("--today", "2030-01-03", "lint").stdout)

    def test_set_markdown_link_field_syncs_back_to_tsv(self):
        p = Project()
        r = p.run("set", "KD-01", "關聯=D001；Q001")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("同步  Q002 blocks：移除 KD-01", r.stdout)
        self.assertIn(
            "Q002\t原廠\t功能在這個區域有沒有\t\t", p.read("tracking/questions.tsv")
        )
        self.assertEqual(p.run("--today", "2030-01-03", "lint").returncode, 0)

        r2 = p.run("set", "KD-01", "關聯=D001；Q001、Q002")
        self.assertEqual(r2.returncode, 0, r2.stderr)
        self.assertIn("同步  Q002 blocks：加上 KD-01", r2.stdout)
        self.assertIn("功能在這個區域有沒有\tKD-01\t", p.read("tracking/questions.tsv"))
        self.assertEqual(p.run("--today", "2030-01-03", "lint").returncode, 0)

    def test_sync_says_so_when_the_other_side_is_missing(self):
        p = Project()
        r = p.run("set", "Q001", "blocks=KD-09")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("KD-09 還不在", r.stderr)
        self.assertIn("同步  KD-01 關聯：移除 Q001", r.stdout)
