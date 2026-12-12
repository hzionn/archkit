"""各方、收件方與外寄前檢查。"""

import base64
import unittest
import urllib.parse
import zipfile
import zlib

from support import DOCS, PARTIES, Project, make_docx


class PartyTest(unittest.TestCase):
    def cfg(self, **more):
        base = {"parties": PARTIES, "outbound": {"internal_terms": ["人天"]}}
        base.update(more)
        return base

    def test_status_shows_roles(self):
        out = Project(config=self.cfg()).run("status").stdout
        self.assertIn(
            "我方 範例雲端（經銷與導入）｜客戶 範例銀行（客戶）｜原廠 範例原廠｜代理商 範例代理",
            out,
        )

    def test_old_form_still_works(self):
        p = Project(
            config={
                "parties": {
                    "us": "範例雲端",
                    "customer": "範例銀行",
                    "others": ["原廠"],
                },
                "documents": [
                    {
                        "id": "ask",
                        "name": "提問單",
                        "sharing": "external",
                        "to": ["原廠"],
                    }
                ],
            }
        )
        self.assertIn("我方 範例雲端｜客戶 範例銀行｜其他 原廠", p.run("status").stdout)
        r = p.run("--today", "2030-01-03", "lint")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertNotIn("收件方", r.stdout)

    def test_party_must_be_a_name_or_an_object(self):
        r = Project(config={"parties": {"us": ["範例雲端"]}}).run("lint")
        self.assertEqual(r.returncode, 1)
        self.assertIn("parties.us 要是字串，或是寫了 name 的物件", r.stdout)
        r = Project(
            config={"parties": {"us": {"name": "範例雲端", "withhold": "報價"}}}
        ).run("lint")
        self.assertIn("parties.us.withhold 要是陣列", r.stdout)
        r = Project(config={"parties": {"us": {"name": "範例雲端", "rol": "x"}}}).run(
            "--today", "2030-01-03", "lint"
        )
        self.assertEqual(r.returncode, 0)
        self.assertIn("不認得的欄位「rol」", r.stdout)

    def test_lint_checks_recipients(self):
        docs = [
            {
                "id": "sow",
                "name": "工作說明書",
                "sharing": "external",
                "readers": ["it"],
                "to": ["customer", "夥伴"],
            },
            {
                "id": "est",
                "name": "估算",
                "sharing": "internal",
                "to": ["us", "vendor"],
            },
            {
                "id": "ask",
                "name": "提問單",
                "sharing": "external",
                "readers": ["it"],
                "to": ["vendor"],
            },
            {"id": "deck", "name": "簡報", "sharing": "external", "readers": ["it"]},
        ]
        readers = {
            "it": {"who": "客戶資訊單位", "party": "customer"},
            "pm": {"who": "某人", "party": "沒這方"},
        }
        out = (
            Project(config=self.cfg(documents=docs, readers=readers)).run("lint").stdout
        )
        for text in (
            "sow 的收件方「夥伴」沒有定義在 parties 裡",
            "est 是內部文件，卻寫了要給 vendor",
            "ask 的讀者「it」是 範例銀行 的人，但收件方（to）沒有這一方",
            "deck 是對外文件，外部有 3 方，還沒寫給哪幾方（to）",
            "readers：pm 的 party「沒這方」沒有定義在 parties 裡",
        ):
            self.assertIn(text, out)

    def test_two_parties_need_no_recipients(self):
        docs = [
            {
                "id": "sow",
                "name": "工作說明書",
                "sharing": "external",
                "readers": ["it"],
            }
        ]
        cfg = {
            "parties": {"us": "範例雲端", "customer": "範例銀行"},
            "documents": docs,
            "readers": {"it": {"who": "x"}},
        }
        self.assertNotIn("還沒寫給哪幾方", Project(config=cfg).run("lint").stdout)

    def test_outbound_to_adds_that_party_terms(self):
        p = Project(
            config=self.cfg(), extra={"deliverables/ask.md": "這次的報價先不談。\n"}
        )
        plain = p.run("outbound", "deliverables/ask.md")
        self.assertEqual(plain.returncode, 0, plain.stdout)
        self.assertIn("沒有指定收件方", plain.stdout)
        r = p.run("outbound", "--to", "vendor", "deliverables/ask.md")
        self.assertEqual(r.returncode, 1)
        self.assertIn("「報價」（不給範例原廠看）", r.stdout)
        self.assertIn("依收件方加查：範例原廠（2 個字眼）", r.stdout)
        self.assertEqual(
            p.run("outbound", "--to", "customer", "deliverables/ask.md").returncode, 0
        )
        bad = p.run("outbound", "--to", "nobody", "deliverables/ask.md")
        self.assertEqual(bad.returncode, 2)
        self.assertIn("parties 裡沒有「nobody」", bad.stderr)

    def test_outbound_uses_the_document_recipients(self):
        docs = [
            {
                "id": "ask",
                "name": "提問單",
                "sharing": "external",
                "to": ["vendor"],
                "source": "src/ask.md",
                "output": "deliverables/ask",
            },
            {
                "id": "sow",
                "name": "工作說明書",
                "sharing": "external",
                "to": ["customer"],
                "output": "deliverables/sow",
            },
        ]
        p = Project(
            config=self.cfg(documents=docs),
            extra={
                "deliverables/ask/v1.md": "折扣另議。\n",
                "deliverables/sow/v1.md": "折扣另議。\n",
                "src/ask.md": "報價。\n",
            },
        )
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
        make_docx(
            p.root / "deliverables/sow/v1/sow.docx",
            "<w:p><w:r><w:t>共 12 人</w:t></w:r><w:r><w:t>天</w:t></w:r></w:p>",
        )
        r = p.run("outbound")
        self.assertEqual(r.returncode, 1)
        self.assertIn(
            "deliverables/sow/v1/sow.docx:word/document.xml：「人天」", r.stdout
        )

    def test_clean_folder_passes_and_reports_unreadable(self):
        p = Project(
            config=DOCS,
            extra={
                "deliverables/wbs.md": "工作項目與日期\n",
                "deliverables/sow.pdf": "%PDF",
            },
        )
        make_docx(p.root / "deliverables/sow.docx", "<w:t>範圍內工作</w:t>")
        r = p.run("outbound")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("deliverables/sow.pdf", r.stdout)
        self.assertIn("檢查了 2 個檔案", r.stdout)

    def test_reads_mermaid_source(self):
        p = Project(
            config=DOCS,
            extra={"deliverables/flow.mmd": "flowchart LR\n  A[毛利 30%] --> B\n"},
        )
        r = p.run("outbound")
        self.assertEqual(r.returncode, 1)
        self.assertIn("deliverables/flow.mmd:2：「毛利」", r.stdout)

    def test_checks_a_given_file_outside_outbound_paths(self):
        p = Project(
            config=DOCS,
            extra={"meetings/2030-01-05_kickoff/agenda.md": "議程\n\n毛利 30%\n"},
        )
        r = p.run("outbound", "meetings/2030-01-05_kickoff/agenda.md")
        self.assertEqual(r.returncode, 1)
        self.assertIn("agenda.md:3：「毛利」", r.stdout)

    def test_refuses_to_pass_without_terms(self):
        r = Project().run("outbound")
        self.assertEqual(r.returncode, 2)
        self.assertIn("internal_terms 是空的", r.stdout)

    def test_missing_explicit_path_fails(self):
        r = Project(config=DOCS).run("outbound", "deliverables/does-not-exist.docx")
        self.assertEqual(r.returncode, 2)
        self.assertIn("找不到要檢查的路徑", r.stderr)

    def test_reports_multiple_hits_attributes_and_hygiene_in_office(self):
        p = Project(config=DOCS)
        dst = p.root / "deliverables/sow.docx"
        dst.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(dst, "w") as z:
            z.writestr(
                "word/document.xml",
                "<w:p><w:t>第一次人天</w:t><w:ins><w:t>第二次人天</w:t></w:ins></w:p>",
            )
            z.writestr("word/comments.xml", '<w:comment w:id="1" w:author="毛利審核"/>')
            z.writestr(
                "word/_rels/doc.rels", '<Relationship Target="https://x/人天估算"/>'
            )
            z.writestr("docProps/core.xml", "<dc:creator>王小明</dc:creator>")
            z.writestr("docProps/app.xml", "<Company>範例雲端</Company>")
        r = p.run("outbound")
        self.assertEqual(r.returncode, 1)
        self.assertEqual(r.stdout.count("word/document.xml：「人天」"), 2)
        self.assertIn("word/comments.xml：「毛利」", r.stdout)
        self.assertIn("word/_rels/doc.rels：「人天」", r.stdout)
        self.assertIn("含未接受的追蹤修訂", r.stdout)
        self.assertIn("含殘留註解", r.stdout)
        self.assertIn("作者：王小明", r.stdout)
        self.assertIn("公司：範例雲端", r.stdout)

    def test_reads_compressed_drawio_and_doc_withhold_without_internal_terms(self):
        xml = urllib.parse.quote(
            '<mxGraphModel><mxCell value="含毛利估算"/></mxGraphModel>'
        )
        comp = zlib.compressobj(9, zlib.DEFLATED, -15)
        b64 = base64.b64encode(comp.compress(xml.encode()) + comp.flush()).decode()
        p = Project(
            config=DOCS,
            extra={
                "deliverables/arch.drawio": f"<mxfile><diagram>{b64}</diagram></mxfile>",
                "deliverables/bad.drawio": "<mxfile><diagram>!!!not-b64!!!</diagram></mxfile>",
            },
        )
        r = p.run("outbound")
        self.assertEqual(r.returncode, 1)
        self.assertIn("deliverables/arch.drawio:diagram#1：「毛利」", r.stdout)
        self.assertIn("deliverables/bad.drawio", r.stdout)
        docs = [
            {
                "id": "a",
                "name": "問",
                "sharing": "external",
                "to": ["vendor"],
                "output": "./deliverables/ask",
            }
        ]
        p2 = Project(
            config={"parties": PARTIES, "documents": docs},
            extra={"deliverables/ask/q.md": "折扣\n"},
        )
        self.assertEqual(p2.run("outbound").returncode, 1)
