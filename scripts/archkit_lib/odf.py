"""讀 OpenDocument（odt、ods、odp）的 content.xml，抽出讀者看得到的文字。"""

from .ooxml import attr, has, local, read_xml

# 追蹤修訂裡被刪掉的字、註解、表單控制項：讀者在版面上看不到
HIDDEN = {"tracked-changes", "annotation", "forms", "scripts", "automatic-styles"}
MAX_REPEAT = 256  # 空儲存格可以「重複一千次」，對齊用不到那麼多


def inline(node):
    """一個段落裡的字。文字方塊與圖框另外處理，不混進這一段。"""
    out = []

    def walk(n):
        out.append(n.text or "")
        for child in n:
            name = local(child.tag)
            if name == "s":
                out.append(" " * int(attr(child, "c") or 1))
            elif name == "tab":
                out.append("\t")
            elif name == "line-break":
                out.append("\n")
            elif name == "note":
                body = [inline(p) for p in child.iter() if local(p.tag) == "p"]
                out.append("［註：" + " ".join(x for x in body if x) + "］")
            elif name not in HIDDEN and name != "frame":
                walk(child)
            out.append(child.tail or "")

    walk(node)
    return "".join(out).strip()


def frames(node):
    for child in node:
        if local(child.tag) == "frame":
            yield child
        elif local(child.tag) not in HIDDEN:
            yield from frames(child)


def rows_of(node):
    """這張表自己的列；不往儲存格裡找，裡面的表格由儲存格自己處理。"""
    for child in node:
        if local(child.tag) == "table-row":
            yield child
        elif local(child.tag) in ("table-header-rows", "table-rows", "table-row-group"):
            yield from rows_of(child)


def table_rows(table):
    rows = []
    for row in rows_of(table):
        cells = []
        for cell in row:
            if local(cell.tag) not in ("table-cell", "covered-table-cell"):
                continue
            text = " ".join(blocks(cell, in_cell=True))
            repeat = attr(cell, "number-columns-repeated")
            cells.extend(
                [text] * min(int(repeat) if repeat.isdigit() else 1, MAX_REPEAT)
            )
        while cells and not cells[-1]:
            cells.pop()
        if cells:
            rows.append(cells)
    return rows


def blocks(node, in_cell=False, bullet="", sheet=False):
    """node 裡一段一行。試算表的列用 tab 隔開，文件裡的表格用 | 隔開。"""
    lines, slide = [], 0
    for child in node:
        name = local(child.tag)
        if name in ("p", "h"):
            level = attr(child, "outline-level")
            prefix = "#" * int(level) + " " if name == "h" and level.isdigit() else ""
            text = inline(child)
            if text:
                lines.append((prefix or bullet) + text)
            for frame in frames(child):
                lines.extend(blocks(frame, in_cell))
        elif name == "table":
            rows = table_rows(child)
            if sheet:
                lines += [
                    f"## {attr(child, 'name')}",
                    *("\t".join(r) for r in rows),
                    "",
                ]
            elif in_cell and rows:
                lines.append("[" + "；".join(" | ".join(r) for r in rows) + "]")
            else:
                lines.extend(" | ".join(r) for r in rows)
        elif name == "page":
            slide += 1
            lines.append(f"## Slide {slide}")
            lines.extend(blocks(child))
            lines.append("")
        elif name == "notes":
            said = [x for x in blocks(child) if not x.isdigit()]  # 頁碼欄位不算
            if said:
                lines.append("[備忘] " + " / ".join(said))
        elif name == "list":
            lines.extend(blocks(child, in_cell, "- "))
        elif name not in HIDDEN:
            lines.extend(blocks(child, in_cell, bullet, sheet or name == "spreadsheet"))
    return lines


def odf_lines(z, notes):
    root = read_xml(z, "content.xml")
    pictures = sum(1 for e in root.iter() if local(e.tag) == "image")
    if pictures:
        notes.append(f"有 {pictures} 張圖片，圖裡的字抽不到，要看原檔。")
    lines, margin = blocks(root), []
    if has(z, "styles.xml"):  # 頁首頁尾放在主版頁面裡
        for e in read_xml(z, "styles.xml").iter():
            if local(e.tag).startswith(("header", "footer")):
                margin.extend(x for x in blocks(e) if x not in margin)
    return lines + (["", "## 頁首與頁尾", *margin] if margin else [])
