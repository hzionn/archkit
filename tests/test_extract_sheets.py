"""archkit extract：xlsx、ODF 與 .drawio。"""

import base64
import unittest
import urllib.parse
import zlib

from extract_support import ODF, Case, X, rels, run_extract


class XlsxTest(Case):
    def book(self):
        """工作表的順序是「風險、時程（隱藏）」；檔名的編號相反。"""
        return {
            "_rels/.rels": rels(("rId1", "officeDocument", "xl/workbook.xml")),
            "xl/workbook.xml": (
                f"<workbook {X}><workbookPr/><sheets>"
                '<sheet name="風險" sheetId="2" r:id="rId2"/>'
                '<sheet name="時程" sheetId="1" state="hidden" r:id="rId1"/>'
                "</sheets></workbook>"
            ),
            "xl/_rels/workbook.xml.rels": rels(
                ("rId1", "worksheet", "worksheets/sheet1.xml"),
                ("rId2", "worksheet", "worksheets/sheet2.xml"),
                ("rId3", "sharedStrings", "sharedStrings.xml"),
                ("rId4", "styles", "styles.xml"),
            ),
            "xl/sharedStrings.xml": (
                f"<sst {X}><si><t>任務</t></si>"
                "<si><r><t>設</t></r><r><t>計</t></r><rPh><t>せっけい</t></rPh></si>"
                "<si><t>第一行\n第二行</t></si></sst>"
            ),
            "xl/styles.xml": (
                f'<styleSheet {X}><numFmts count="1">'
                '<numFmt numFmtId="164" formatCode="yyyy&quot;年&quot;m&quot;月&quot;d&quot;日&quot;"/>'
                "</numFmts><cellXfs>"
                '<xf numFmtId="0"/><xf numFmtId="14"/><xf numFmtId="164"/><xf numFmtId="9"/>'
                "</cellXfs></styleSheet>"
            ),
            "xl/worksheets/sheet1.xml": (
                f"<worksheet {X}><sheetData>"
                '<row r="1"><c r="A1" t="s"><v>0</v></c><c r="C1" t="s"><v>1</v></c></row>'
                '<row r="2"><c r="B2" s="1"><v>47557</v></c><c r="C2" s="2"><v>47557.75</v></c>'
                '<c r="D2" s="3"><v>0.07</v></c><c r="E2"><v>0.30000000000000004</v></c>'
                '<c r="F2"><f>SUM(A1:A2)</f></c><c r="G2" t="b"><v>1</v></c>'
                '<c r="H2" t="inlineStr"><is><t>直接寫的</t></is></c>'
                '<c r="I2" t="s"><v>2</v></c><c r="J2"><v>20300315</v></c></row>'
                "</sheetData></worksheet>"
            ),
            "xl/worksheets/sheet2.xml": (
                f'<worksheet {X}><sheetData><row><c t="str"><v>延期</v></c></row>'
                "</sheetData></worksheet>"
            ),
        }

    def test_names_order_alignment_and_formats(self):
        r = self.extract("wbs.xlsx", self.book())
        self.assertEqual(
            r.stdout.splitlines(),
            [
                "## 風險",
                "延期",
                "",
                "## 時程（隱藏）",
                "任務\t\t設計",
                "\t2030-03-15\t2030-03-15 18:00\t7%\t0.3\t=SUM(A1:A2)\tTRUE"
                "\t直接寫的\t第一行 第二行\t20300315",
            ],
        )
        self.assertEqual(r.stderr, "")

    def test_1904_date_system(self):
        parts = self.book()
        parts["xl/workbook.xml"] = parts["xl/workbook.xml"].replace(
            "<workbookPr/>", '<workbookPr date1904="1"/>'
        )
        self.assertIn("\t2034-03-16\t", self.extract("wbs.xlsx", parts).stdout)

    def test_without_relationships_says_names_are_a_guess(self):
        parts = {
            "xl/workbook.xml": '<workbook><sheets><sheet name="時程" sheetId="1"/></sheets></workbook>',
            "xl/sharedStrings.xml": "<sst><si><t>任務一</t></si><si><t>架構師</t></si></sst>",
            "xl/worksheets/sheet1.xml": (
                "<worksheet><sheetData><row>"
                '<c t="s"><v>0</v></c><c t="s"><v>1</v></c><c><v>5</v></c>'
                "</row></sheetData></worksheet>"
            ),
        }
        r = self.extract("wbs.xlsx", parts)
        self.assertIn("## 時程\n任務一\t架構師\t5\n", r.stdout)
        self.assertIn("可能配錯", r.stderr)


class OdfTest(Case):
    def content(self, body):
        return {
            "content.xml": f"<office:document-content {ODF}>{body}</office:document-content>"
        }

    def test_odt_text_tables_and_hidden_parts(self):
        cell = "<table:table-cell><text:p>{}</text:p>{}</table:table-cell>"
        inner = f"<table:table><table:table-row>{cell.format('內層甲', '')}</table:table-row></table:table>"
        body = (
            "<office:body><office:text>"
            "<text:tracked-changes><text:p>刪掉的</text:p></text:tracked-changes>"
            '<text:h text:outline-level="2">目標</text:h>'
            '<text:p>甲<text:s text:c="2"/>乙<office:annotation><text:p>註解</text:p></office:annotation>'
            "<text:note><text:note-citation>1</text:note-citation><text:note-body>"
            "<text:p>註腳</text:p></text:note-body></text:note>"
            "<draw:frame><draw:text-box><text:p>方塊</text:p></draw:text-box></draw:frame></text:p>"
            "<text:list><text:list-item><text:p>清單項</text:p></text:list-item></text:list>"
            f"<table:table><table:table-row>{cell.format('項目', '')}{cell.format('外層', inner)}"
            "</table:table-row></table:table>"
            "</office:text></office:body>"
        )
        parts = self.content(body)
        parts["styles.xml"] = (
            f"<office:document-styles {ODF} xmlns:style='urn:style'><style:header>"
            "<text:p>頁首文字</text:p></style:header></office:document-styles>"
        )
        self.assertEqual(
            self.extract("a.odt", parts).stdout.splitlines(),
            [
                "## 目標",
                "甲  乙［註：註腳］",
                "方塊",
                "- 清單項",
                "項目 | 外層 [內層甲]",
                "",
                "## 頁首與頁尾",
                "頁首文字",
            ],
        )

    def test_ods_sheets_and_odp_slides(self):
        sheet = (
            "<office:body><office:spreadsheet>"
            '<table:table table:name="時程"><table:table-row>'
            "<table:table-cell><text:p>甲</text:p></table:table-cell>"
            '<table:table-cell table:number-columns-repeated="2"/>'
            "<table:table-cell><text:p>丁</text:p></table:table-cell>"
            '<table:table-cell table:number-columns-repeated="16380"/>'
            "</table:table-row></table:table></office:spreadsheet></office:body>"
        )
        self.assertEqual(
            self.extract("a.ods", self.content(sheet)).stdout, "## 時程\n甲\t\t\t丁\n"
        )
        deck = (
            "<office:body><office:presentation><draw:page><draw:frame><draw:text-box>"
            "<text:p>第一張</text:p></draw:text-box></draw:frame><presentation:notes>"
            "<draw:frame><draw:text-box><text:p>備忘</text:p></draw:text-box></draw:frame>"
            "</presentation:notes></draw:page></office:presentation></office:body>"
        )
        self.assertEqual(
            self.extract("a.odp", self.content(deck)).stdout,
            "## Slide 1\n第一張\n[備忘] 備忘\n",
        )


class DrawioTest(Case):
    MODEL = (
        '<mxGraphModel><root><mxCell id="0"/><mxCell id="1" parent="0"/>'
        '<mxCell id="2" value="用戶端&lt;br&gt;瀏覽器" vertex="1" parent="1"/>'
        '<object label="API &amp;amp; 閘道" owner="平台組" id="3">'
        '<mxCell vertex="1" parent="1"/></object>'
        '<mxCell id="4" value="" vertex="1" parent="1"/>'
        '<mxCell id="5" value="HTTPS" edge="1" parent="1" source="2" target="3"/>'
        '<mxCell id="6" edge="1" parent="1" source="3" target="4"/>'
        '<mxCell id="7" value="私有連線" style="edgeLabel;" vertex="1" parent="6"/>'
        '<mxCell id="8" edge="1" parent="1" source="3"/>'
        "</root></mxGraphModel>"
    )

    def test_labels_objects_and_connections(self):
        path = self.dir / "arch.drawio"
        path.write_text(
            f'<mxfile><diagram id="a">{self.MODEL}</diagram>'
            '<diagram name="第二頁"><mxGraphModel><root>'
            '<mxCell id="2" value="備援站台" vertex="1"/></root></mxGraphModel></diagram></mxfile>',
            encoding="utf-8",
        )
        r = run_extract(path)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(
            r.stdout.splitlines(),
            [
                "## Diagram 1",
                "- 用戶端 瀏覽器",
                "- API & 閘道",
                "連線：",
                "- 用戶端 瀏覽器 → API & 閘道：HTTPS",
                "- API & 閘道 → （沒有文字的圖形）：私有連線",
                "- API & 閘道 → （沒接上）",
                "",
                "## 第二頁",
                "- 備援站台",
            ],
        )

    def test_compressed_diagram_and_unsupported_files(self):
        comp = zlib.compressobj(9, zlib.DEFLATED, -15)
        raw = urllib.parse.quote(self.MODEL).encode()
        b64 = base64.b64encode(comp.compress(raw) + comp.flush()).decode()
        path = self.dir / "arch.drawio"
        path.write_text(
            f'<mxfile><diagram name="網路層">{b64}</diagram></mxfile>', encoding="utf-8"
        )
        r = run_extract(path)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("## 網路層\n- 用戶端 瀏覽器\n- API & 閘道\n", r.stdout)

        pdf = self.dir / "a.pdf"
        pdf.write_bytes(b"%PDF-1.4")
        bad = run_extract(pdf)
        self.assertEqual(bad.returncode, 2)
        self.assertIn("不支援抽取", bad.stderr)
        self.assertEqual(run_extract(self.dir / "missing.docx").returncode, 2)
        broken = self.dir / "broken.drawio"
        broken.write_text("<mxfile><diagram>不是 base64</diagram></mxfile>", "utf-8")
        self.assertEqual(run_extract(broken).returncode, 2)


if __name__ == "__main__":
    unittest.main()
