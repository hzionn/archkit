"""讀 pptx：投影片照簡報登記的順序，備忘照每張投影片自己的關聯表找。"""

import re

from .ooxml import (
    count,
    has,
    local,
    main_part,
    picture_note,
    read_xml,
    rel_id,
    related_graphics,
    rels_of,
    shape_paras,
)

NOT_NOTES = {"sldNum", "dt", "hdr", "ftr", "sldImg"}


def placeholder(sp):
    for e in sp.iter():
        if local(e.tag) == "ph":
            return e.attrib.get("type", "obj")
        if local(e.tag) == "txBody":
            break
    return ""


def slide_text(root, skip_kinds):
    """一張投影片（或備忘頁）的文字：標題在前，其餘照圖層順序；表格一列一行。"""
    title, body = [], []

    def walk(node):
        for child in node:
            name = local(child.tag)
            if name == "sp":
                kind = placeholder(child)
                if kind not in skip_kinds:
                    into = title if kind in ("title", "ctrTitle") else body
                    into.extend(shape_paras(child))
            elif name == "tbl":
                for tr in (x for x in child if local(x.tag) == "tr"):
                    cells = [
                        " ".join(s.strip() for s in shape_paras(tc))
                        for tc in tr
                        if local(tc.tag) == "tc"
                    ]
                    if any(cells):
                        body.append(" | ".join(cells))
            elif name == "p":
                body.extend(shape_paras(node))
                return
            elif name != "Fallback":
                walk(child)

    walk(root)
    return title + body


def slide_order(z, notes):
    main = main_part(z, "ppt/presentation.xml")
    if main:
        by_id = {i: p for i, k, p in rels_of(z, main) if k == "slide"}
        ids = [rel_id(e) for e in read_xml(z, main).iter() if local(e.tag) == "sldId"]
        slides = [by_id[i] for i in ids if i in by_id and has(z, by_id[i])]
        if slides:
            return slides
    found = sorted(
        (int(m.group(1)), name)
        for name in z.namelist()
        for m in [re.fullmatch(r"ppt/slides/slide(\d+)\.xml", name)]
        if m
    )
    if not found:
        raise ValueError("找不到投影片，檔案可能壞了或不是簡報檔")
    notes.append("找不到簡報的順序表，投影片照檔名排，順序可能跟實際的不一樣。")
    return [name for _, name in found]


def pptx_lines(z, notes):
    lines, pictures = [], 0
    for num, path in enumerate(slide_order(z, notes), 1):
        root = read_xml(z, path)
        hidden = "（隱藏）" if root.attrib.get("show") in ("0", "false") else ""
        lines.append(f"## Slide {num}{hidden}")
        lines.extend(slide_text(root, {"sldNum", "dt"}))
        rels = rels_of(z, path)
        lines.extend(related_graphics(z, rels))
        for note in [p for _, k, p in rels if k == "notesSlide" and has(z, p)]:
            said = slide_text(read_xml(z, note), NOT_NOTES)
            if said:
                lines.append("[備忘] " + " / ".join(s.strip() for s in said))
        lines.append("")
        pictures += count(root, "pic")
    picture_note(pictures, notes)
    return lines
