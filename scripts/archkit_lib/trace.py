"""下游是誰：哪些檔案算下游、裡面引用了哪些編號、每個編號現在還算不算數。

只算不印。archkit docs <id> 與 downstream 模組（refs、lint、寫完之後的提示）共用。"""

import re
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
    ("misplaced", "放錯地方：還沒定的寫在正文，或照假設寫的不在前提假設"),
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


HEADING_RE = re.compile(r"^(#{1,6})\s+(.*)")


def placed_lines(text, writing):
    """(行號, 內容, 落在哪)：assumptions（前提假設那一節）、pending（待定事項那一節）、body（其他）。

    看這一行上面的各層標題，名稱照 writing 的設定比對。整份沒有標題就分不出來，落點是 None。"""
    names = {
        "assumptions": writing.get("assumption_headings", []),
        "pending": writing.get("pending_headings", []),
    }
    lines = text.split("\n")
    fenced, has_headings = False, False
    for line in lines:  # 程式碼區塊裡的 # 不是標題
        fenced ^= line.lstrip().startswith("```")
        has_headings = has_headings or (not fenced and bool(HEADING_RE.match(line)))
    path, fenced = [], False
    for n, line in enumerate(lines, 1):
        fenced ^= line.lstrip().startswith("```")
        m = None if fenced else HEADING_RE.match(line)
        if m:
            path = [(lv, t) for lv, t in path if lv < len(m.group(1))]
            path.append((len(m.group(1)), m.group(2)))
        place = "body" if has_headings else None
        for kind, words in names.items():
            if any(w and w in t for _, t in path for w in words):
                place = kind
                break
        yield n, line, place


def citations(regs, files, writing=None):
    """{編號: [(位置, [屬於誰], 落在哪)]}。只算登記表裡真的有的編號；Office 與 drawio 先抽成文字，位置只到檔案。"""
    known = {r["_id"] for reg in regs.values() for r in reg.rows}
    out = {}
    for rel, (path, labels) in sorted(files.items()):
        try:
            text = extract_file(path, []) or ""
        except UNREADABLE:
            continue
        texty = path.suffix.lower() in TEXT_EXT
        seen = set()
        for n, line, place in placed_lines(text, writing or {}):
            for reg in regs.values():
                for rid in reg.ids_in(line):
                    where = f"{rel}:{n}" if texty else rel
                    if rid in known and (rid, where, place) not in seen:
                        seen.add((rid, where, place))
                        out.setdefault(rid, []).append((where, labels, place))
    return out


def misplaced(kind, cites):
    """定了才進正文：還沒定的項目寫在正文、照假設寫的不在前提假設，回傳 (哪裡不對, [位置])。"""
    placed = [(w, place) for w, _, place in cites if place]
    if kind == "waiting":
        body = [w for w, place in placed if place == "body"]
        return ("還沒定，卻寫在正文", body) if body else None
    if kind == "assumed" and placed:
        if not any(place == "assumptions" for _, place in placed):
            return "照假設寫的，卻沒列在前提假設", [w for w, _ in placed]
    return None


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
        if reg.tracks_status() and not reg.is_closed(row):
            v = reg.val(row, "status")
            return "waiting", f"判定「{v}」設定不認得" if v else "還沒有查證的判定"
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
    cites = citations(regs, files, cfg["writing"])
    groups = {}
    for rid in sorted(cites):
        reg, row = find(regs, rid)
        kind, why = kind_of(reg, row, today, cfg["facts"]["max_age_days"])
        if not kind:
            continue
        title, where = clip(reg.val(row, "title"), 40), [w for w, _, _ in cites[rid]]
        wrong = misplaced(kind, cites[rid])
        if wrong:
            groups.setdefault("misplaced", []).append(
                (rid, title, f"{why}｜{wrong[0]}", wrong[1])
            )
        else:
            groups.setdefault(kind, []).append((rid, title, why, where))
        blind = [w for w, _, place in cites[rid] if not place]
        if blind and kind in ("waiting", "assumed"):
            groups.setdefault("unplaced", []).append((rid, title, why, blind))
    basis = []
    # 沒有狀態、照日期往下記的表（決策紀錄）：引用到哪一筆為止
    for reg in regs.values():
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
        f"  - {'、'.join(labels)}｜{where}" for where, labels, _ in cites.get(rid, [])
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
