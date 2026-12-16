"""archkit docs <代號> 看得出引用落在哪一節：還沒定的不進正文、照假設寫的進前提假設；事實的判定。"""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from support import SCRIPT, Project
from test_trace import DOCS, QUESTIONS, REGS

SOW = """# 工作說明書

## 範圍

我方建置一條專線，頻寬依 Q002 的答覆。<!-- KD-01 -->

```
# 這一行在程式碼區塊裡，不是標題
```

## 前提假設

### 網路

- 客戶沒有既有專線（Q001）。

## 待定事項

- 區域的功能（Q002）。
"""


def project(sow, **config):
    cfg = {"registers": REGS, "documents": DOCS, **config}
    return Project(questions=QUESTIONS, config=cfg, extra={"src/sow/scope.md": sow})


class PlacementTest(unittest.TestCase):
    def test_undecided_items_in_the_body_are_flagged(self):
        out = project(SOW).run("--today", "2030-01-03", "docs", "sow").stdout
        self.assertIn("放錯地方：還沒定的寫在正文", out)
        self.assertIn(
            "Q002 功能在這個區域有沒有｜new｜問 原廠｜期限 2030-01-09｜還沒定，卻寫在正文："
            "src/sow/scope.md:5",
            out,
        )
        self.assertIn("KD-01 區域｜提案｜還沒定，卻寫在正文", out)
        # 子標題底下也算在前提假設那一節
        self.assertIn("照假設寫的：對方還沒確認\n  - Q001", out)
        self.assertIn(
            "要跟的：放錯地方 2、照假設寫的 1", project(SOW).run("docs").stdout
        )

    def test_assumption_outside_the_assumptions_section(self):
        moved = SOW.replace("## 前提假設", "## 背景")
        out = project(moved).run("docs", "sow").stdout
        self.assertIn(
            "Q001 有沒有既有的專線｜假設：沒有，要新申請｜照假設寫的，卻沒列在前提假設",
            out,
        )

    def test_heading_names_come_from_config(self):
        english = SOW.replace("## 前提假設", "## Assumptions").replace(
            "## 待定事項", "## Open items"
        )
        writing = {"assumption_headings": ["Assumptions"], "pending_headings": ["Open"]}
        out = project(english, writing=writing).run("docs", "sow").stdout
        self.assertIn("照假設寫的：對方還沒確認\n  - Q001", out)
        self.assertNotIn(
            "Q001 有沒有既有的專線｜假設：沒有，要新申請｜照假設寫的，卻", out
        )
        self.assertNotIn("scope.md:19", out)  # 待定那一節的 Q002 不算放錯

    def test_no_headings_means_no_judgement(self):
        out = project("依 Q002 與 Q001。\n").run("docs", "sow").stdout
        self.assertNotIn("放錯地方", out)
        self.assertIn("還在等\n  - Q002", out)
        self.assertIn("分不出寫在哪一節（檔案裡沒有標題）：src/sow/scope.md。", out)

    def test_files_with_headings_are_not_reported_as_unjudged(self):
        out = project("# 範圍\n\n依 Q002。\n").run("docs", "sow").stdout
        self.assertNotIn("分不出寫在哪一節", out)


class FactVerdictTest(unittest.TestCase):
    def run_in(self, d, *args):
        return subprocess.run(
            [sys.executable, "-B", str(SCRIPT), "--today", "2030-01-03", *args],
            cwd=d,
            capture_output=True,
            text=True,
        )

    def test_documents_citing_unsupported_facts_are_flagged(self):
        with tempfile.TemporaryDirectory() as d:
            self.run_in(d, "init")
            docs = '[{"id": "sow", "name": "SOW", "sharing": "internal", "source": "sow.md"}]'
            self.run_in(d, "config", "--set", f"documents={docs}")
            self.run_in(d, "add", "F", "claim=支援私有端點", "verdict=成立")
            self.run_in(d, "add", "F", "claim=跨區域備援", "verdict=不成立")
            self.run_in(d, "add", "F", "claim=配額夠用")
            Path(d, "sow.md").write_text("依 F001、F002、F003。\n", encoding="utf-8")
            out = self.run_in(d, "docs", "sow").stdout
            self.assertIn(
                "要改：引用的項目已經不算數\n  - F002 跨區域備援｜狀態是「不成立」", out
            )
            self.assertIn("還在等\n  - F003 配額夠用｜還沒有查證的判定", out)
            self.assertNotIn("F001", out)
            lint = self.run_in(d, "lint").stdout
            self.assertIn(
                "F002 已經不算數（狀態是「不成立」），還被引用：sow｜sow.md:1", lint
            )
            typo = self.run_in(d, "set", "F003", "verdict=成力")
            self.assertIn("不在已知狀態", typo.stderr)
            out = self.run_in(d, "docs", "sow").stdout
            self.assertIn("F003 配額夠用｜判定「成力」設定不認得", out)


if __name__ == "__main__":
    unittest.main()
