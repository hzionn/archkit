"""設定：形狀檢查、合併、解釋、驗過再改。"""

import json
import unittest

from support import CONFIG, PARTIES, Project


class ConfigTest(unittest.TestCase):
    def test_wrong_shape_stops_every_command_but_lint(self):
        p = Project(
            config={"confidential_terms": "範例銀行", "facts": {"max_age_days": "30"}}
        )
        r = p.run("status")
        self.assertEqual(r.returncode, 2)
        self.assertIn("archkit.json.confidential_terms 要是陣列", r.stderr)
        self.assertIn("archkit.json.facts.max_age_days 要是整數", r.stderr)
        lint = p.run("lint")
        self.assertEqual(lint.returncode, 1)
        self.assertIn("錯誤  archkit.json.confidential_terms 要是陣列", lint.stdout)

    def test_groups_merge_with_defaults_and_config_prints_effective_values(self):
        p = Project(
            config={
                "facts": {"max_age_days": 14},
                "tools": {"diagram": "next-ai-drawio"},
            }
        )
        self.assertEqual(p.run("config", "facts.max_age_days").stdout.strip(), "14")
        self.assertEqual(p.run("config", "facts.dir").stdout.strip(), "research")
        self.assertEqual(
            p.run("config", "tools.diagram").stdout.strip(), "next-ai-drawio"
        )
        self.assertEqual(p.run("config", "language").stdout.strip(), "zh-TW")
        self.assertEqual(p.run("config", "沒有這個").returncode, 2)
        self.assertNotIn("_shape", p.run("config").stdout)

    def test_enumerations_and_next_date(self):
        r = Project(
            config={
                "history": "svn",
                "writing": {"people": "nicknames"},
                "next": {"date": "下週一"},
            }
        ).run("lint")
        for text in (
            "history 要寫 folders 或 git",
            "writing.people 要寫 roles 或 names",
            "next.date「下週一」",
        ):
            self.assertIn(text, r.stdout)

    def test_next_shows_days_left_and_warns_when_past(self):
        p = Project(config={"next": {"date": "2030-01-05", "what": "啟動會議"}})
        self.assertIn(
            "下一個時間點：2030-01-05 啟動會議（還有 2 天）",
            p.run("--today", "2030-01-03", "status").stdout,
        )
        self.assertIn(
            "已經過了，該更新了", p.run("--today", "2030-01-09", "lint").stdout
        )

    def test_custom_stages(self):
        p = Project(config={"stages": ["評估", "導入"], "stage": "導入"})
        self.assertEqual(p.run("--today", "2030-01-03", "lint").returncode, 0)
        self.assertIn(
            "stage「設計」",
            Project(config={"stages": ["評估"], "stage": "設計"}).run("lint").stdout,
        )

    def test_external_document_without_readers_is_a_warning(self):
        docs = [{"id": "sow", "name": "工作說明書", "sharing": "external"}]
        r = Project(config={"documents": docs}).run("--today", "2030-01-03", "lint")
        self.assertEqual(r.returncode, 0)
        self.assertIn("還沒寫給誰看", r.stdout)


class ConfigChangeTest(unittest.TestCase):
    def project(self, **more):
        return Project(
            config={
                "parties": PARTIES,
                "outbound": {"internal_terms": ["人天"]},
                **more,
            }
        )

    def saved(self, p):
        return json.loads(p.read("archkit.json"))

    def test_explain_says_what_a_setting_accepts(self):
        p = self.project()
        out = p.run("config", "--explain", "parties.vendor.withhold").stdout
        for text in (
            "陣列，可以任意增減",
            '現在：["報價", "折扣"]',
            "archkit outbound 檢查給這一方的檔案時加查",
        ):
            self.assertIn(text, out)
        self.assertIn("key 自己取", p.run("config", "--explain", "readers").stdout)
        self.assertIn(
            "只認這幾個 key：date、what", p.run("config", "--explain", "next").stdout
        )
        self.assertIn(
            "加在預設清單後面", p.run("config", "--explain", "external_tools").stdout
        )
        self.assertIn(
            "整個取代預設值", p.run("config", "--explain", "registers").stdout
        )
        self.assertIn(
            "預設：30", p.run("config", "--explain", "facts.max_age_days").stdout
        )
        self.assertEqual(
            p.run("config", "--explain", "registers.Q.anything").returncode, 0
        )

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
        r = p.run(
            "config",
            "--set",
            'parties.partner={"name": "範例夥伴", "role": "合作廠商"}',
            "--set",
            "stage=設計",
        )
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
        self.assertIn(
            "已經有", p.run("config", "--set", "confidential_terms+=新代號").stdout
        )
        p.run("config", "--set", "ignore+=drafts/*")
        self.assertEqual(
            self.saved(p)["ignore"], ["archived/*", "templates/*", ".git/*", "drafts/*"]
        )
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
        docs = [
            {"id": "ask", "name": "提問單", "sharing": "external", "to": ["vendor"]}
        ]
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
        r = self.project().run(
            "--today",
            "2030-01-09",
            "config",
            "--set",
            'next={"date": "2030-01-05", "what": "啟動會議"}',
        )
        self.assertEqual(r.returncode, 0)
        self.assertIn("會多出這些提醒", r.stdout)
        self.assertIn("已經過了", r.stdout)

    def test_set_can_repair_a_misshapen_config(self):
        p = Project(config=dict(CONFIG, confidential_terms="範例銀行"))
        self.assertEqual(p.run("status").returncode, 2)
        r = p.run("config", "--set", 'confidential_terms=["範例銀行"]')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(p.run("status").returncode, 0)

    def test_remove_from_array_numeric_string_and_list_index_lookup(self):
        docs = [{"id": "sow", "name": "SOW", "sharing": "external", "version": "v0.1"}]
        p = self.project(documents=docs)
        self.assertEqual(p.run("config", "documents.0.version").stdout.strip(), "v0.1")
        r = p.run("config", "--set", "confidential_terms+=202601")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("202601", self.saved(p)["confidential_terms"])
        r = p.run("config", "--set", "parties.vendor.withhold-=折扣")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("拿掉 折扣", r.stdout)
        self.assertEqual(self.saved(p)["parties"]["vendor"]["withhold"], ["報價"])
        self.assertIn(
            "沒有", p.run("config", "--set", "parties.vendor.withhold-=折扣").stdout
        )
        self.assertEqual(p.run("config", "--set", "stage-=設計").returncode, 2)
