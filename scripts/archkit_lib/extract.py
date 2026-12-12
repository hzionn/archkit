"""archkit extract：把 Office（docx/xlsx/pptx/ODF）與 .drawio 抽成可讀純文字，供審閱與冷讀使用。

抽不到或沒把握的事（圖片裡的字、猜出來的順序）印在 stderr，不混進內容。"""

import base64
import html
import re
import sys
import urllib.parse
import zipfile
import zlib
from pathlib import Path
from xml.etree.ElementTree import ParseError

from .docx import docx_lines
from .odf import odf_lines
from .ooxml import local, parse_xml
from .outbound import TEXT_EXT
from .pptx import pptx_lines
from .xlsx import xlsx_lines

READERS = {
    **dict.fromkeys((".docx", ".docm", ".dotx", ".dotm"), docx_lines),
    **dict.fromkeys((".pptx", ".pptm", ".ppsx", ".ppsm", ".potx", ".potm"), pptx_lines),
    **dict.fromkeys((".xlsx", ".xlsm", ".xltx", ".xltm"), xlsx_lines),
    **dict.fromkeys((".odt", ".ods", ".odp"), odf_lines),
}
OLE_MAGIC = b"\xd0\xcf\x11\xe0"  # 舊版二進位格式，或是加了密碼的 Office 檔


def clean_label(value):
    text = html.unescape(re.sub(r"<[^>]+>", " ", value or ""))  # 標籤是 HTML 排版
    return re.sub(r"\s+", " ", text).strip()


def diagram_model(diagram):
    """<diagram> 裡的圖：直接放 XML，或是壓縮過再 base64 的字串。"""
    for child in diagram:
        if local(child.tag) == "mxGraphModel":
            return child
    raw = (diagram.text or "").strip()
    if not raw:
        return None
    inflated = zlib.decompress(base64.b64decode(raw), -15)
    xml = urllib.parse.unquote(inflated.decode("utf-8", errors="replace"))
    return parse_xml(xml.encode("utf-8"), "diagram")


def diagram_lines(model):
    """一頁圖：先列每個圖形的文字，再列誰連到誰。"""
    owner = {}  # 有自訂屬性的圖形包在 <object> 裡，文字在它的 label
    for obj in model.iter():
        if local(obj.tag) in ("object", "UserObject"):
            owner.update({id(c): obj for c in obj if local(c.tag) == "mxCell"})
    cells = []
    for cell in model.iter():
        if local(cell.tag) == "mxCell":
            obj = owner.get(id(cell))
            label = obj.attrib.get("label") if obj is not None else cell.get("value")
            cid = (obj if obj is not None else cell).attrib.get("id", "")
            cells.append((cid, cell, clean_label(label)))
    edges = {cid for cid, cell, _ in cells if cell.get("edge") == "1"}
    names = {cid: text for cid, cell, text in cells if cid not in edges}
    on_edge = {}  # 連線上的字可能是掛在線底下的另一個圖形
    for _, cell, text in cells:
        if text and cell.get("parent") in edges:
            on_edge.setdefault(cell.get("parent"), []).append(text)
    lines = [
        f"- {text}"
        for cid, cell, text in cells
        if text and cid not in edges and cell.get("parent") not in edges
    ]
    links = []
    for cid, cell, text in cells:
        if cid in edges:
            ends = [
                names.get(cell.get(k))
                or ("（沒有文字的圖形）" if cell.get(k) else "（沒接上）")
                for k in ("source", "target")
            ]
            said = "、".join([text] * bool(text) + on_edge.get(cid, []))
            links.append(f"- {ends[0]} → {ends[1]}" + (f"：{said}" if said else ""))
    return lines + (["連線：", *links] if links else [])


def drawio_lines(path, notes):
    root = parse_xml(path.read_bytes(), path.name)
    if local(root.tag) == "mxGraphModel":
        return diagram_lines(root)
    lines = []
    for num, diagram in enumerate(
        (d for d in root.iter() if local(d.tag) == "diagram"), 1
    ):
        model = diagram_model(diagram)
        lines.append(f"## {diagram.attrib.get('name') or f'Diagram {num}'}")
        lines.extend(diagram_lines(model) if model is not None else [])
        lines.append("")
    if not lines:
        raise ValueError("裡面沒有 <diagram>，不像 draw.io 的檔案")
    return lines


def extract_file(path, notes):
    """回傳純文字；不支援的格式回傳 None。notes 收抽不到或沒把握的事。"""
    ext = path.suffix.lower()
    if ext in TEXT_EXT:
        return path.read_text(encoding="utf-8-sig", errors="replace")
    if ext == ".drawio":
        return "\n".join(drawio_lines(path, notes)).strip() + "\n"
    if ext not in READERS:
        return None
    with path.open("rb") as f:
        if f.read(4) == OLE_MAGIC:
            raise ValueError("這是加了密碼的檔案或舊版二進位格式，解開或另存新檔再抽")
    with zipfile.ZipFile(path) as z:
        return "\n".join(READERS[ext](z, notes)).strip() + "\n"


def cmd_extract(args):
    p = Path(args.path)
    target = p if p.is_absolute() else (Path.cwd() / p)
    if not target.is_file():
        print(f"找不到檔案：{args.path}", file=sys.stderr)
        return 2
    notes = []
    try:
        out = extract_file(target, notes)
    except (
        OSError,
        zipfile.BadZipFile,
        ParseError,
        ValueError,
        zlib.error,
        RuntimeError,  # 壓縮檔裡的項目要密碼、XML 巢狀深到爆
        NotImplementedError,  # 沒看過的壓縮方式
    ) as e:
        print(f"讀取 {args.path} 失敗：{e}", file=sys.stderr)
        return 2
    if out is None:
        print(
            f"不支援抽取 {args.path}（PDF、圖片或舊版二進位格式請手動檢視）。",
            file=sys.stderr,
        )
        return 2
    if not out.strip():
        notes.append("沒有抽到任何文字：檔案是空的，或內容都是圖片。")
    if hasattr(sys.stdout, "reconfigure"):  # Windows 的管線預設不是 UTF-8
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stdout.write(out)
    for note in notes:
        print(f"提醒：{note}", file=sys.stderr)
    return 0
