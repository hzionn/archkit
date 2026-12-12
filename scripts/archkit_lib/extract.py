"""archkit extract：把 Office（docx/xlsx/pptx/ODF）與 .drawio 成品抽成可讀純文字，供審閱與冷讀使用。"""

import base64
import html
import re
import sys
import urllib.parse
import xml.etree.ElementTree as ET
import zipfile
import zlib
from pathlib import Path

from .outbound import DIAGRAM_RE, TEXT_EXT


def local(tag):
    return tag.rsplit("}", 1)[-1]


def para_text(elem, text_tag="t"):
    buf = []
    for node in elem.iter():
        name = local(node.tag)
        if name == text_tag and node.text:
            buf.append(node.text)
        elif name == "tab":
            buf.append("\t")
        elif name in ("br", "cr"):
            buf.append("\n")
    return "".join(buf).strip()


def extract_docx(z):
    lines = []
    if "word/document.xml" not in z.namelist():
        return lines
    root = ET.fromstring(z.read("word/document.xml"))
    body = next((e for e in root.iter() if local(e.tag) == "body"), root)
    containers = list(body) if local(body.tag) == "body" else [body]
    for child in containers:
        kind = local(child.tag)
        if kind == "p":
            t = para_text(child)
            if t:
                lines.append(t)
        elif kind == "tbl":
            for tr in child:
                if local(tr.tag) != "tr":
                    continue
                cells = [
                    " ".join(
                        para_text(p) for p in tc if local(p.tag) == "p" and para_text(p)
                    )
                    for tc in tr
                    if local(tc.tag) == "tc"
                ]
                if any(cells):
                    lines.append(" | ".join(cells))
        else:
            t = para_text(child)
            if t:
                lines.append(t)
    return lines


def extract_pptx(z):
    lines = []
    slides = sorted(
        (int(m.group(1)), name)
        for name in z.namelist()
        for m in [re.fullmatch(r"ppt/slides/slide(\d+)\.xml", name)]
        if m
    )
    for num, name in slides:
        root = ET.fromstring(z.read(name))
        body = [
            para_text(p) for p in root.iter() if local(p.tag) == "p" and para_text(p)
        ]
        lines.append(f"## Slide {num}")
        lines.extend(body)
        note_name = f"ppt/notesSlides/notesSlide{num}.xml"
        if note_name in z.namelist():
            nroot = ET.fromstring(z.read(note_name))
            notes = [
                para_text(p)
                for p in nroot.iter()
                if local(p.tag) == "p" and para_text(p)
            ]
            if notes:
                lines.append("[備忘] " + " / ".join(notes))
        lines.append("")
    return lines


def extract_xlsx(z):
    shared = []
    if "xl/sharedStrings.xml" in z.namelist():
        sroot = ET.fromstring(z.read("xl/sharedStrings.xml"))
        for si in sroot:
            if local(si.tag) == "si":
                shared.append(
                    "".join(
                        t.text or "" for t in si.iter() if local(t.tag) == "t"
                    ).strip()
                )
    names = []
    if "xl/workbook.xml" in z.namelist():
        wroot = ET.fromstring(z.read("xl/workbook.xml"))
        for sh in wroot.iter():
            if local(sh.tag) == "sheet" and sh.attrib.get("name"):
                names.append(sh.attrib["name"])
    sheets = sorted(
        (int(m.group(1)), name)
        for name in z.namelist()
        for m in [re.fullmatch(r"xl/worksheets/sheet(\d+)\.xml", name)]
        if m
    )
    lines = []
    for idx, (num, name) in enumerate(sheets):
        title = names[idx] if idx < len(names) else f"Sheet {num}"
        lines.append(f"## {title}")
        root = ET.fromstring(z.read(name))
        for row in root.iter():
            if local(row.tag) != "row":
                continue
            vals = []
            for c in row:
                if local(c.tag) != "c":
                    continue
                ctype = c.attrib.get("t", "")
                val = ""
                if ctype == "s":
                    v = next((e.text for e in c if local(e.tag) == "v"), None)
                    if v is not None and v.isdigit() and int(v) < len(shared):
                        val = shared[int(v)]
                elif ctype == "inlineStr":
                    val = "".join(
                        e.text or "" for e in c.iter() if local(e.tag) == "t"
                    ).strip()
                else:
                    v = next((e.text for e in c if local(e.tag) == "v"), None)
                    val = (v or "").strip()
                vals.append(val)
            if any(vals):
                lines.append("\t".join(vals))
        lines.append("")
    return lines


def extract_odf(z):
    if "content.xml" not in z.namelist():
        return []
    root = ET.fromstring(z.read("content.xml"))
    lines = []
    for elem in root.iter():
        if local(elem.tag) in ("h", "p"):
            text = "".join(elem.itertext()).strip()
            if text:
                lines.append(text)
    return lines


def extract_drawio(path):
    text = path.read_text(encoding="utf-8-sig", errors="replace")
    lines = []
    names = re.findall(r'<diagram\b[^>]*name="([^"]*)"', text, re.I)
    for idx, body in enumerate(DIAGRAM_RE.findall(text)):
        raw = body.strip()
        if not raw:
            continue
        if raw.startswith("<"):
            xml = raw
        else:
            inflated = zlib.decompress(base64.b64decode(raw), -15)
            xml = urllib.parse.unquote(inflated.decode("utf-8", errors="replace"))
        title = names[idx] if idx < len(names) else f"Diagram {idx + 1}"
        lines.append(f"## {title}")
        root = ET.fromstring(xml)
        for cell in root.iter():
            val = cell.attrib.get("value", "")
            if not val:
                continue
            cleaned = re.sub(r"<[^>]+>", " ", html.unescape(val))
            cleaned = re.sub(r"\s+", " ", cleaned).strip()
            if cleaned:
                lines.append(f"- {cleaned}")
        lines.append("")
    return lines


def extract_file(path):
    ext = path.suffix.lower()
    if ext in TEXT_EXT:
        return path.read_text(encoding="utf-8-sig", errors="replace")
    if ext == ".drawio":
        return "\n".join(extract_drawio(path)).strip() + "\n"
    if ext in (".docx", ".docm"):
        with zipfile.ZipFile(path) as z:
            return "\n".join(extract_docx(z)).strip() + "\n"
    if ext in (".pptx", ".pptm"):
        with zipfile.ZipFile(path) as z:
            return "\n".join(extract_pptx(z)).strip() + "\n"
    if ext in (".xlsx", ".xlsm"):
        with zipfile.ZipFile(path) as z:
            return "\n".join(extract_xlsx(z)).strip() + "\n"
    if ext in (".odt", ".ods", ".odp"):
        with zipfile.ZipFile(path) as z:
            return "\n".join(extract_odf(z)).strip() + "\n"
    return None


def cmd_extract(args):
    p = Path(args.path)
    target = p if p.is_absolute() else (Path.cwd() / p)
    if not target.is_file():
        print(f"找不到檔案：{args.path}", file=sys.stderr)
        return 2
    try:
        out = extract_file(target)
    except (OSError, zipfile.BadZipFile, ET.ParseError, ValueError, zlib.error) as e:
        print(f"讀取 {args.path} 失敗：{e}", file=sys.stderr)
        return 2
    if out is None:
        print(
            f"不支援抽取 {args.path}（PDF、圖片或舊版二進位格式請手動檢視）。",
            file=sys.stderr,
        )
        return 2
    sys.stdout.write(out)
    return 0
