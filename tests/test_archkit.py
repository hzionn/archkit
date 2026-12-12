"""用編出來的小專案測 archkit.py。跑法：python3 -m unittest discover -s tests -v"""
import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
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
    def __init__(self, questions=QUESTIONS, key_decisions=KEY_DECISIONS, extra=None, config=None):
        self.tmp = tempfile.TemporaryDirectory()
        _PROJECTS.append(self)
        self.root = Path(self.tmp.name).resolve()
        self.write("archkit.json", json.dumps({**CONFIG, **(config or {})}, ensure_ascii=False))
        self.write("tracking/decisions.tsv", DECISIONS)
        self.write("tracking/questions.tsv", questions)
        self.write("tracking/key-decisions.md", key_decisions)
        for rel, body in (extra or {}).items():
            self.write(rel, body)

    def write(self, rel, body):
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(body, encoding="utf-8")

    def run(self, *args, stdin=None, env=None):
        return subprocess.run(
            [sys.executable, "-B", str(SCRIPT), *args],
            cwd=self.root, input=stdin, capture_output=True, text=True,
            env={"PATH": "/usr/bin:/bin", **(env or {})},
        )

    def read(self, rel):
        return (self.root / rel).read_bytes().decode("utf-8")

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

    def test_init_writes_only_project_keys(self):
        with tempfile.TemporaryDirectory() as d:
            subprocess.run([sys.executable, "-B", str(SCRIPT), "init", "--layout"], cwd=d, capture_output=True, text=True)
            cfg = json.loads((Path(d) / "archkit.json").read_text(encoding="utf-8"))
            self.assertNotIn("registers", cfg)
            self.assertNotIn("external_tools", cfg)
            self.assertIn("templates/*", cfg["readonly"])
            for name in ("inbound", "templates", "deliverables", "internal"):
                self.assertTrue((Path(d) / name).is_dir(), name)
            self.assertIn("目前狀態", (Path(d) / "README.md").read_text(encoding="utf-8"))
            lint = subprocess.run([sys.executable, "-B", str(SCRIPT), "lint"], cwd=d, capture_output=True, text=True)
            self.assertEqual(lint.returncode, 0, lint.stdout)
            self.assertIn("0 個提醒", lint.stdout)

    def test_init_follows_an_existing_config(self):
        with tempfile.TemporaryDirectory() as d:
            regs = {
                "D": {"path": "log/decisions.tsv", "id": "D\\d{3}", "title": "decision", "date": "date"},
                "Q": {"path": "log/open.tsv", "id": "Q\\d{3}", "title": "問題", "status": "狀態", "closed": ["已回覆"]},
            }
            (Path(d) / "archkit.json").write_text(json.dumps({"registers": regs, "links": []}), encoding="utf-8")
            r = subprocess.run([sys.executable, "-B", str(SCRIPT), "init"], cwd=d, capture_output=True, text=True)
            self.assertFalse((Path(d) / "tracking").exists())
            self.assertFalse((Path(d) / "log/decisions.tsv").exists())
            self.assertIn("要自己建：log/decisions.tsv、log/open.tsv", r.stdout)

    def test_layout_keeps_existing_state_file(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "README.md").write_text("我的現況\n", encoding="utf-8")
            subprocess.run([sys.executable, "-B", str(SCRIPT), "init", "--layout"], cwd=d, capture_output=True, text=True)
            self.assertEqual((Path(d) / "README.md").read_text(encoding="utf-8"), "我的現況\n")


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
        self.assertIn("D002\t2030-01-03\t線路先用單一條", p.read("tracking/decisions.tsv"))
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
        self.assertIn("Q001\t客戶\t有沒有既有的網路\tKD-01\t架構師\t2030-01-05\tanswered\n", p.read("tracking/questions.tsv"))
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


DOCS = {
    "stage": "簽約",
    "parties": {"us": "範例雲端", "customer": "範例銀行"},
    "documents": [
        {"id": "sow", "name": "工作說明書", "stage": "簽約", "sharing": "external", "readers": ["it"],
         "template": "templates/sow.docx", "source": "src/sow", "output": "deliverables/sow"},
        {"id": "estimate", "name": "人天估算", "stage": "簽約", "sharing": "internal", "output": "internal/estimate"},
    ],
    "readers": {"it": {"who": "客戶資訊單位的工程師", "knows": "懂網路，不熟這朵雲", "wants": "知道要開哪些規則"}},
    "outbound": {"paths": ["deliverables/*"], "internal_terms": ["人天", "毛利"]},
}


def make_docx(path, xml):
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("word/document.xml", xml)


class DocumentTest(unittest.TestCase):
    def test_docs_lists_templates_and_loose_files(self):
        p = Project(config=DOCS, extra={"templates/wbs.xlsx": "x", "src/sow/a.md": "內文\n"})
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
        for text in ("內部文件，產出卻放在外寄範圍", "sharing 要寫 external 或 internal", "讀者「主管」沒有定義",
                     "stage「規劃」", "找不到「沒有這一份」", "不認得的欄位「stagee」"):
            self.assertIn(text, r.stdout)

    def test_terminology_is_a_warning_and_skips_readonly(self):
        cfg = {"terminology": {"甲方": "範例銀行"}}
        p = Project(config=cfg, extra={"src/a.md": "甲方應提供帳號\n", "inbound/x.md": "甲方原文\n"})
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
            r = subprocess.run([sys.executable, "-B", str(SCRIPT), "brief"], cwd=d, capture_output=True, text=True,
                               env={"PATH": "/usr/bin:/bin"})
            self.assertEqual((r.returncode, r.stdout, r.stderr), (0, "", ""))
        p = Project()
        p.write("archkit.json", "{ 壞掉")
        r = p.run("brief")
        self.assertEqual((r.returncode, r.stdout), (0, ""))


class ConfigTest(unittest.TestCase):
    def test_wrong_shape_stops_every_command_but_lint(self):
        p = Project(config={"confidential_terms": "範例銀行", "facts": {"max_age_days": "30"}})
        r = p.run("status")
        self.assertEqual(r.returncode, 2)
        self.assertIn("archkit.json.confidential_terms 要是陣列", r.stderr)
        self.assertIn("archkit.json.facts.max_age_days 要是整數", r.stderr)
        lint = p.run("lint")
        self.assertEqual(lint.returncode, 1)
        self.assertIn("錯誤  archkit.json.confidential_terms 要是陣列", lint.stdout)

    def test_groups_merge_with_defaults_and_config_prints_effective_values(self):
        p = Project(config={"facts": {"max_age_days": 14}, "tools": {"diagram": "next-ai-drawio"}})
        self.assertEqual(p.run("config", "facts.max_age_days").stdout.strip(), "14")
        self.assertEqual(p.run("config", "facts.dir").stdout.strip(), "research")
        self.assertEqual(p.run("config", "tools.diagram").stdout.strip(), "next-ai-drawio")
        self.assertEqual(p.run("config", "language").stdout.strip(), "zh-TW")
        self.assertEqual(p.run("config", "沒有這個").returncode, 2)
        self.assertNotIn("_shape", p.run("config").stdout)

    def test_enumerations_and_next_date(self):
        r = Project(config={"history": "svn", "writing": {"people": "nicknames"}, "next": {"date": "下週一"}}).run("lint")
        for text in ("history 要寫 folders 或 git", "writing.people 要寫 roles 或 names", "next.date「下週一」"):
            self.assertIn(text, r.stdout)

    def test_next_shows_days_left_and_warns_when_past(self):
        p = Project(config={"next": {"date": "2030-01-05", "what": "啟動會議"}})
        self.assertIn("下一個時間點：2030-01-05 啟動會議（還有 2 天）", p.run("--today", "2030-01-03", "status").stdout)
        self.assertIn("已經過了，該更新了", p.run("--today", "2030-01-09", "lint").stdout)

    def test_custom_stages(self):
        p = Project(config={"stages": ["評估", "導入"], "stage": "導入"})
        self.assertEqual(p.run("--today", "2030-01-03", "lint").returncode, 0)
        self.assertIn("stage「設計」", Project(config={"stages": ["評估"], "stage": "設計"}).run("lint").stdout)

    def test_external_document_without_readers_is_a_warning(self):
        docs = [{"id": "sow", "name": "工作說明書", "sharing": "external"}]
        r = Project(config={"documents": docs}).run("--today", "2030-01-03", "lint")
        self.assertEqual(r.returncode, 0)
        self.assertIn("還沒寫給誰看", r.stdout)


FACTS = dict(CONFIG, registers={**CONFIG["registers"], "F": {
    "path": "tracking/facts.tsv", "id": "F\\d{3}", "title": "claim", "date": "checked", "recheck": "checked", "optional": True,
}})
FACT_ROWS = (
    "id\tclaim\tverdict\tsource\tmaturity\tchecked\n"
    "F001\t某服務支援私有端點\t成立\thttps://example.com/a\tGA\t2029-11-01\n"
    "F002\t某功能在某區域可用\t查不到\t\t\t\n"
)


class ConfigChangeTest(unittest.TestCase):
    def project(self, **more):
        return Project(config={"parties": PARTIES, "outbound": {"internal_terms": ["人天"]}, **more})

    def saved(self, p):
        return json.loads(p.read("archkit.json"))

    def test_explain_says_what_a_setting_accepts(self):
        p = self.project()
        out = p.run("config", "--explain", "parties.vendor.withhold").stdout
        for text in ("陣列，可以任意增減", '現在：["報價", "折扣"]', "archkit outbound 檢查給這一方的檔案時加查"):
            self.assertIn(text, out)
        self.assertIn("key 自己取", p.run("config", "--explain", "readers").stdout)
        self.assertIn("只認這幾個 key：date、what", p.run("config", "--explain", "next").stdout)
        self.assertIn("加在預設清單後面", p.run("config", "--explain", "external_tools").stdout)
        self.assertIn("整個取代預設值", p.run("config", "--explain", "registers").stdout)
        self.assertIn("預設：30", p.run("config", "--explain", "facts.max_age_days").stdout)
        self.assertEqual(p.run("config", "--explain", "registers.Q.anything").returncode, 0)

    def test_explain_names_what_is_not_a_setting(self):
        p = self.project()
        r = p.run("config", "--explain", "parties.us.tier")
        self.assertEqual(r.returncode, 3)
        self.assertIn("parties.us 只認 name、role、withhold", r.stdout)
        r = p.run("config", "--explain", "confidental_terms")
        self.assertEqual(r.returncode, 3)
        self.assertIn("是不是要寫 confidential_terms", r.stdout)
        self.assertEqual(p.run("config", "--explain", "stage.sub").returncode, 3)

    def test_explain_lists_every_setting(self):
        out = self.project().run("config", "--explain").stdout
        for key in ("language", "parties", "readonly", "registers"):
            self.assertIn(f"\n{key}\n", "\n" + out)

    def test_set_writes_after_checking(self):
        p = self.project()
        r = p.run("config", "--set", "facts.max_age_days=14")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("facts.max_age_days：30 → 14", r.stdout)
        self.assertIn("已寫入", r.stdout)
        self.assertEqual(self.saved(p)["facts"], {"max_age_days": 14})
        r = p.run("config", "--set", 'parties.partner={"name": "範例夥伴", "role": "合作廠商"}', "--set", "stage=設計")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.saved(p)["parties"]["partner"]["role"], "合作廠商")
        self.assertEqual(self.saved(p)["stage"], "設計")
        self.assertEqual(p.run("--today", "2030-01-03", "lint").returncode, 0)

    def test_dry_run_writes_nothing(self):
        p = self.project()
        before = p.read("archkit.json")
        r = p.run("config", "--set", "stage=設計", "--dry-run")
        self.assertIn("試跑，沒有寫入", r.stdout)
        self.assertEqual(p.read("archkit.json"), before)

    def test_append_and_unset(self):
        p = self.project()
        r = p.run("config", "--set", "confidential_terms+=新代號")
        self.assertIn("加了 新代號", r.stdout)
        self.assertEqual(self.saved(p)["confidential_terms"][-1], "新代號")
        self.assertIn("已經有", p.run("config", "--set", "confidential_terms+=新代號").stdout)
        p.run("config", "--set", "ignore+=drafts/*")
        self.assertEqual(self.saved(p)["ignore"], ["archived/*", "templates/*", ".git/*", "drafts/*"])
        p.run("config", "--set", "external_tools+=my_search")
        self.assertEqual(self.saved(p)["external_tools"], ["my_search"])
        self.assertIn("WebSearch", json.loads(p.run("config", "external_tools").stdout))
        self.assertEqual(p.run("config", "--unset", "ignore").returncode, 0)
        self.assertNotIn("ignore", self.saved(p))
        self.assertEqual(p.run("config", "--unset", "language").returncode, 2)
        self.assertEqual(p.run("config", "--set", "stage+=x").returncode, 2)

    def test_refuses_what_archkit_does_not_read(self):
        p = self.project()
        before = p.read("archkit.json")
        r = p.run("config", "--set", "parties.us.tier=2")
        self.assertEqual(r.returncode, 3)
        self.assertIn("不認得 parties.us.tier", r.stdout)
        r = p.run("config", "--set", 'parties.vendor={"name": "範例原廠", "tier": 1}')
        self.assertEqual(r.returncode, 3)
        self.assertIn("不認得的欄位「tier」", r.stdout)
        self.assertEqual(p.run("config", "--set", "my_note=x").returncode, 3)
        self.assertEqual(p.read("archkit.json"), before)

    def test_refuses_what_would_break(self):
        docs = [{"id": "ask", "name": "提問單", "sharing": "external", "to": ["vendor"]}]
        p = self.project(documents=docs)
        before = p.read("archkit.json")
        r = p.run("config", "--set", "facts.max_age_days=abc")
        self.assertEqual(r.returncode, 1)
        self.assertIn("facts.max_age_days 要是整數", r.stdout)
        r = p.run("config", "--set", "stage=規劃")
        self.assertEqual(r.returncode, 1)
        self.assertIn("stage「規劃」不在", r.stdout)
        r = p.run("config", "--unset", "parties.vendor")
        self.assertEqual(r.returncode, 1)
        self.assertIn("ask 的收件方「vendor」沒有定義", r.stdout)
        self.assertEqual(p.read("archkit.json"), before)

    def test_new_warnings_are_shown_but_do_not_block(self):
        r = self.project().run("--today", "2030-01-09", "config", "--set", 'next={"date": "2030-01-05", "what": "啟動會議"}')
        self.assertEqual(r.returncode, 0)
        self.assertIn("會多出這些提醒", r.stdout)
        self.assertIn("已經過了", r.stdout)

    def test_set_can_repair_a_misshapen_config(self):
        p = Project(config=dict(CONFIG, confidential_terms="範例銀行"))
        self.assertEqual(p.run("status").returncode, 2)
        r = p.run("config", "--set", 'confidential_terms=["範例銀行"]')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(p.run("status").returncode, 0)


NOTES = dict(CONFIG, registers={**CONFIG["registers"], "N": {
    "path": "tracking/notes.tsv", "id": "N\\d{3}", "title": "note", "status": "status", "closed": ["失效"],
    "default_status": "有效", "due": "until", "date": "since", "optional": True, "remind": True,
}})
NOTE_ROWS = "id\tnote\twhy\tsince\tuntil\tstatus\n"


class NotesTest(unittest.TestCase):
    def project(self):
        return Project(config=NOTES, extra={"tracking/notes.tsv": NOTE_ROWS})

    def test_add_fills_status_and_start_date(self):
        p = self.project()
        r = p.run("--today", "2030-03-10", "add", "N", "note=這週先不要寄東西給客戶", "until=2030-03-14")
        self.assertEqual(r.stdout.strip(), "N001")
        self.assertIn("N001\t這週先不要寄東西給客戶\t\t2030-03-10\t2030-03-14\t有效", p.read("tracking/notes.tsv"))

    def test_expired_note_is_flagged_and_open_ended_note_is_not(self):
        p = self.project()
        p.run("--today", "2030-03-01", "add", "N", "note=窗口休假先找代理商", "until=2030-03-05")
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
            subprocess.run([sys.executable, "-B", str(SCRIPT), "init"], cwd=d, capture_output=True, text=True)
            self.assertEqual((Path(d) / "tracking/notes.tsv").read_text(encoding="utf-8"), NOTE_ROWS)


class FactsTest(unittest.TestCase):
    def test_optional_register_may_be_missing(self):
        p = Project(config=FACTS)
        self.assertEqual(p.run("--today", "2030-01-03", "lint").returncode, 0)
        r = p.run("add", "F", "claim=x")
        self.assertEqual(r.returncode, 2)
        self.assertIn("還沒建立", r.stderr)

    def test_stale_and_undated_facts_are_warnings(self):
        p = Project(config=FACTS, extra={"tracking/facts.tsv": FACT_ROWS, "src/sow.md": "依據 F001。\n"})
        r = p.run("--today", "2030-01-03", "lint")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("F：1 列沒有查證日期（F002）", r.stdout)
        self.assertIn("F：1 列超過 30 天沒重查（最舊 F001，2029-11-01）", r.stdout)
        fresh = Project(config={**FACTS, "facts": {"max_age_days": 90}}, extra={"tracking/facts.tsv": FACT_ROWS})
        self.assertNotIn("沒重查", fresh.run("--today", "2030-01-03", "lint").stdout)

    def test_add_fact_fills_checked_date_and_dangling_fact_is_an_error(self):
        p = Project(config=FACTS, extra={"tracking/facts.tsv": FACT_ROWS, "src/sow.md": "依據 F009。\n"})
        r = p.run("--today", "2030-01-03", "add", "F", "claim=新的一句", "verdict=成立", "source=https://example.com/b")
        self.assertEqual(r.stdout.strip(), "F003")
        self.assertIn("F003\t新的一句\t成立\thttps://example.com/b\t\t2030-01-03", p.read("tracking/facts.tsv"))
        self.assertIn("F009 不存在", p.run("lint").stdout)

    def test_init_creates_the_facts_register(self):
        with tempfile.TemporaryDirectory() as d:
            subprocess.run([sys.executable, "-B", str(SCRIPT), "init"], cwd=d, capture_output=True, text=True)
            self.assertTrue((Path(d) / "tracking/facts.tsv").is_file())
            r = subprocess.run([sys.executable, "-B", str(SCRIPT), "add", "F", "claim=x"], cwd=d, capture_output=True, text=True)
            self.assertEqual(r.stdout.strip(), "F001")


PARTIES = {
    "us": {"name": "範例雲端", "role": "經銷與導入"},
    "customer": {"name": "範例銀行", "role": "客戶"},
    "vendor": {"name": "範例原廠", "role": "原廠", "withhold": ["報價", "折扣"]},
    "disti": {"name": "範例代理", "role": "代理商", "withhold": ["客戶預算"]},
}


class PartyTest(unittest.TestCase):
    def cfg(self, **more):
        base = {"parties": PARTIES, "outbound": {"internal_terms": ["人天"]}}
        base.update(more)
        return base

    def test_status_shows_roles(self):
        out = Project(config=self.cfg()).run("status").stdout
        self.assertIn("我方 範例雲端（經銷與導入）｜客戶 範例銀行（客戶）｜原廠 範例原廠｜代理商 範例代理", out)

    def test_old_form_still_works(self):
        p = Project(config={"parties": {"us": "範例雲端", "customer": "範例銀行", "others": ["原廠"]},
                            "documents": [{"id": "ask", "name": "提問單", "sharing": "external", "to": ["原廠"]}]})
        self.assertIn("我方 範例雲端｜客戶 範例銀行｜其他 原廠", p.run("status").stdout)
        r = p.run("--today", "2030-01-03", "lint")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertNotIn("收件方", r.stdout)

    def test_party_must_be_a_name_or_an_object(self):
        r = Project(config={"parties": {"us": ["範例雲端"]}}).run("lint")
        self.assertEqual(r.returncode, 1)
        self.assertIn("parties.us 要是字串，或是寫了 name 的物件", r.stdout)
        r = Project(config={"parties": {"us": {"name": "範例雲端", "withhold": "報價"}}}).run("lint")
        self.assertIn("parties.us.withhold 要是陣列", r.stdout)
        r = Project(config={"parties": {"us": {"name": "範例雲端", "rol": "x"}}}).run("--today", "2030-01-03", "lint")
        self.assertEqual(r.returncode, 0)
        self.assertIn("不認得的欄位「rol」", r.stdout)

    def test_lint_checks_recipients(self):
        docs = [
            {"id": "sow", "name": "工作說明書", "sharing": "external", "readers": ["it"], "to": ["customer", "夥伴"]},
            {"id": "est", "name": "估算", "sharing": "internal", "to": ["us", "vendor"]},
            {"id": "ask", "name": "提問單", "sharing": "external", "readers": ["it"], "to": ["vendor"]},
            {"id": "deck", "name": "簡報", "sharing": "external", "readers": ["it"]},
        ]
        readers = {"it": {"who": "客戶資訊單位", "party": "customer"}, "pm": {"who": "某人", "party": "沒這方"}}
        out = Project(config=self.cfg(documents=docs, readers=readers)).run("lint").stdout
        for text in (
            "sow 的收件方「夥伴」沒有定義在 parties 裡",
            "est 是內部文件，卻寫了要給 vendor",
            "ask 的讀者「it」是 範例銀行 的人，但收件方（to）沒有這一方",
            "deck 是對外文件，外部有 3 方，還沒寫給哪幾方（to）",
            "readers：pm 的 party「沒這方」沒有定義在 parties 裡",
        ):
            self.assertIn(text, out)

    def test_two_parties_need_no_recipients(self):
        docs = [{"id": "sow", "name": "工作說明書", "sharing": "external", "readers": ["it"]}]
        cfg = {"parties": {"us": "範例雲端", "customer": "範例銀行"}, "documents": docs, "readers": {"it": {"who": "x"}}}
        self.assertNotIn("還沒寫給哪幾方", Project(config=cfg).run("lint").stdout)

    def test_outbound_to_adds_that_party_terms(self):
        p = Project(config=self.cfg(), extra={"deliverables/ask.md": "這次的報價先不談。\n"})
        plain = p.run("outbound", "deliverables/ask.md")
        self.assertEqual(plain.returncode, 0, plain.stdout)
        self.assertIn("沒有指定收件方", plain.stdout)
        r = p.run("outbound", "--to", "vendor", "deliverables/ask.md")
        self.assertEqual(r.returncode, 1)
        self.assertIn("「報價」（不給範例原廠看）", r.stdout)
        self.assertIn("依收件方加查：範例原廠（2 個字眼）", r.stdout)
        self.assertEqual(p.run("outbound", "--to", "customer", "deliverables/ask.md").returncode, 0)
        bad = p.run("outbound", "--to", "nobody", "deliverables/ask.md")
        self.assertEqual(bad.returncode, 2)
        self.assertIn("parties 裡沒有「nobody」", bad.stderr)

    def test_outbound_uses_the_document_recipients(self):
        docs = [
            {"id": "ask", "name": "提問單", "sharing": "external", "to": ["vendor"], "source": "src/ask.md", "output": "deliverables/ask"},
            {"id": "sow", "name": "工作說明書", "sharing": "external", "to": ["customer"], "output": "deliverables/sow"},
        ]
        p = Project(config=self.cfg(documents=docs), extra={
            "deliverables/ask/v1.md": "折扣另議。\n", "deliverables/sow/v1.md": "折扣另議。\n", "src/ask.md": "報價。\n",
        })
        r = p.run("outbound")
        self.assertEqual(r.returncode, 1)
        self.assertIn("deliverables/ask/v1.md:1：「折扣」（不給範例原廠看）", r.stdout)
        self.assertNotIn("deliverables/sow/v1.md", r.stdout)
        self.assertEqual(p.run("outbound", "src/ask.md").returncode, 1)
        self.assertIn("收件 範例原廠", p.run("docs").stdout)

    def test_withhold_alone_is_enough_to_check(self):
        p = Project(config={"parties": PARTIES}, extra={"deliverables/a.md": "折扣\n"})
        self.assertEqual(p.run("outbound").returncode, 2)
        self.assertEqual(p.run("outbound", "--to", "vendor").returncode, 1)


class OutboundTest(unittest.TestCase):
    def test_finds_term_split_across_word_runs(self):
        p = Project(config=DOCS)
        make_docx(p.root / "deliverables/sow/v1/sow.docx", "<w:p><w:r><w:t>共 12 人</w:t></w:r><w:r><w:t>天</w:t></w:r></w:p>")
        r = p.run("outbound")
        self.assertEqual(r.returncode, 1)
        self.assertIn("deliverables/sow/v1/sow.docx:word/document.xml：「人天」", r.stdout)

    def test_clean_folder_passes_and_reports_unreadable(self):
        p = Project(config=DOCS, extra={"deliverables/wbs.md": "工作項目與日期\n", "deliverables/sow.pdf": "%PDF"})
        make_docx(p.root / "deliverables/sow.docx", "<w:t>範圍內工作</w:t>")
        r = p.run("outbound")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("deliverables/sow.pdf", r.stdout)
        self.assertIn("檢查了 2 個檔案", r.stdout)

    def test_checks_a_given_file_outside_outbound_paths(self):
        p = Project(config=DOCS, extra={"meetings/2030-01-05_kickoff/agenda.md": "議程\n\n毛利 30%\n"})
        r = p.run("outbound", "meetings/2030-01-05_kickoff/agenda.md")
        self.assertEqual(r.returncode, 1)
        self.assertIn("agenda.md:3：「毛利」", r.stdout)

    def test_refuses_to_pass_without_terms(self):
        r = Project().run("outbound")
        self.assertEqual(r.returncode, 2)
        self.assertIn("internal_terms 是空的", r.stdout)


class PlaybookTest(unittest.TestCase):
    def test_lists_bundled_and_project_playbooks(self):
        bundled = sorted(x.stem for x in (SCRIPT.parent.parent / "playbooks").glob("*.md"))
        self.assertTrue(bundled)
        local = "---\nname: ours\ndescription: 公司自己的做法\n---\n\n# 我們的\n"
        p = Project(config={"playbooks": [bundled[0], "playbooks/ours.md"]}, extra={"playbooks/ours.md": local})
        out = p.run("playbooks").stdout
        self.assertIn(f"* {bundled[0]}", out)
        self.assertIn("* playbooks/ours.md　公司自己的做法", out)
        self.assertIn("# 我們的", p.run("playbooks", "playbooks/ours.md").stdout)
        self.assertEqual(p.run("lint").returncode, 0)

    def test_works_outside_a_project(self):
        with tempfile.TemporaryDirectory() as d:
            r = subprocess.run([sys.executable, "-B", str(SCRIPT), "playbooks"], cwd=d, capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("archkit 附的", r.stdout)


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

    def test_misshapen_config_blocks_external_and_keeps_readonly(self):
        p = Project(config=dict(CONFIG, confidential_terms="範例銀行"), extra={"inbound/vendor/deck.md": "原件\n"})
        r = p.guard("WebSearch", {"query": "anything"})
        self.assertEqual(r.returncode, 2)
        self.assertIn("confidential_terms 要是陣列", r.stderr)
        self.assertEqual(p.guard("Edit", {"file_path": str(p.root / "inbound/vendor/deck.md")}).returncode, 2)
        self.assertEqual(p.guard("Edit", {"file_path": str(p.root / "archkit.json")}).returncode, 0)

    def test_new_doc_lookup_tools_count_as_external(self):
        for tool in ("mcp__x__search_documents", "mcp__x__aws___get_regional_availability", "mcp__x__answer_query"):
            self.assertEqual(Project().guard(tool, {"query": "範例銀行"}).returncode, 2, tool)

    def test_external_tools_add_to_the_defaults(self):
        p = Project(config=dict(CONFIG, external_tools=["my_search"]))
        self.assertEqual(p.guard("mcp__x__my_search", {"q": "範例銀行"}).returncode, 2)
        self.assertEqual(p.guard("WebSearch", {"query": "範例銀行"}).returncode, 2)
        tools = json.loads(p.run("config", "external_tools").stdout)
        self.assertIn("WebSearch", tools)
        self.assertEqual(tools.count("my_search"), 1)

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
