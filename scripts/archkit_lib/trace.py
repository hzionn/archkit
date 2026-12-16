"""下游是誰：哪些檔案算下游、裡面引用了哪些編號、每個編號現在還算不算數。

只算不印。archkit docs <id> 與 downstream 模組（refs、lint、寫完之後的提示）共用。"""

import zipfile
import zlib
from xml.etree.ElementTree import ParseError

from .config import matches
from .extract import READERS, extract_file
from .outbound import TEXT_EXT
from .registers import parse_date

READABLE = TEXT_EXT | set(READERS) | {".drawio"}
MAX_BYTES = 20_000_000
UNREADABLE = (
    OSError,
    zipfile.BadZipFile,
    ParseError,
    ValueError,
    zlib.error,
    RuntimeError,
    NotImplementedError,
)
# archkit docs <id> 照這個順序印
GROUPS = [
    ("void", "要改：引用的項目已經不算數"),
    ("answered", "可以補了：引用的問題已經有答案"),
    ("assumed", "照假設寫的：對方還沒確認"),
    ("waiting", "還在等"),
    ("stale", "要重查：引用的事實過了效期"),
]


def doc_base(root, doc):
    """這份文件要看哪裡：有原始檔看原始檔，沒有才看產出。"""
    for key in ("source", "output"):
        rel = (doc.get(key) or "").strip()
        if rel and (root / rel).exists():
            return rel
    return ""


def live_files(cfg, root, regs):
    """還會再改的下游：登記的文件、圖的工作檔、現況檔。回傳 {相對路徑: (路徑, [屬於誰])}。

    唯讀範圍與 ignore 裡的是留底，登記表自己是上游，都不算。"""
    upstream = {reg.path for reg in regs.values()}
    skip = list(cfg.get("readonly", [])) + list(cfg.get("ignore", []))
    out = {}

    def take(rel, label, but=""):
        if not (rel or "").strip(" ./"):  # 沒填或填成專案根目錄：不把整個專案當下游
            return
        base = root / rel
        paths = [base] if base.is_file() else sorted(base.rglob("*"))
        for p in paths:
            try:
                r = p.resolve().relative_to(root).as_posix()
            except ValueError:
                continue
            if not p.is_file() or p.name.startswith((".", "~$")) or p in upstream:
                continue
            if p.suffix.lower() not in READABLE or p.stat().st_size > MAX_BYTES:
                continue
            if matches(r, skip) or (but and r.startswith(but + "/")):
                continue
            labels = out.setdefault(r, (p, []))[1]
            if label not in labels:
                labels.append(label)

    for doc in cfg.get("documents", []):
        rel = doc_base(root, doc)
        if rel:
            take(rel, doc.get("id") or doc.get("name") or "?")
    diagrams = cfg["diagrams"]
    take(diagrams["dir"], "圖", but=diagrams["snapshots"].strip("/"))
    take(cfg["state_file"], "現況檔")
    return out


def citations(regs, files):
    """{編號: [(位置, [屬於誰])]}。只算登記表裡真的有的編號；Office 與 drawio 先抽成文字，位置只到檔案。"""
    known = {r["_id"] for reg in regs.values() for r in reg.rows}
    out = {}
    for rel, (path, labels) in sorted(files.items()):
        try:
            text = extract_file(path, []) or ""
        except UNREADABLE:
            continue
        texty = path.suffix.lower() in TEXT_EXT
        seen = set()
        for n, line in enumerate(text.split("\n"), 1):
            for reg in regs.values():
                for rid in reg.ids_in(line):
                    where = f"{rel}:{n}" if texty else rel
                    if rid in known and (rid, where) not in seen:
                        seen.add((rid, where))
                        out.setdefault(rid, []).append((where, labels))
    return out


def find(regs, rid):
    for reg in regs.values():
        for row in reg.rows:
            if row["_id"] == rid:
                return reg, row
    return None, None


def clip(text, n=60):
    return text if len(text) <= n else text[:n] + "…"


def kind_of(reg, row, today, max_age):
    """文件引用這一項時，這一項現在的狀況要不要跟：(哪一堆, 說明)；不用跟就是 (None, "")。"""
    why = reg.void_reason(row)
    if why:
        return "void", why
    if reg.spec.get("recheck"):
        d = parse_date(reg.val(row, "recheck"))
        if not d:
            return "stale", "沒有查證日期"
        if (today - d).days > max_age:
            return "stale", f"{d} 查的，超過 {max_age} 天"
        return None, ""
    if not reg.tracks_status() or reg.spec.get("remind"):
        return None, ""
    status = reg.val(row, "status") or "沒填狀態"
    if reg.is_closed(row):
        asks = reg.spec.get("answer") or reg.spec.get("unasked")
        return (
            ("answered", clip(reg.val(row, "answer")) or status) if asks else (None, "")
        )
    if reg.is_assumed(row):
        return "assumed", "假設：" + (
            clip(reg.val(row, "answer")) or "（沒寫假設的內容）"
        )
    bits = [status]
    if reg.val(row, "to"):
        bits.append("問 " + reg.val(row, "to"))
    if reg.val(row, "due"):
        bits.append("期限 " + reg.val(row, "due"))
    return "waiting", "｜".join(bits)


def worklist(cfg, root, regs, doc, today):
    """一份文件下一輪要做什麼：它引用的每個編號現在還算不算數。

    回傳 (看了幾個檔, 引用了幾個編號, {堆: [(編號, 標題, 說明, [位置])]},
    [(登記表, 引用到哪一筆, [之後沒被引用的列])])。"""
    label = doc.get("id") or doc.get("name") or "?"
    files = {r: v for r, v in live_files(cfg, root, regs).items() if label in v[1]}
    cites = citations(regs, files)
    groups = {}
    for rid in sorted(cites):
        reg, row = find(regs, rid)
        kind, why = kind_of(reg, row, today, cfg["facts"]["max_age_days"])
        if kind:
            where = [w for w, _ in cites[rid]]
            groups.setdefault(kind, []).append(
                (rid, clip(reg.val(row, "title"), 40), why, where)
            )
    basis = []
    for (
        reg
    ) in regs.values():  # 沒有狀態、照日期往下記的表（決策紀錄）：引用到哪一筆為止
        if reg.tracks_status() or reg.spec.get("recheck") or not reg.spec.get("date"):
            continue
        alive = [r for r in reg.rows if not reg.void_reason(r)]
        last = max((i for i, r in enumerate(alive) if r["_id"] in cites), default=-1)
        later = [r for r in alive[last + 1 :] if r["_id"] not in cites]
        if alive:
            basis.append((reg, alive[last]["_id"] if last >= 0 else "", later))
    return len(files), len(cites), groups, basis


def refs_lines(regs, cites, rid):
    """誰還引用著 rid：下游的文件與圖，加上其他還沒結的登記表列。"""
    reg, row = find(regs, rid)
    lines = [
        f"  - {'、'.join(labels)}｜{where}" for where, labels in cites.get(rid, [])
    ]
    for other in regs.values():
        for r in other.rows:
            if r is row or other.void_reason(r):
                continue
            if other.tracks_status() and other.is_closed(r):
                continue
            cells = " ".join(
                v for k, v in r.items() if isinstance(v, str) and not k.startswith("_")
            )
            if rid in reg.ids_in(cells) and reg.replaced.get(rid) != r["_id"]:
                lines.append(
                    f"  - 登記表｜{r['_id']} {clip(other.val(r, 'title'), 40)}"
                )
    return lines


def state_line(reg, row):
    state = reg.void_reason(row)
    if not state and reg.tracks_status():
        state = reg.val(row, "status") or "沒填狀態"
        if reg.is_assumed(row):
            state += (
                "（照假設先走："
                + (clip(reg.val(row, "answer")) or "沒寫假設的內容")
                + "）"
            )
    return f"{row['_id']} {clip(reg.val(row, 'title'), 50)}" + (
        f"｜{state}" if state else ""
    )
