"""archkit outbound：外寄前檢查內部用語、收件方保密字眼，以及 Office 檔案衛生。"""

import base64
import html
import re
import sys
import urllib.parse
import zipfile
import zlib
from pathlib import Path

from .config import party_map, party_name
from .schema import CONFIG_NAME

TEXT_EXT = {
    ".md",
    ".txt",
    ".tsv",
    ".csv",
    ".json",
    ".html",
    ".htm",
    ".xml",
    ".svg",
    ".mmd",
    ".mermaid",
    ".yaml",
    ".yml",
}

ZIP_EXT = {".docx", ".docm", ".xlsx", ".xlsm", ".pptx", ".pptm", ".odt", ".ods", ".odp"}

ATTR_RE = re.compile(
    r"""\b(?:[A-Za-z0-9_-]+:)?(?:name|target|author|creator|lastModifiedBy|title|subject|description|value)\s*=\s*(?:"([^"]+)"|'([^']+)')""",
    re.I,
)
DIAGRAM_RE = re.compile(r"<diagram\b[^>]*>(.*?)</diagram>", re.S | re.I)
MAX_HITS_PER_PART = 10


def plain(xml):
    return html.unescape(re.sub(r"<[^>]+>", "", xml))


def attr_text(xml):
    vals = [html.unescape(a or b) for a, b in ATTR_RE.findall(xml)]
    return " ".join(plain(v) for v in vals if v)


def read_drawio(path):
    """讀取 .drawio（支援壓縮與未壓縮 XML）。解壓失敗回傳 None 交給人工檢查。"""
    text = path.read_text(encoding="utf-8-sig", errors="replace")
    parts = [(str(n), line) for n, line in enumerate(text.split("\n"), 1)]
    for idx, body in enumerate(DIAGRAM_RE.findall(text), 1):
        raw = body.strip()
        if not raw:
            continue
        if raw.startswith("<"):
            xml = raw
        else:
            try:
                inflated = zlib.decompress(base64.b64decode(raw), -15)
                xml = urllib.parse.unquote(inflated.decode("utf-8", errors="replace"))
            except (ValueError, zlib.error):
                return None
        combined = " ".join(x for x in (plain(xml), attr_text(xml)) if x)
        if combined:
            parts.append((f"diagram#{idx}", combined))
    return parts


def tag_text(xml, tag):
    m = re.search(rf"<{tag}\b[^>]*>(.*?)</{tag}>", xml, re.S)
    return html.unescape(m.group(1).strip()) if m else ""


def read_office(path):
    """讀取 Office/ODF 壓縮包文字、屬性與衛生提醒（追蹤修訂、註解、作者屬性）。"""
    parts, notices = [], []
    has_track, has_comments, meta = False, False, []
    with zipfile.ZipFile(path) as z:
        for name in z.namelist():
            if not name.endswith((".xml", ".rels")):
                continue
            xml = z.read(name).decode("utf-8", errors="replace")
            combined = "\n".join(x for x in (plain(xml), attr_text(xml)) if x)
            if combined:
                parts.append((name, combined))
            if name.startswith("word/") and re.search(r"<w:(?:ins|del)\b", xml):
                has_track = True
            if "comment" in name.lower() and re.search(
                r"<(?:w:comment|comment|p:cm)\b", xml
            ):
                has_comments = True
            if name == "docProps/core.xml":
                for tag, label in (
                    ("dc:creator", "作者"),
                    ("cp:lastModifiedBy", "最後修改"),
                ):
                    v = tag_text(xml, tag)
                    if v:
                        meta.append(f"{label}：{v}")
            elif name == "docProps/app.xml":
                v = tag_text(xml, "Company")
                if v:
                    meta.append(f"公司：{v}")
    if has_track:
        notices.append("含未接受的追蹤修訂")
    if has_comments:
        notices.append("含殘留註解")
    if meta:
        notices.append("檔案屬性（" + "、".join(meta) + "）")
    return parts, notices


def text_parts(path):
    """回傳 ([(位置, 文字)], [衛生提醒])；讀不了就回傳 (None, [])。"""
    ext = path.suffix.lower()
    try:
        if ext == ".drawio":
            return read_drawio(path), []
        if ext in TEXT_EXT:
            text = path.read_text(encoding="utf-8-sig", errors="replace")
            return [(str(n), line) for n, line in enumerate(text.split("\n"), 1)], []
        if ext in ZIP_EXT:
            return read_office(path)
    except (OSError, zipfile.BadZipFile):
        return None, []
    return None, []


def outbound_files(cfg, root, given):
    seen, out, missing = set(), [], []

    def add(p):
        if p.is_dir():
            for q in sorted(p.rglob("*")):
                add(q)
        elif p.is_file() and p not in seen and not p.name.startswith((".", "~$")):
            seen.add(p)
            out.append(p)

    if given:
        for g in given:
            p = Path(g)
            target = p if p.is_absolute() else (Path.cwd() / p)
            if not target.exists():
                missing.append(g)
            else:
                add(target)
    else:
        for pattern in (cfg.get("outbound") or {}).get("paths", []):
            for p in sorted(root.glob(pattern)):
                add(p)
    return out, missing


def norm_rel(raw):
    text = (raw or "").strip()
    if not text:
        return ""
    p = Path(text).as_posix().rstrip("/")
    return "" if p == "." else p


def doc_recipients(cfg, rel):
    """這個檔案屬於哪幾份登記過的文件（看 output 與 source），回傳它們的收件方。"""
    out = []
    for doc in cfg.get("documents", []):
        for key in ("output", "source"):
            base = norm_rel(doc.get(key))
            if base and (rel == base or rel.startswith(base + "/")):
                out += [pid for pid in doc.get("to", []) if pid not in out]
    return out


def find_hits(rel, where, text, wanted):
    low, found = text.lower(), []
    for t, note in wanted:
        needle = t.lower()
        pos, count = 0, 0
        while True:
            i = low.find(needle, pos)
            if i < 0:
                break
            count += 1
            if count <= MAX_HITS_PER_PART:
                snippet = (
                    text[max(0, i - 15) : i + len(t) + 15].replace("\n", " ").strip()
                )
                found.append(f"{rel}:{where}：「{t}」{note}…{snippet}…")
            pos = i + len(needle)
        if count > MAX_HITS_PER_PART:
            found.append(
                f"{rel}:{where}：「{t}」{note}（同處共 {count} 次，僅列前 {MAX_HITS_PER_PART} 次）"
            )
    return found


def cmd_outbound(cfg, root, args):
    pm = party_map(cfg)
    unknown = [pid for pid in args.to if pid not in pm]
    if unknown:
        print(
            f"parties 裡沒有「{'、'.join(unknown)}」。有的是：{'、'.join(pm) or '（還沒定義）'}",
            file=sys.stderr,
        )
        return 2
    files, missing = outbound_files(cfg, root, args.paths)
    if missing:
        print(f"找不到要檢查的路徑：{'、'.join(missing)}", file=sys.stderr)
        return 2
    terms = [t for t in (cfg.get("outbound") or {}).get("internal_terms", []) if t]
    hits, unread, notices, checked_for = [], [], [], {}
    any_party_terms = any(pm[pid]["withhold"] for pid in args.to)
    for p in files:
        try:
            rel = p.resolve().relative_to(root).as_posix()
        except ValueError:
            rel = str(p)
        parts, file_notices = text_parts(p)
        if parts is None:
            unread.append(rel)
            continue
        for n in file_notices:
            notices.append(f"{rel}：{n}")
        wanted = [(t, "") for t in terms]
        for pid in args.to or doc_recipients(cfg, rel):
            if pid == "us" or pid not in pm:
                continue
            extra = [t for t in pm[pid]["withhold"] if t]
            checked_for[pid] = len(extra)
            if extra:
                any_party_terms = True
            wanted += [(t, f"（不給{party_name(pm, pid)}看）") for t in extra]
        for where, text in parts:
            hits.extend(find_hits(rel, where, text, wanted))
    if not terms and not any_party_terms:
        print(
            f"{CONFIG_NAME} 的 outbound.internal_terms 是空的，沒有東西可以比對。先列出不能外流的用語。"
        )
        return 2
    for h in hits:
        print("命中  " + h)
    for n in notices:
        print("注意  " + n)
    if unread:
        print("沒辦法檢查、要自己打開看的檔案（PDF、圖片、舊格式）：")
        for u in unread:
            print(f"  - {u}")
    print(
        f"\n檢查了 {len(files) - len(unread)} 個檔案、{len(terms)} 個內部用語：{len(hits)} 處命中，{len(unread)} 個檔案沒辦法檢查"
    )
    if checked_for:
        print(
            "依收件方加查："
            + "、".join(
                f"{party_name(pm, pid)}（{n} 個字眼）" for pid, n in checked_for.items()
            )
        )
    elif len([pid for pid in pm if pid != "us"]) > 1:
        print(
            "沒有指定收件方，只查了共通的內部用語。要照收件方查，加 --to <代號>，或在 documents 寫 to。"
        )
    return 1 if hits else 0
