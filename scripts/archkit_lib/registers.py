"""登記表：讀 TSV 與 Markdown 兩種格式、算哪些列還沒結、編號、寫回檔案。"""

import codecs
import datetime
import os
import re
import tempfile
from collections import defaultdict

MD_FIELD_RE = re.compile(r"^(- \*\*(.+?)\*\*\s*[：:]\s*)(.*)$")


def md_body_lines(lines):
    """略過 Markdown 的程式碼區塊（```）與 HTML 註解（<!-- -->），回傳 (行號, 內容)。"""
    in_fence, in_comment = False, False
    for n, line in enumerate(lines, 1):
        if not in_comment and line.lstrip().startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        if in_comment:
            if "-->" in line:
                in_comment = False
            continue
        if "<!--" in line:
            before, _, rest = line.partition("<!--")
            if "-->" not in rest:
                in_comment = True
            line = before
            if not line.strip():
                continue
        yield n, line


class Register:
    def __init__(self, key, spec, root):
        self.key, self.spec = key, spec
        self.path = root / spec["path"]
        self.id_re = re.compile(r"(?<![A-Za-z0-9])(?:%s)(?![A-Za-z0-9])" % spec["id"])
        self.is_md = self.path.suffix.lower() == ".md"
        self.rows, self.problems = [], []
        self.replaced = {}  # 這份表裡被別項取代的：舊編號 → 新編號，load_registers 填
        if not self.path.is_file():
            if not spec.get("optional"):  # optional 的登記表還沒建檔不算錯
                self.problems.append(f"{spec['path']}：找不到檔案")
            return
        lines = (
            self.path.read_text(encoding="utf-8-sig").replace("\r\n", "\n").split("\n")
        )
        (self._load_md if self.is_md else self._load_tsv)(lines)

    def _load_tsv(self, lines):
        header = lines[0].split("\t")
        id_col = self.spec.get("id_col", "id")
        if id_col not in header:
            self.problems.append(f"{self.spec['path']}：表頭沒有 {id_col} 欄")
            return
        for role in ("title", "to", "owner", "due", "status", "date", "recheck"):
            col = self.spec.get(role)
            if col and col not in header:
                self.problems.append(
                    f"{self.spec['path']}：設定的 {role} 欄「{col}」不在表頭裡"
                )
        for n, line in enumerate(lines[1:], 2):
            if not line.strip():
                continue
            cells = line.split("\t")
            if len(cells) != len(header):
                self.problems.append(
                    f"{self.spec['path']}:{n}：有 {len(cells)} 欄，表頭是 {len(header)} 欄"
                )
            row = dict(zip(header, cells))
            row["_id"], row["_line"] = row.get(id_col, "").strip(), n
            self.rows.append(row)

    def _load_md(self, lines):
        head = self.spec.get("heading", "### ")
        level = len(head.strip())
        start = re.compile(r"^%s(%s)\s*(.*)$" % (re.escape(head), self.spec["id"]))
        other_heading = re.compile(r"^#{1,%d}\s" % level)
        cur = None
        for n, line in md_body_lines(lines):
            m = start.match(line)
            if m:
                cur = {"_id": m.group(1), "_title": m.group(2).strip(), "_line": n}
                self.rows.append(cur)
            elif other_heading.match(line):
                cur = None
            elif cur is not None:
                f = MD_FIELD_RE.match(line)
                if f:
                    cur[f.group(2)] = f.group(3).strip()

    def val(self, row, role):
        col = self.spec.get(role)
        if role == "title" and not col:
            return row.get("_title", "")
        return (row.get(col) or "").strip() if col else ""

    def tracks_status(self):
        return bool(self.spec.get("status"))

    def status_in(self, row, role):
        status, values = self.val(row, "status"), self.spec.get(role, [])
        if self.is_md:  # md 的狀態是一句話，看開頭
            return any(status.startswith(v) for v in values)
        return status in values

    def is_closed(self, row):
        return self.status_in(row, "closed")

    def is_assumed(self, row):
        """還沒有答案，先照寫下來的假設走。算還沒結。"""
        return self.status_in(row, "assumed")

    def void_reason(self, row):
        """這一項已經不算數的原因（被取代、取消、不問了）；還算數就回傳空字串。"""
        if row["_id"] in self.replaced:
            return f"被 {self.replaced[row['_id']]} 取代"
        if self.status_in(row, "void"):
            return f"狀態是「{self.val(row, 'status')}」"
        return ""

    def open_rows(self):
        if not self.tracks_status():
            return []
        return [
            r
            for r in self.rows
            if not self.is_closed(r) and r["_id"] not in self.replaced
        ]

    def ids_in(self, text):
        return [m.group(0) for m in self.id_re.finditer(text or "")]


def load_registers(cfg, root):
    regs = {k: Register(k, spec, root) for k, spec in cfg["registers"].items()}
    for new in regs.values():  # 取代關係只寫在新的那一項，舊的不回頭改
        col = new.spec.get("replaces")
        for row in new.rows if col else []:
            for old in regs.values():
                for oid in old.ids_in(row.get(col, "")):
                    if oid != row["_id"]:
                        old.replaced[oid] = row["_id"]
    return regs


def parse_date(s):
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", s or "")
    if not m:
        return None
    try:
        return datetime.date(*map(int, m.groups()))
    except ValueError:
        return None


def overdue_rows(reg, today):
    out = []
    for r in reg.open_rows():
        d = parse_date(reg.val(r, "due"))
        if d and d < today:
            out.append((d, r))
    return sorted(out, key=lambda x: x[0])


def link_counts(cfg, regs):
    """每個 link 的「to 那邊每一項，被幾個還沒結的 from 列指到」。"""
    out = []
    for link in cfg.get("links", []):
        a, b = regs.get(link["from"]), regs.get(link["to"])
        if not a or not b:
            continue
        blocked = defaultdict(list)
        for r in a.open_rows():
            for bid in b.ids_in(r.get(link["col"], "")):
                blocked[bid].append(r["_id"])
        out.append((link, a, b, blocked))
    return out


def next_ids(reg, count):
    best, sample = 0, None
    for r in reg.rows:
        m = re.search(r"^(.*?)(\d+)$", r["_id"])
        if m and int(m.group(2)) >= best:
            best, sample = int(m.group(2)), m
    if sample:
        prefix, width = sample.group(1), len(sample.group(2))
    else:  # 空表：從 id 樣式猜，例如 Q\d{3}
        m = re.match(r"^(.*?)\\d\{(\d+)\}$", reg.spec["id"])
        if not m:
            return None
        prefix, width = m.group(1), int(m.group(2))
    return [f"{prefix}{best + i:0{width}d}" for i in range(1, count + 1)]


def read_tsv_raw(path):
    raw = path.read_bytes()
    bom = raw.startswith(codecs.BOM_UTF8)
    text = raw.decode("utf-8-sig")
    nl = "\r\n" if "\r\n" in text else "\n"
    lines = text.replace("\r\n", "\n").split("\n")
    while lines and lines[-1] == "":
        lines.pop()
    return lines, nl, bom


def write_tsv_raw(path, lines, nl, bom):
    payload = (codecs.BOM_UTF8 if bom else b"") + (nl.join(lines) + nl).encode("utf-8")
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(payload)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def tsv_register(regs, key):
    reg = regs.get(key)
    if not reg:
        raise ValueError(f"沒有叫 {key} 的登記表，有的是：{'、'.join(regs)}")
    if reg.is_md:
        raise ValueError(
            f"{reg.spec['path']} 是 Markdown 登記表，直接編輯檔案（一項一個小節）"
        )
    if reg.problems:
        raise ValueError("這份表有問題，先修好再寫：" + "；".join(reg.problems[:3]))
    if not reg.path.is_file():
        raise ValueError(f"{reg.spec['path']} 還沒建立，先跑 archkit init")
    return reg


def write_md_fields(reg, rid, values, create=False):
    """改 Markdown 登記表裡 rid 那一節的欄位，回傳 {欄: 舊值}。

    找欄位的規則跟讀的時候一樣（略過程式碼區塊與註解）。
    create 為真時，那一節沒有的欄位補在最後一個欄位後面。"""
    lines, nl, bom = read_tsv_raw(reg.path)
    head = reg.spec.get("heading", "### ")
    start = re.compile(r"^%s(%s)\s*(.*)$" % (re.escape(head), reg.spec["id"]))
    other_heading = re.compile(r"^#{1,%d}\s" % len(head.strip()))
    sections, cur = [], None  # 每一節：(標題在第幾行, {欄: (行, 前綴, 舊值, 行尾註解)})
    for n, line in md_body_lines(lines):
        m = start.match(line)
        if m:
            cur = (n - 1, {}) if m.group(1) == rid else None
            if cur is not None:
                sections.append(cur)
        elif other_heading.match(line):
            cur = None
        elif cur is not None:
            f = MD_FIELD_RE.match(line)
            if f:
                tail = lines[n - 1][len(line) :]
                cur[1][f.group(2)] = (n - 1, f.group(1), f.group(3).strip(), tail)
    if len(sections) != 1:
        raise ValueError(
            f"{reg.spec['path']} 裡 {rid} 有 {len(sections)} 節，要剛好一節才改"
        )
    heading_at, loc = sections[0]
    missing = [k for k in values if k not in loc]
    if missing and not create:
        raise ValueError(
            f"{reg.spec['path']} 的 {rid} 裡沒有「{missing[0]}」這一欄，"
            f"有的是：{'、'.join(loc) or '（沒有欄位）'}"
        )
    old = {k: "" for k in missing}
    for k, v in values.items():
        if k in loc:
            at, prefix, old[k], tail = loc[k]
            lines[at] = prefix + v + (" " + tail if tail else "")
    if missing:
        at = max((x[0] for x in loc.values()), default=heading_at)
        added = [f"- **{k}**：{values[k]}" for k in missing]
        lines[at + 1 : at + 1] = added if loc else ["", *added]
    write_tsv_raw(reg.path, lines, nl, bom)
    return old
