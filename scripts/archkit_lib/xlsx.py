"""讀 xlsx：工作表照活頁簿登記的順序與名稱，儲存格照欄位對齊，日期與百分比印成看得懂的樣子。"""

import datetime
import re

from .ooxml import has, local, main_part, read_xml, rel_id, rels_of

# 內建的日期／時間格式代號（含東亞語系的 27–36、50–58）
BUILTIN_DATES = {*range(14, 23), *range(27, 37), *range(45, 48), *range(50, 59)}
BUILTIN_PERCENT = {9, 10}
# 格式碼裡不算格式的部分：引號裡的字、方括號、跳脫字元、對齊與填滿用的字元
FORMAT_NOISE_RE = re.compile(r'"[^"]*"|\[[^\]]*\]|\\.|_.|\*.')


def format_kind(num_fmt_id, codes):
    code = codes.get(num_fmt_id)
    if code is None:
        if num_fmt_id in BUILTIN_DATES:
            return "date"
        return "percent" if num_fmt_id in BUILTIN_PERCENT else ""
    code = FORMAT_NOISE_RE.sub("", code)
    if re.search(r"[ymdhs]", code, re.I):
        return "date"
    return "percent" if "%" in code else ""


def cell_formats(z, path):
    """每個儲存格樣式（c 的 s 屬性）是日期、百分比，還是一般數字。"""
    if not path or not has(z, path):
        return []
    root = read_xml(z, path)
    codes, kinds = {}, []
    for group in root:
        if local(group.tag) == "numFmts":
            for f in group:
                if f.attrib.get("numFmtId", "").isdigit():
                    codes[int(f.attrib["numFmtId"])] = f.attrib.get("formatCode", "")
    for group in root:
        if local(group.tag) == "cellXfs":
            for xf in group:
                fmt = xf.attrib.get("numFmtId", "0")
                kinds.append(format_kind(int(fmt) if fmt.isdigit() else 0, codes))
    return kinds


def string_text(node):
    """si 或 is 裡的字。注音／振假名（rPh）是輔助顯示，不算內容。"""
    out = []

    def walk(n):
        for child in n:
            if local(child.tag) == "t":
                out.append(child.text or "")
            elif local(child.tag) not in ("rPh", "phoneticPr"):
                walk(child)

    walk(node)
    return "".join(out)


def serial_text(x, date1904):
    """Excel 的日期序號 → YYYY-MM-DD（有時間就加 HH:MM）。轉不了回傳 None。"""
    if x < 0:
        return None
    days = int(x)
    secs = round((x - days) * 86400)
    if secs >= 86400:
        days, secs = days + 1, 0
    clock = f"{secs // 3600:02d}:{secs % 3600 // 60:02d}"
    clock += f":{secs % 60:02d}" if secs % 60 else ""
    if days == 0 and not date1904:
        return clock  # 只有時間
    if date1904:
        base = datetime.date(1904, 1, 1)
    else:
        base = datetime.date(1899, 12, 30)
        days += 1 if days < 60 else 0  # Excel 把 1900 年當閏年，3 月 1 日之前差一天
    try:
        day = base + datetime.timedelta(days=days)
    except OverflowError:
        return None
    return day.isoformat() + (" " + clock if secs else "")


def cell_text(c, shared, kinds, date1904):
    kind = c.attrib.get("t", "n")
    if kind == "inlineStr":
        return "".join(string_text(e) for e in c if local(e.tag) == "is")
    v = next((e.text or "" for e in c if local(e.tag) == "v"), None)
    if v is None:  # 公式沒有存算好的值：印公式本身，比留白老實
        f = next((e.text or "" for e in c if local(e.tag) == "f"), "")
        return "=" + f if f else ""
    v = v.strip()
    if kind == "s":
        return shared[int(v)] if v.isdigit() and int(v) < len(shared) else ""
    if kind == "b":
        return "TRUE" if v == "1" else "FALSE"
    if kind != "n":  # str（公式算出的字）、e（錯誤值）、d（已經是 ISO 日期）
        return v
    try:
        x = float(v)
    except ValueError:
        return v
    style = c.attrib.get("s", "")
    fmt = kinds[int(style)] if style.isdigit() and int(style) < len(kinds) else ""
    if fmt == "date":
        return serial_text(x, date1904) or v
    if fmt == "percent":
        return f"{x * 100:.15g}%"
    return v if re.fullmatch(r"-?\d+", v) else f"{x:.15G}"  # Excel 只有 15 位有效數字


def column_index(ref):
    m = re.match(r"[A-Za-z]+", ref or "")
    if not m:
        return None
    n = 0
    for ch in m.group(0).upper():
        n = n * 26 + ord(ch) - 64
    return n - 1


def sheet_rows(root, shared, kinds, date1904):
    lines = []
    for row in root.iter():
        if local(row.tag) != "row":
            continue
        cells = {}
        for c in row:
            if local(c.tag) != "c":
                continue
            at = column_index(c.attrib.get("r"))
            at = at if at is not None else (max(cells) + 1 if cells else 0)
            text = cell_text(c, shared, kinds, date1904)
            cells[at] = re.sub(r"\s*[\r\n\t]+\s*", " ", text).strip()
        filled = [i for i, text in cells.items() if text]
        if filled:
            lines.append("\t".join(cells.get(i, "") for i in range(max(filled) + 1)))
    return lines


def xlsx_lines(z, notes):
    main = main_part(z, "xl/workbook.xml")
    if not main:
        raise ValueError("找不到活頁簿，檔案可能壞了或不是 Excel 檔")
    rels = rels_of(z, main)
    by_id = {i: (kind, path) for i, kind, path in rels}
    part = {kind: path for _, kind, path in rels}
    workbook = read_xml(z, main)
    date1904 = any(
        local(e.tag) == "workbookPr" and e.attrib.get("date1904") in ("1", "true")
        for e in workbook.iter()
    )
    strings = part.get("sharedStrings", "xl/sharedStrings.xml")
    shared = []
    if has(z, strings):
        shared = [
            string_text(si) for si in read_xml(z, strings) if local(si.tag) == "si"
        ]
    kinds = cell_formats(z, part.get("styles", "xl/styles.xml"))
    sheets = [
        (e.attrib.get("name", ""), e.attrib.get("state", ""), by_id.get(rel_id(e)))
        for e in workbook.iter()
        if local(e.tag) == "sheet"
    ]
    if not any(target for _, _, target in sheets):
        files = sorted(
            (int(m.group(1)), name)
            for name in z.namelist()
            for m in [re.fullmatch(r"xl/worksheets/sheet(\d+)\.xml", name)]
            if m
        )
        names = [s[0] for s in sheets] + [f"Sheet {n}" for n, _ in files]
        sheets = [(names[i], "", ("worksheet", f[1])) for i, f in enumerate(files)]
        notes.append("找不到工作表的對應表，名稱照檔名順序配，可能配錯。")
    lines = []
    for name, state, target in sheets:
        hidden = "（隱藏）" if state in ("hidden", "veryHidden") else ""
        lines.append(f"## {name}{hidden}")
        if not target or not has(z, target[1]):
            notes.append(f"工作表「{name}」找不到內容，沒有抽。")
        elif target[0] != "worksheet":
            lines.append("（圖表工作表，沒有儲存格）")
        else:
            lines.extend(sheet_rows(read_xml(z, target[1]), shared, kinds, date1904))
        lines.append("")
    return lines
