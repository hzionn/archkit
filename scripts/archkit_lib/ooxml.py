"""Office Open XML 共用的部分：照檔案自己的關聯表（.rels）找部件、拿段落文字、讀圖表與 SmartArt。

docx、pptx、xlsx 都從這裡找部件，不從檔名猜；猜不到的事寫進 notes 交給使用者。"""

import posixpath
import xml.etree.ElementTree as ET

MAX_PART = 200 * 1024 * 1024
DRAW_SKIP = {"pPr", "rPr", "endParaRPr"}


def local(name):
    return name.rsplit("}", 1)[-1] if isinstance(name, str) else ""


def attr(elem, name):
    """不管命名空間，拿叫這個名字的屬性。"""
    return next((v for k, v in elem.attrib.items() if local(k) == name), "")


def rel_id(elem):
    return next((v for k, v in elem.attrib.items() if k.endswith("}id")), "")


def has(z, name):
    try:
        z.getinfo(name)
    except KeyError:
        return False
    return True


def read_xml(z, name):
    if not has(z, name):
        raise ValueError(f"檔案裡少了 {name}，可能壞了")
    if z.getinfo(name).file_size > MAX_PART:
        raise ValueError(f"{name} 解開後太大，不讀")
    return parse_xml(z.read(name), name)


def parse_xml(data, name):
    if b"<!DOCTYPE" in data[:4096] or b"<!ENTITY" in data[:4096]:
        raise ValueError(f"{name} 帶了 DTD，不讀")
    return ET.fromstring(data)


def rels_of(z, part):
    """part 的關聯表：[(id, 類型的最後一段, 目標部件的路徑)]。part 給空字串是整包的。"""
    folder, base = posixpath.split(part)
    name = posixpath.join(folder, "_rels", base + ".rels")
    out = []
    for rel in read_xml(z, name) if has(z, name) else []:
        target = rel.attrib.get("Target", "")
        if rel.attrib.get("TargetMode") == "External" or not target:
            continue
        path = target.lstrip("/")
        if not target.startswith("/"):
            path = posixpath.normpath(posixpath.join(folder, target))
        kind = rel.attrib.get("Type", "").rsplit("/", 1)[-1]
        out.append((rel.attrib.get("Id", ""), kind, path))
    return out


def main_part(z, usual):
    for _, kind, path in rels_of(z, ""):
        if kind == "officeDocument" and has(z, path):
            return path
    return usual if has(z, usual) else None


def inline_text(elem, skip):
    """elem 底下照順序的文字；skip 裡的子樹不進去。"""
    out = []

    def walk(node):
        for child in node:
            name = local(child.tag)
            if name in skip:
                continue
            if name == "t":
                out.append(child.text or "")
            elif name == "tab":
                out.append("\t")
            elif name in ("br", "cr"):
                out.append("\n")
            elif name == "noBreakHyphen":
                out.append("-")
            elif name in ("footnoteReference", "endnoteReference"):
                out.append("［註］")  # 註的內容另外列在後面，這裡標出位置
            else:
                walk(child)

    walk(elem)
    return "".join(out).strip()


def count(root, *names):
    """root 底下有幾個叫這些名字的元素。相容用的備份區塊（Fallback）裡是同一份東西，不重複算。"""
    n, stack = 0, [root]
    while stack:
        for child in stack.pop():
            n += local(child.tag) in names
            if local(child.tag) != "Fallback":
                stack.append(child)
    return n


def picture_note(n, notes):
    if n:
        notes.append(f"有 {n} 張圖片，圖裡的字抽不到，要看原檔。")


def shape_paras(node):
    out = []
    for p in node.iter():
        if local(p.tag) != "p":
            continue
        text = inline_text(p, DRAW_SKIP)
        ppr = next((c for c in p if local(c.tag) == "pPr"), None)
        level = ppr.attrib.get("lvl", "0") if ppr is not None else "0"
        if text:
            out.append("  " * (int(level) if level.isdigit() else 0) + text)
    return out


def chart_text(root):
    seen = []
    for e in root.iter():
        if local(e.tag) == "p":
            found = [inline_text(e, DRAW_SKIP)]
        elif local(e.tag) == "strCache":
            found = [(v.text or "").strip() for v in e.iter() if local(v.tag) == "v"]
        else:
            continue
        seen.extend(x for x in found if x and x not in seen)
    return "[圖表] " + "、".join(seen) if seen else ""


def related_graphics(z, rels):
    """SmartArt 與圖表的文字放在另外的部件裡，從關聯表找過去。"""
    lines = []
    for _, kind, path in rels:
        if kind == "diagramData" and has(z, path):
            lines.extend(shape_paras(read_xml(z, path)))
        elif kind in ("chart", "chartEx") and has(z, path):
            lines.append(chart_text(read_xml(z, path)))
    return [x for x in lines if x]
