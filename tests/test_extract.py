"""archkit extract：抽取 Office（docx/xlsx/pptx）與壓縮 .drawio 的純文字。"""

import base64
import subprocess
import sys
import tempfile
import unittest
import urllib.parse
import zipfile
import zlib
from pathlib import Path

from support import SCRIPT


def run_extract(path):
    return subprocess.run(
        [sys.executable, "-B", str(SCRIPT), "extract", str(path)],
        capture_output=True,
        text=True,
    )


class ExtractTest(unittest.TestCase):
    def test_extracts_docx_paragraphs_and_tables_outside_project(self):
        with tempfile.TemporaryDirectory() as d:
            dst = Path(d) / "sow.docx"
            xml = (
                '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
                "<w:body>"
                "<w:p><w:r><w:t>第一章 範圍</w:t></w:r></w:p>"
                "<w:tbl><w:tr>"
                "<w:tc><w:p><w:r><w:t>項目</w:t></w:r></w:p></w:tc>"
                "<w:tc><w:p><w:r><w:t>負責方</w:t></w:r></w:p></w:tc>"
                "</w:tr></w:tbl>"
                "</w:body></w:document>"
            )
            with zipfile.ZipFile(dst, "w") as z:
                z.writestr("word/document.xml", xml)
            r = run_extract(dst)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("第一章 範圍", r.stdout)
            self.assertIn("項目 | 負責方", r.stdout)

    def test_extracts_pptx_and_notes(self):
        with tempfile.TemporaryDirectory() as d:
            dst = Path(d) / "deck.pptx"
            slide = (
                '<p:sld xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"'
                ' xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">'
                "<a:p><a:r><a:t>整體架構</a:t></a:r></a:p></p:sld>"
            )
            note = (
                '<p:notes xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"'
                ' xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">'
                "<a:p><a:r><a:t>講者提醒</a:t></a:r></a:p></p:notes>"
            )
            with zipfile.ZipFile(dst, "w") as z:
                z.writestr("ppt/slides/slide1.xml", slide)
                z.writestr("ppt/notesSlides/notesSlide1.xml", note)
            r = run_extract(dst)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("## Slide 1", r.stdout)
            self.assertIn("整體架構", r.stdout)
            self.assertIn("[備忘] 講者提醒", r.stdout)

    def test_extracts_xlsx_shared_strings_and_sheet_names(self):
        with tempfile.TemporaryDirectory() as d:
            dst = Path(d) / "wbs.xlsx"
            wb = (
                '<workbook><sheets><sheet name="時程" sheetId="1"/></sheets></workbook>'
            )
            ss = "<sst><si><t>任務一</t></si><si><t>架構師</t></si></sst>"
            sh = (
                "<worksheet><sheetData><row>"
                '<c t="s"><v>0</v></c><c t="s"><v>1</v></c><c><v>5</v></c>'
                "</row></sheetData></worksheet>"
            )
            with zipfile.ZipFile(dst, "w") as z:
                z.writestr("xl/workbook.xml", wb)
                z.writestr("xl/sharedStrings.xml", ss)
                z.writestr("xl/worksheets/sheet1.xml", sh)
            r = run_extract(dst)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("## 時程", r.stdout)
            self.assertIn("任務一\t架構師\t5", r.stdout)

    def test_extracts_compressed_drawio_and_rejects_unsupported(self):
        with tempfile.TemporaryDirectory() as d:
            xml = urllib.parse.quote(
                '<mxGraphModel><root><mxCell value="API &lt;br&gt; Gateway"/></root></mxGraphModel>'
            )
            comp = zlib.compressobj(9, zlib.DEFLATED, -15)
            b64 = base64.b64encode(comp.compress(xml.encode()) + comp.flush()).decode()
            dr = Path(d) / "arch.drawio"
            dr.write_text(
                f'<mxfile><diagram name="網路層">{b64}</diagram></mxfile>',
                encoding="utf-8",
            )
            r = run_extract(dr)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("## 網路層", r.stdout)
            self.assertIn("- API Gateway", r.stdout)

            pdf = Path(d) / "a.pdf"
            pdf.write_bytes(b"%PDF-1.4")
            bad = run_extract(pdf)
            self.assertEqual(bad.returncode, 2)
            self.assertIn("不支援抽取", bad.stderr)
            self.assertEqual(run_extract(Path(d) / "missing.docx").returncode, 2)
