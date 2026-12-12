"""archkit extract：docx 與 pptx。"""

import unittest

from extract_support import Case, P, W, rels, run_extract


def wp(text, props=""):
    return f"<w:p>{props}<w:r><w:t>{text}</w:t></w:r></w:p>"


class DocxTest(Case):
    def docx(self, body, extra=None, extra_rels=()):
        return {
            "_rels/.rels": rels(("rId1", "officeDocument", "word/main.xml")),
            "word/_rels/main.xml.rels": rels(
                ("rId1", "styles", "styles.xml"), *extra_rels
            ),
            "word/styles.xml": (
                f"<w:styles {W}>"
                '<w:style w:styleId="a1"><w:name w:val="heading 1"/></w:style>'
                '<w:style w:styleId="a2"><w:name w:val="heading 2"/></w:style>'
                "</w:styles>"
            ),
            "word/main.xml": f"<w:document {W}><w:body>{body}</w:body></w:document>",
            **(extra or {}),
        }

    def test_plain_docx_without_relationships_still_reads(self):
        xml = f"<w:document {W}><w:body>{wp('第一章 範圍')}</w:body></w:document>"
        r = self.extract("sow.docx", {"word/document.xml": xml})
        self.assertEqual(r.stdout, "第一章 範圍\n")

    def test_headings_lists_and_nested_tables(self):
        body = (
            wp("範圍", '<w:pPr><w:pStyle w:val="a1"/></w:pPr>')
            + wp("目標", '<w:pPr><w:pStyle w:val="a2"/></w:pPr>')
            + wp(
                "雙線備援",
                '<w:pPr><w:numPr><w:ilvl w:val="0"/><w:numId w:val="3"/></w:numPr></w:pPr>',
            )
            + wp("不是清單", '<w:pPr><w:numPr><w:numId w:val="0"/></w:numPr></w:pPr>')
            + "<w:tbl><w:tr>"
            + f"<w:tc>{wp('項目')}</w:tc><w:tc>{wp('負責方')}</w:tc></w:tr>"
            + f"<w:sdt><w:sdtContent><w:tr><w:tc>{wp('防火牆')}</w:tc><w:tc>{wp('客戶')}"
            + f"<w:tbl><w:tr><w:tc>{wp('內層甲')}</w:tc><w:tc>{wp('內層乙')}</w:tc></w:tr></w:tbl>"
            + "</w:tc></w:tr></w:sdtContent></w:sdt></w:tbl>"
            + f"<w:sdt><w:sdtContent>{wp('控制項裡的段落')}{wp('第二段')}</w:sdtContent></w:sdt>"
        )
        r = self.extract("doc.docx", self.docx(body))
        self.assertEqual(
            r.stdout.splitlines(),
            [
                "# 範圍",
                "## 目標",
                "- 雙線備援",
                "不是清單",
                "項目 | 負責方",
                "防火牆 | 客戶 [內層甲 | 內層乙]",
                "控制項裡的段落",
                "第二段",
            ],
        )

    def test_text_boxes_once_and_tracked_changes_as_accepted(self):
        box = f"<w:txbxContent>{wp('方塊裡的字')}</w:txbxContent>"
        body = (
            "<w:p><w:pPr><w:tabs><w:tab w:val='left' w:pos='720'/></w:tabs></w:pPr>"
            "<w:r><w:t>留著的</w:t></w:r>"
            "<w:del><w:r><w:delText>刪掉的</w:delText></w:r></w:del>"
            "<w:moveFrom><w:r><w:t>搬走的</w:t></w:r></w:moveFrom>"
            "<w:ins><w:r><w:t>新增的</w:t></w:r></w:ins>"
            "<w:r><mc:AlternateContent>"
            f"<mc:Choice Requires='wps'>{box}</mc:Choice><mc:Fallback>{box}</mc:Fallback>"
            "</mc:AlternateContent></w:r></w:p>"
            "<w:p><w:r><a:blip/></w:r></w:p>"
        )
        r = self.extract("doc.docx", self.docx(body))
        self.assertEqual(r.stdout.splitlines(), ["留著的新增的", "方塊裡的字"])
        self.assertIn("有 1 張圖片", r.stderr)

    def test_footnotes_headers_and_footers(self):
        extra = {
            "word/footnotes.xml": (
                f"<w:footnotes {W}>"
                f'<w:footnote w:type="separator" w:id="-1">{wp("分隔線")}</w:footnote>'
                f'<w:footnote w:id="1">{wp("這是註腳")}</w:footnote></w:footnotes>'
            ),
            "word/header1.xml": f"<w:hdr {W}>{wp('頁首文字')}</w:hdr>",
            "word/header2.xml": f"<w:hdr {W}>{wp('頁首文字')}</w:hdr>",
            "word/footer1.xml": f"<w:ftr {W}>{wp('頁尾文字')}</w:ftr>",
        }
        more = (
            ("rId2", "footnotes", "footnotes.xml"),
            ("rId3", "header", "header1.xml"),
            ("rId4", "header", "header2.xml"),
            ("rId5", "footer", "/word/footer1.xml"),
        )
        body = "<w:p><w:r><w:t>內文</w:t></w:r><w:r><w:footnoteReference w:id='1'/></w:r></w:p>"
        r = self.extract("doc.docx", self.docx(body, extra, more))
        self.assertEqual(
            r.stdout.splitlines(),
            [
                "內文［註］",
                "",
                "## 註腳",
                "- 這是註腳",
                "",
                "## 頁首與頁尾",
                "頁首文字",
                "頁尾文字",
            ],
        )

    def test_empty_result_is_reported(self):
        r = self.extract("blank.docx", self.docx("<w:p/>"))
        self.assertEqual(r.stdout.strip(), "")
        self.assertIn("沒有抽到任何文字", r.stderr)

    def test_broken_files_fail_loudly(self):
        cases = {
            "empty.docx": ({"other.xml": "<a/>"}, "找不到主文件"),
            "dtd.docx": (
                {
                    "word/document.xml": '<!DOCTYPE x [<!ENTITY e "x">]><x>&e;</x>',
                },
                "DTD",
            ),
        }
        for name, (parts, message) in cases.items():
            r = run_extract(self.package(name, parts))
            self.assertEqual(r.returncode, 2, name)
            self.assertIn(message, r.stderr)
            self.assertEqual(r.stdout, "")
        locked = self.dir / "locked.docx"
        locked.write_bytes(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\0" * 64)
        r = run_extract(locked)
        self.assertEqual(r.returncode, 2)
        self.assertIn("加了密碼", r.stderr)


def shape(text, kind=""):
    ph = f'<p:nvSpPr><p:nvPr><p:ph type="{kind}"/></p:nvPr></p:nvSpPr>' if kind else ""
    return (
        f"<p:sp>{ph}<p:txBody><a:p><a:r><a:t>{text}</a:t></a:r></a:p></p:txBody></p:sp>"
    )


def slide(*shapes, attrs=""):
    return f"<p:sld {P}{attrs}><p:cSld><p:spTree>{''.join(shapes)}</p:spTree></p:cSld></p:sld>"


class PptxTest(Case):
    def deck(self):
        """簡報裡的順序是 C、A、B；備忘檔的編號跟投影片檔的編號對不上。"""
        table = (
            "<p:graphicFrame><a:graphic><a:graphicData><a:tbl><a:tr>"
            "<a:tc><a:txBody><a:p><a:r><a:t>區域</a:t></a:r></a:p></a:txBody></a:tc>"
            "<a:tc><a:txBody><a:p><a:r><a:t>主站</a:t></a:r></a:p></a:txBody></a:tc>"
            "</a:tr></a:tbl></a:graphicData></a:graphic></p:graphicFrame>"
        )
        notes_c = (
            f"<p:notes {P}><p:cSld><p:spTree>{shape('3', 'sldNum')}"
            f"{shape('C 的備忘', 'body')}</p:spTree></p:cSld></p:notes>"
        )
        return {
            "_rels/.rels": rels(("rId1", "officeDocument", "ppt/presentation.xml")),
            "ppt/presentation.xml": (
                f"<p:presentation {P}><p:sldIdLst>"
                '<p:sldId id="258" r:id="rId9"/><p:sldId id="256" r:id="rId7"/>'
                '<p:sldId id="257" r:id="rId8"/></p:sldIdLst></p:presentation>'
            ),
            "ppt/_rels/presentation.xml.rels": rels(
                ("rId7", "slide", "slides/slide1.xml"),
                ("rId8", "slide", "slides/slide2.xml"),
                ("rId9", "slide", "slides/slide3.xml"),
            ),
            "ppt/slides/slide1.xml": slide(
                shape("A 的內文"), shape("A 標題", "title"), shape("7", "sldNum")
            ),
            "ppt/slides/slide2.xml": slide(shape("B 標題", "title"), attrs=' show="0"'),
            "ppt/slides/slide3.xml": slide(
                shape("C 標題", "ctrTitle"), table, "<p:pic/>"
            ),
            "ppt/slides/_rels/slide1.xml.rels": rels(
                ("rId1", "slideLayout", "../slideLayouts/slideLayout1.xml")
            ),
            "ppt/slides/_rels/slide3.xml.rels": rels(
                ("rId2", "notesSlide", "../notesSlides/notesSlide1.xml")
            ),
            "ppt/notesSlides/notesSlide1.xml": notes_c,
        }

    def test_order_notes_and_titles_follow_the_package(self):
        r = self.extract("deck.pptx", self.deck())
        self.assertEqual(
            r.stdout.splitlines(),
            [
                "## Slide 1",
                "C 標題",
                "區域 | 主站",
                "[備忘] C 的備忘",
                "",
                "## Slide 2",
                "A 標題",
                "A 的內文",
                "",
                "## Slide 3（隱藏）",
                "B 標題",
            ],
        )
        self.assertIn("有 1 張圖片", r.stderr)

    def test_without_presentation_part_says_order_is_a_guess(self):
        parts = {k: v for k, v in self.deck().items() if "presentation" not in k}
        r = self.extract("deck.pptx", parts)
        self.assertTrue(r.stdout.startswith("## Slide 1\nA 標題\n"))
        self.assertIn("順序可能跟實際的不一樣", r.stderr)

    def test_smartart_and_chart_text(self):
        parts = self.deck()
        parts["ppt/slides/_rels/slide1.xml.rels"] = rels(
            ("rId2", "diagramData", "../diagrams/data1.xml"),
            ("rId3", "chart", "../charts/chart1.xml"),
        )
        parts["ppt/diagrams/data1.xml"] = (
            f"<dgm:dataModel xmlns:dgm='urn:dgm' {P}><dgm:pt><dgm:t>"
            "<a:p><a:r><a:t>流程第一步</a:t></a:r></a:p></dgm:t></dgm:pt></dgm:dataModel>"
        )
        parts["ppt/charts/chart1.xml"] = (
            f"<c:chartSpace xmlns:c='urn:c' {P}><c:title><a:p><a:r><a:t>每月流量</a:t></a:r></a:p>"
            "</c:title><c:cat><c:strCache><c:pt><c:v>一月</c:v></c:pt></c:strCache></c:cat>"
            "</c:chartSpace>"
        )
        out = self.extract("deck.pptx", parts).stdout
        self.assertIn("A 的內文\n流程第一步\n[圖表] 每月流量、一月\n", out)


if __name__ == "__main__":
    unittest.main()
