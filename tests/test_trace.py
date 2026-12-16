"""回頭路：照假設先走的問題、被取代的決策，以及它們的下游（docs <id>、refs、lint、寫完之後的提示）。"""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from support import CONFIG, SCRIPT, Project, make_docx

REGS = {
    "D": {**CONFIG["registers"]["D"], "replaces": "replaces"},
    "Q": {
        **CONFIG["registers"]["Q"],
        "answer": "answer",
        "assumed": ["assumed"],
        "closed": ["answered", "dropped"],
        "void": ["dropped"],
    },
    "KD": {**CONFIG["registers"]["KD"], "void": ["取消"], "replaces": "取代"},
}
QUESTIONS = (
    "id\tto\tquestion\tblocks\towner\tneed_by\tanswer\tstatus\n"
    "Q001\t客戶\t有沒有既有的專線\tKD-01\t架構師\t2030-01-05\t沒有，要新申請\tassumed\n"
    "Q002\t原廠\t功能在這個區域有沒有\tKD-01\t架構師\t2030-01-09\t\tnew\n"
)
SOW = "我方建置一條專線（D001）。<!-- KD-01 -->\n\n前提：沒有既有專線（Q001）。\n待定：Q002。\n"
DOCS = [
    {
        "id": "sow",
        "name": "工作說明書",
        "sharing": "internal",
        "source": "src/sow",
        "output": "out/sow",
    }
]


def project(**extra):
    files = {"src/sow/scope.md": SOW, **extra.pop("files", {})}
    cfg = {"registers": REGS, "documents": DOCS, **extra}
    return Project(questions=QUESTIONS, config=cfg, extra=files)


class AssumedTest(unittest.TestCase):
    def test_assumed_is_open_and_counted(self):
        p = project()
        out = p.run("--today", "2030-01-03", "status").stdout
        self.assertIn("還沒結：2", out)
        self.assertIn("照假設先走、還沒人確認：1（Q001）", out)
        self.assertIn("Q001", p.run("open", "Q").stdout)
        brief = p.run("brief", stdin='{"cwd": "%s"}' % p.root.as_posix()).stdout
        self.assertIn("1 照假設先走", brief)

    def test_lint_wants_the_assumption_written_down(self):
        p = project()
        self.assertNotIn("沒寫假設的內容", p.run("lint").stdout)
        r = p.run("set", "Q002", "status=assumed")
        self.assertNotIn("不在已知狀態", r.stderr)
        self.assertIn("沒寫假設的內容（Q002）", p.run("lint").stdout)

    def test_answer_to_an_assumed_question_names_the_downstream(self):
        p = project()
        r = p.run("set", "Q001", "status=answered", "answer=已經有一條")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("Q001 answer：沒有，要新申請 → 已經有一條", r.stdout)
        self.assertIn("下游  Q001 原本照假設走，現在不是假設了", r.stdout)
        self.assertIn("sow｜src/sow/scope.md:3", r.stdout)
        quiet = p.run("set", "Q002", "status=answered", "answer=有")
        self.assertNotIn("下游", quiet.stdout)


class ReplacedTest(unittest.TestCase):
    def test_replacing_a_decision_never_edits_the_old_row(self):
        p = project()
        r = p.run("add", "D", "decision=改走雙專線", "replaces=D001")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("多了一欄「replaces」", r.stderr)  # 既有專案的表頭沒有這一欄
        self.assertIn("下游  D001 不算數了（被 D002 取代）", r.stdout)
        self.assertIn("sow｜src/sow/scope.md:1", r.stdout)
        rows = p.read("tracking/decisions.tsv").split("\n")
        self.assertEqual(rows[0], "id\tdate\tdecision\treplaces")
        self.assertEqual(rows[1], "D001\t2030-01-02\t區域選 A\t")
        self.assertTrue(rows[2].endswith("改走雙專線\tD001"))
        self.assertIn("區域選 A｜被 D002 取代", p.run("status").stdout)
        lint = p.run("--today", "2030-01-03", "lint")
        self.assertEqual(lint.returncode, 0, lint.stdout)
        self.assertIn("D001 已經不算數（被 D002 取代），還被引用：sow｜", lint.stdout)

    def test_replaces_must_name_a_real_other_item(self):
        p = project()
        for value, text in (
            ("D099", "D099 不在登記表裡"),
            ("沒有編號", "沒有編號"),
        ):
            r = p.run("add", "D", "decision=x", f"replaces={value}")
            self.assertEqual(r.returncode, 2, value)
            self.assertIn(text, r.stderr)
        self.assertEqual(len(p.read("tracking/decisions.tsv").strip().split("\n")), 2)
        p.run("add", "D", "decision=y", "replaces=D001")
        r = p.run("set", "D002", "replaces=D002")
        self.assertIn("不能取代自己", r.stderr)

    def test_a_replaced_item_is_not_edited_again(self):
        p = project()
        p.run("add", "D", "decision=改走雙專線", "replaces=D001")
        before = p.read("tracking/decisions.tsv")
        r = p.run("set", "D001", "decision=偷改舊的")
        self.assertEqual(r.returncode, 2)
        self.assertIn("D001 已經被 D002 取代，舊的那一筆不回頭改", r.stderr)
        self.assertEqual(p.read("tracking/decisions.tsv"), before)

    def test_replacing_a_markdown_item(self):
        kd = (
            "# 關鍵決策\n\n### KD-01 區域\n\n- **狀態**：提案\n- **關聯**：Q001、Q002\n"
            "\n### KD-02 區域改選 B\n\n- **狀態**：提案\n"
        )
        p = Project(
            questions=QUESTIONS,
            key_decisions=kd,
            config={"registers": REGS, "documents": DOCS},
            extra={"src/sow/scope.md": SOW},
        )
        r = p.run("set", "KD-02", "取代=KD-01")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("- **取代**：KD-01", p.read("tracking/key-decisions.md"))
        self.assertIn("下游  KD-01 不算數了（被 KD-02 取代）", r.stdout)
        self.assertIn("登記表｜Q001", r.stdout)
        status = p.run("status").stdout
        self.assertIn("[✗] KD-01 區域｜被 KD-02 取代", status)
        self.assertIn("已經不算數（被 KD-02 取代），這幾題改掛或結掉", status)
        lint = p.run("lint").stdout
        self.assertIn("Q001、Q002 的「blocks」還掛著已經不算數的 KD-01", lint)

    def test_void_status_counts_as_not_holding(self):
        p = project()
        r = p.run("set", "Q002", "status=dropped")
        self.assertIn("下游  Q002 不算數了（狀態是「dropped」）", r.stdout)
        self.assertIn("要改：引用的項目已經不算數", p.run("docs", "sow").stdout)

    def test_new_projects_get_the_column(self):
        with tempfile.TemporaryDirectory() as d:

            def run(*args):
                return subprocess.run(
                    [sys.executable, "-B", str(SCRIPT), *args],
                    cwd=d,
                    capture_output=True,
                    text=True,
                )

            run("init")
            run("add", "D", "decision=走單一專線")
            r = run("add", "D", "decision=改走雙專線", "replaces=D001")
            self.assertEqual((r.returncode, r.stderr), (0, ""))
            run("add", "Q", "question=有沒有專線")
            r = run("set", "Q001", "status=assumed", "answer=沒有")
            self.assertEqual((r.returncode, r.stderr), (0, ""))
            self.assertIn(
                "取代", Path(d, "tracking/key-decisions.md").read_text("utf-8")
            )
            self.assertEqual(run("lint").returncode, 0)


class WorklistTest(unittest.TestCase):
    def test_docs_id_sorts_what_the_document_cites(self):
        p = project()
        out = p.run("--today", "2030-01-03", "docs", "sow").stdout
        self.assertIn("看了 src/sow（1 個檔），引用了 4 個編號", out)
        self.assertIn(
            "照假設寫的：對方還沒確認\n  - Q001 有沒有既有的專線｜假設：沒有", out
        )
        # 還在提案的決策被文件引用了，跟還沒回的問題一樣算還在等
        self.assertIn("還在等\n  - KD-01 區域｜提案", out)
        self.assertIn("  - Q002 功能在這個區域有沒有｜new｜問 原廠", out)
        self.assertNotIn("要改", out)
        self.assertIn("要跟的：照假設寫的 1、還在等 2", p.run("docs").stdout)
        p.run("add", "D", "decision=改走雙專線", "replaces=D001")
        p.run("add", "D", "decision=區域選 B")
        p.run("set", "Q001", "status=answered", "answer=已經有一條")
        out = p.run("--today", "2030-01-03", "docs", "sow").stdout
        self.assertIn(
            "要改：引用的項目已經不算數\n  - D001 區域選 A｜被 D002 取代", out
        )
        self.assertIn("可以補了：引用的問題已經有答案\n  - Q001", out)
        self.assertIn("沒有引用任何一筆還算數的 D。之後還有 2 筆沒被引用", out)

    def test_docs_id_edge_cases(self):
        p = project(files={"src/sow/scope.md": "還沒寫依據。\n"})
        self.assertIn("沒有引用任何編號", p.run("docs", "sow").stdout)
        r = p.run("docs", "wbs")
        self.assertEqual(r.returncode, 2)
        self.assertIn("沒有「wbs」，有的是：sow", r.stderr)
        (p.root / "src/sow/scope.md").unlink()
        (p.root / "src/sow").rmdir()
        self.assertIn("還沒有可以看的檔案", p.run("docs", "sow").stdout)

    def test_stale_facts_and_office_sources(self):
        regs = {
            **REGS,
            "F": {
                "path": "tracking/facts.tsv",
                "id": "F\\d{3}",
                "title": "claim",
                "date": "checked",
                "recheck": "checked",
            },
        }
        p = project(registers=regs)
        p.write(
            "tracking/facts.tsv", "id\tclaim\tchecked\nF001\t支援私有端點\t2029-11-01\n"
        )
        (p.root / "src/sow/scope.md").unlink()
        make_docx(
            p.root / "src/sow/sow.docx",
            '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            "<w:body><w:p><w:r><w:t>依 F001 與 Q002</w:t></w:r></w:p></w:body></w:document>",
        )
        out = p.run("--today", "2030-01-03", "docs", "sow").stdout
        self.assertIn(
            "要重查：引用的事實過了效期\n  - F001 支援私有端點｜2029-11-01 查的", out
        )
        self.assertIn("Q002", out)
        self.assertIn("：src/sow/sow.docx", out)

    def test_only_live_files_are_downstream(self):
        p = project(
            readonly=["src/sow/v1/*"],
            files={
                "src/sow/v1/sent.md": "已寄出的版本：D001\n",
                "meetings/2030-01-02_kickoff/README.md": "會上定了 D001\n",
                "diagrams/net.md": "圖上標了 D001\n",
                "diagrams/baselines/net-v1.md": "留底 D001\n",
                "README.md": "## 目前狀態\n\n依 D001\n",
            },
        )
        r = p.run("refs", "D001", "Q009")
        self.assertEqual(r.returncode, 2)
        self.assertIn("Q009 不在任何一份登記表裡", r.stderr)
        self.assertIn("sow｜src/sow/scope.md:1", r.stdout)
        self.assertIn("圖｜diagrams/net.md:1", r.stdout)
        self.assertIn("現況檔｜README.md:3", r.stdout)
        for kept in ("v1/sent.md", "meetings/", "baselines/"):
            self.assertNotIn(kept, r.stdout)
        self.assertIn("登記表｜KD-01", r.stdout)
        own = dict(DOCS[0], id="kd", source="tracking/key-decisions.md")
        p = project(documents=[own])
        self.assertIn("引用了 0 個編號", p.run("docs", "kd").stdout)


if __name__ == "__main__":
    unittest.main()
