"""讀 docx：內文、表格、文字方塊、註腳、頁首頁尾；追蹤修訂裡刪掉與搬走的字不算。"""

import re

from .ooxml import (
    attr,
    count,
    has,
    inline_text,
    local,
    main_part,
    picture_note,
    read_xml,
    related_graphics,
    rels_of,
)

WORD_SKIP = {"pPr", "rPr", "del", "moveFrom", "Fallback", "txbxContent"}
WORD_NOT_TEXT = {"sectPr", "tblPr", "tblGrid", "trPr", "tcPr", *WORD_SKIP}


def word_styles(z, rels):
    """樣式代號 → 段落前綴。標題看樣式的內部名稱（heading N），各語言的 Word 都一樣。"""
    out = {}
    for _, kind, path in rels:
        if kind != "styles" or not has(z, path):
            continue
        for style in read_xml(z, path):
            name = next((attr(c, "val") for c in style if local(c.tag) == "name"), "")
            m = re.fullmatch(r"heading ([1-9])", name.lower())
            if m:
                out[attr(style, "styleId")] = "#" * int(m.group(1)) + " "
            elif name.lower().startswith(("list bullet", "list number")):
                out[attr(style, "styleId")] = "- "
    return out


def para_prefix(p, styles):
    ppr = next((c for c in p if local(c.tag) == "pPr"), None)
    style, numbered = "", False
    for c in ppr if ppr is not None else []:
        if local(c.tag) == "pStyle":
            style = attr(c, "val")
        elif local(c.tag) == "numPr":
            numbered = any(local(n.tag) == "numId" and attr(n, "val") != "0" for n in c)
    return styles.get(style) or ("- " if numbered else "")


def through(node, name):
    """node 底下叫 name 的項目；隔著內容控制項、追蹤修訂這類外殼也找得到。"""
    for child in node:
        if local(child.tag) == name:
            yield child
        elif local(child.tag) not in WORD_NOT_TEXT and local(child.tag) != "tbl":
            yield from through(child, name)


def text_boxes(node):
    for child in node:
        if local(child.tag) == "txbxContent":
            yield child
        elif local(child.tag) not in ("Fallback", "del", "moveFrom"):
            yield from text_boxes(child)


def word_blocks(node, styles, nested=False):
    """node 裡一段一行；表格一列一行，欄位用 | 隔開。儲存格裡的表格收成一對方括號。"""
    lines = []
    for child in node:
        name = local(child.tag)
        if name == "p":
            text = inline_text(child, WORD_SKIP)
            if text:
                lines.append(para_prefix(child, styles) + text)
            for box in text_boxes(child):
                lines.extend(word_blocks(box, styles, nested))
        elif name == "tbl":
            rows = [
                " | ".join(
                    " ".join(word_blocks(tc, styles, True)) for tc in through(tr, "tc")
                )
                for tr in through(child, "tr")
            ]
            rows = [r for r in rows if r.replace("|", "").strip()]
            if rows:
                lines.extend(["[" + "；".join(rows) + "]"] if nested else rows)
        elif name not in WORD_NOT_TEXT:
            lines.extend(word_blocks(child, styles, nested))
    return lines


def docx_lines(z, notes):
    main = main_part(z, "word/document.xml")
    if not main:
        raise ValueError("找不到主文件，檔案可能壞了或不是 Word 檔")
    rels = rels_of(z, main)
    styles = word_styles(z, rels)
    root = read_xml(z, main)
    lines = word_blocks(root, styles)
    for kind, title in (("footnotes", "註腳"), ("endnotes", "章節附註")):
        items = []
        for path in [p for _, k, p in rels if k == kind and has(z, p)]:
            for note in read_xml(z, path):
                if not attr(note, "type"):  # 有 type 的是分隔線
                    items.append(" ".join(word_blocks(note, styles, True)))
        if any(items):
            lines += ["", f"## {title}", *("- " + x for x in items if x)]
    margin = []
    for path in [p for _, k, p in rels if k in ("header", "footer") and has(z, p)]:
        for line in word_blocks(read_xml(z, path), styles):
            if line not in margin:
                margin.append(line)
    if margin:
        lines += ["", "## 頁首與頁尾", *margin]
    graphics = related_graphics(z, rels)
    if graphics:
        lines += ["", "## 圖表與圖形裡的文字", *graphics]
    # 新式圖片是 blip；同一張圖在相容區塊裡還會有一份 imagedata，只有舊式的檔案才單獨數它
    picture_note(count(root, "blip") or count(root, "imagedata"), notes)
    return lines
