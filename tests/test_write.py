"""寫登記表防呆：日期驗證、狀態提醒、Markdown 登記表 set 與雙向關聯同步。"""

import unittest

from support import Project


class WriteValidationAndSyncTest(unittest.TestCase):
    def test_rejects_invalid_date_and_warns_unknown_status(self):
        p = Project()
        bad = p.run("add", "Q", "question=測試", "need_by=下週五")
        self.assertEqual(bad.returncode, 2)
        self.assertIn("不是有效日期", bad.stderr)
        bad_set = p.run("set", "Q001", "need_by=2030-02-30")
        self.assertEqual(bad_set.returncode, 2)
        self.assertIn("不是有效日期", bad_set.stderr)
        typo = p.run("set", "Q001", "status=answred")
        self.assertEqual(typo.returncode, 0)
        self.assertIn("不在已知狀態", typo.stderr)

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
