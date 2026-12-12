"""archkit outbound：外寄前檢查內部用語與收件方不能看到的字眼。"""

import html
import re
import sys
import zipfile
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
    ".drawio",
    ".mmd",
    ".mermaid",
    ".yaml",
    ".yml",
}

ZIP_EXT = {".docx", ".docm", ".xlsx", ".xlsm", ".pptx", ".pptm", ".odt", ".ods", ".odp"}


def plain(xml):
    return html.unescape(re.sub(r"<[^>]+>", "", xml))


def text_parts(path):
    """回傳 [(位置, 文字)]；讀不了就回傳 None。"""
    ext = path.suffix.lower()
    try:
        if ext in TEXT_EXT:
            text = path.read_text(encoding="utf-8-sig", errors="replace")
            return [(str(n), line) for n, line in enumerate(text.split("\n"), 1)]
        if ext in ZIP_EXT:
            parts = []
            with zipfile.ZipFile(path) as z:
                for name in z.namelist():
                    if name.endswith(".xml"):
                        parts.append(
                            (
                                name,
                                plain(z.read(name).decode("utf-8", errors="replace")),
                            )
                        )
            return parts
    except (OSError, zipfile.BadZipFile):
        return None
    return None


def outbound_files(cfg, root, given):
    seen, out = set(), []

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
            add(p if p.is_absolute() else (Path.cwd() / p))
    else:
        for pattern in (cfg.get("outbound") or {}).get("paths", []):
            for p in sorted(root.glob(pattern)):
                add(p)
    return out


def doc_recipients(cfg, rel):
    """這個檔案屬於哪幾份登記過的文件（看 output 與 source），回傳它們的收件方。"""
    out = []
    for doc in cfg.get("documents", []):
        for key in ("output", "source"):
            base = (doc.get(key) or "").rstrip("/")
            if base and (rel == base or rel.startswith(base + "/")):
                out += [pid for pid in doc.get("to", []) if pid not in out]
    return out


def cmd_outbound(cfg, root, args):
    pm = party_map(cfg)
    unknown = [pid for pid in args.to if pid not in pm]
    if unknown:
        print(
            f"parties 裡沒有「{'、'.join(unknown)}」。有的是：{'、'.join(pm) or '（還沒定義）'}",
            file=sys.stderr,
        )
        return 2
    terms = [t for t in (cfg.get("outbound") or {}).get("internal_terms", []) if t]
    files = outbound_files(cfg, root, args.paths)
    if not terms and not any(pm[pid]["withhold"] for pid in args.to):
        print(
            f"{CONFIG_NAME} 的 outbound.internal_terms 是空的，沒有東西可以比對。先列出不能外流的用語。"
        )
        return 2
    hits, unread, checked_for = [], [], {}
    for p in files:
        try:
            rel = p.resolve().relative_to(root).as_posix()
        except ValueError:
            rel = str(p)
        parts = text_parts(p)
        if parts is None:
            unread.append(rel)
            continue
        # 收件方：指令給了就用指令的；沒給就看這個檔案屬於哪份文件
        wanted = [(t, "") for t in terms]
        for pid in args.to or doc_recipients(cfg, rel):
            if pid == "us" or pid not in pm:
                continue
            extra = [t for t in pm[pid]["withhold"] if t]
            checked_for[pid] = len(extra)
            wanted += [(t, f"（不給{party_name(pm, pid)}看）") for t in extra]
        for where, text in parts:
            low = text.lower()
            for t, note in wanted:
                i = low.find(t.lower())
                if i >= 0:
                    snippet = (
                        text[max(0, i - 15) : i + len(t) + 15]
                        .replace("\n", " ")
                        .strip()
                    )
                    hits.append(f"{rel}:{where}：「{t}」{note}…{snippet}…")
    for h in hits:
        print("命中  " + h)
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
