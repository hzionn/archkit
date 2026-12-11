#!/usr/bin/env python3
"""archkit：專案登記表的檢查與摘要，外加給 hook 用的守門。

只用標準函式庫，Python 3.9 以上。設定檔是專案根目錄的 archkit.json，
欄位說明在 docs/config.md。

    archkit lint                 檢查登記表：欄數、重複編號、指到不存在的編號、兩邊對不上的關聯
    archkit status               各登記表的數字、最卡的決策、逾期的事
    archkit open Q [--to 對象]    列出還沒結的列
    archkit next-id Q            下一個可用編號
    archkit init                 在目前資料夾放一份設定檔與空的登記表
    archkit guard                PreToolUse hook 的入口（從 stdin 讀 hook 的 JSON）
"""
import argparse
import datetime
import fnmatch
import json
import os
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

CONFIG_NAME = "archkit.json"

DEFAULT_CONFIG = {
    "state_file": "README.md",
    "meetings_dir": "meetings",
    "registers": {
        "D": {"path": "tracking/decisions.tsv", "id": "D\\d{3}", "title": "decision", "date": "date"},
        "Q": {
            "path": "tracking/questions.tsv", "id": "Q\\d{3}", "title": "question", "to": "to",
            "owner": "owner", "due": "need_by", "status": "status",
            "unasked": ["new"], "closed": ["answered", "dropped"],
        },
        "AI": {
            "path": "tracking/actions.tsv", "id": "AI-\\d{3}", "title": "action",
            "owner": "owner", "due": "due", "status": "status", "closed": ["done", "dropped"],
        },
        "KD": {
            "path": "tracking/key-decisions.md", "id": "KD-\\d{2}", "heading": "### ",
            "status": "狀態", "closed": ["已定案", "取消"],
        },
    },
    "links": [{"from": "Q", "col": "blocks", "to": "KD", "field": "關聯"}],
    "scan": ["**/*.md", "**/*.tsv"],
    "ignore": ["archived/*", ".git/*"],
    "ignore_refs": [],
    "confidential_terms": [],
    "external_tools": [
        "WebSearch", "WebFetch", "docs_search", "docs_fetch", "code_sample_search",
        "search_documentation", "read_documentation",
    ],
    "readonly": [],
}

TEMPLATES = {
    "tracking/decisions.tsv": "id\tdate\tphase\tdecision\twhy\tevidence\taffects\n",
    "tracking/questions.tsv": "id\tto\ttopic\tquestion\twhy\tblocks\towner\tneed_by\task_at\tasked\tanswer\tstatus\n",
    "tracking/actions.tsv": "id\taction\towner\tdue\tsource\tstatus\tnote\n",
    "tracking/key-decisions.md": (
        "# 關鍵決策\n\n"
        "一個小節是一個「有兩種以上走法、選了就有後果」的選擇。還沒有答案的事放 questions.tsv，不放這裡。\n\n"
        "<!-- 範例，照這個格式往下加：\n"
        "### KD-NN 一句話講選了什麼\n\n"
        "- **決策**：\n- **替代方案**：\n- **限制**：\n- **客戶要配合**：\n- **我方承諾**：\n"
        "- **狀態**：提案\n- **關聯**：（卡住它的 Q 編號）\n- **依據**：\n-->\n"
    ),
}

WRITE_TOOLS = {"Write", "Edit", "MultiEdit", "NotebookEdit"}


# ---------- 設定 ----------

def find_root(start):
    p = Path(start).resolve()
    for d in [p, *p.parents]:
        if (d / CONFIG_NAME).is_file():
            return d
    return None


def load_config(root, config_path=None):
    path = Path(config_path) if config_path else root / CONFIG_NAME
    user = json.loads(path.read_text(encoding="utf-8-sig"))
    cfg = dict(DEFAULT_CONFIG)
    cfg.update(user)  # 最上層的 key 整個換掉，不做深層合併
    return cfg


# ---------- 登記表 ----------

class Register:
    def __init__(self, key, spec, root):
        self.key, self.spec = key, spec
        self.path = root / spec["path"]
        self.id_re = re.compile(r"(?<![A-Za-z0-9])(?:%s)(?![0-9])" % spec["id"])
        self.is_md = self.path.suffix.lower() == ".md"
        self.rows, self.problems = [], []
        if not self.path.is_file():
            self.problems.append(f"{spec['path']}：找不到檔案")
            return
        lines = self.path.read_text(encoding="utf-8-sig").replace("\r\n", "\n").split("\n")
        (self._load_md if self.is_md else self._load_tsv)(lines)

    def _load_tsv(self, lines):
        header = lines[0].split("\t")
        id_col = self.spec.get("id_col", "id")
        if id_col not in header:
            self.problems.append(f"{self.spec['path']}：表頭沒有 {id_col} 欄")
            return
        for role in ("title", "to", "owner", "due", "status", "date"):
            col = self.spec.get(role)
            if col and col not in header:
                self.problems.append(f"{self.spec['path']}：設定的 {role} 欄「{col}」不在表頭裡")
        for n, line in enumerate(lines[1:], 2):
            if not line.strip():
                continue
            cells = line.split("\t")
            if len(cells) != len(header):
                self.problems.append(f"{self.spec['path']}:{n}：有 {len(cells)} 欄，表頭是 {len(header)} 欄")
            row = dict(zip(header, cells))
            row["_id"], row["_line"] = row.get(id_col, "").strip(), n
            self.rows.append(row)

    def _load_md(self, lines):
        head = self.spec.get("heading", "### ")
        level = len(head.strip())
        start = re.compile(r"^%s(%s)\s*(.*)$" % (re.escape(head), self.spec["id"]))
        other_heading = re.compile(r"^#{1,%d}\s" % level)
        field = re.compile(r"^- \*\*(.+?)\*\*\s*[：:]\s*(.*)$")
        cur = None
        for n, line in enumerate(lines, 1):
            m = start.match(line)
            if m:
                cur = {"_id": m.group(1), "_title": m.group(2).strip(), "_line": n}
                self.rows.append(cur)
            elif other_heading.match(line):
                cur = None
            elif cur is not None:
                f = field.match(line)
                if f:
                    cur[f.group(1)] = f.group(2).strip()

    def val(self, row, role):
        col = self.spec.get(role)
        if role == "title" and not col:
            return row.get("_title", "")
        return (row.get(col) or "").strip() if col else ""

    def tracks_status(self):
        return bool(self.spec.get("status"))

    def is_closed(self, row):
        status = self.val(row, "status")
        closed = self.spec.get("closed", [])
        if self.is_md:  # md 的狀態是一句話，看開頭
            return any(status.startswith(c) for c in closed)
        return status in closed

    def open_rows(self):
        if not self.tracks_status():
            return []
        return [r for r in self.rows if not self.is_closed(r)]

    def ids_in(self, text):
        return [m.group(0) for m in self.id_re.finditer(text or "")]


def load_registers(cfg, root):
    return {k: Register(k, spec, root) for k, spec in cfg["registers"].items()}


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


def scan_files(cfg, root):
    seen = set()
    for pattern in cfg["scan"]:
        for p in root.glob(pattern):
            rel = p.relative_to(root).as_posix()
            if p in seen or not p.is_file() or p.stat().st_size > 2_000_000:
                continue
            if any(fnmatch.fnmatch(rel, ig) for ig in cfg["ignore"]):
                continue
            seen.add(p)
            yield p, rel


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


# ---------- 指令 ----------

def cmd_lint(cfg, root, args):
    regs = load_registers(cfg, root)
    errs, warns = [], []
    defined = {}
    for key, reg in regs.items():
        errs += reg.problems
        ids = [r["_id"] for r in reg.rows]
        defined[key] = set(ids)
        for i, c in Counter(ids).items():
            if c > 1:
                errs.append(f"{reg.spec['path']}：{i} 出現 {c} 次")
        for r in reg.rows:
            if not re.fullmatch(reg.spec["id"], r["_id"]):
                errs.append(f"{reg.spec['path']}:{r['_line']}：編號「{r['_id']}」不符合 {reg.spec['id']}")
        nums = sorted(int(m.group(1)) for m in (re.search(r"(\d+)$", i) for i in ids) if m)
        if nums:
            missing = sorted(set(range(nums[0], nums[-1] + 1)) - set(nums))
            if missing:
                warns.append(f"{key}：編號跳號，缺 {missing[:8]}{'…' if len(missing) > 8 else ''}")
        open_rows = reg.open_rows()
        for role, label in (("owner", "負責人"), ("due", "期限")):
            if reg.spec.get(role) and open_rows:
                empty = [r["_id"] for r in open_rows if not reg.val(r, role)]
                if empty:
                    warns.append(f"{key}：{len(empty)}/{len(open_rows)} 列還沒結、也沒填{label}")
        late = overdue_rows(reg, args.today)
        if late:
            warns.append(f"{key}：{len(late)} 列逾期（最早 {late[0][0]} 的 {late[0][1]['_id']}）")

    ignore_refs = set(cfg.get("ignore_refs", []))
    dangling = defaultdict(list)
    for path, rel in scan_files(cfg, root):
        try:
            text = path.read_text(encoding="utf-8-sig")
        except (UnicodeDecodeError, OSError):
            continue
        for n, line in enumerate(text.split("\n"), 1):
            for key, reg in regs.items():
                for rid in reg.ids_in(line):
                    if rid not in defined[key] and rid not in ignore_refs:
                        dangling[rid].append(f"{rel}:{n}")
    for rid in sorted(dangling):
        where = dangling[rid]
        more = f" 等 {len(where)} 處" if len(where) > 3 else ""
        errs.append(f"{rid} 不存在，但被引用：{'、'.join(where[:3])}{more}")

    for link in cfg.get("links", []):
        a, b = regs.get(link["from"]), regs.get(link["to"])
        if not a or not b:
            errs.append(f"links 設定指到不存在的登記表：{link}")
            continue
        a2b = {r["_id"]: set(b.ids_in(r.get(link["col"], ""))) for r in a.rows}
        b2a = defaultdict(set)
        for r in b.rows:
            for aid in a.ids_in(r.get(link["field"], "")):
                b2a[aid].add(r["_id"])
        for aid in sorted(set(a2b) | set(b2a)):
            left, right = a2b.get(aid, set()), b2a.get(aid, set())
            if left != right:
                errs.append(
                    f"{aid} 兩邊對不上：{a.spec['path']} 的「{link['col']}」寫 {sorted(left) or '空'}，"
                    f"{b.spec['path']} 的「{link['field']}」提到它的是 {sorted(right) or '沒有'}"
                )

    for w in warns:
        print("提醒  " + w)
    for e in errs:
        print("錯誤  " + e)
    total = sum(len(r.rows) for r in regs.values())
    print(f"\n檢查了 {len(regs)} 份登記表、{total} 列：{len(errs)} 個錯誤、{len(warns)} 個提醒")
    return 1 if errs else 0


def cmd_status(cfg, root, args):
    regs = load_registers(cfg, root)
    print(f"# archkit status（{args.today}）\n")
    for key, reg in regs.items():
        print(f"## {key}　{reg.spec['path']}　共 {len(reg.rows)} 列")
        for p in reg.problems:
            print(f"- 讀檔有問題：{p}")
        if reg.tracks_status():
            open_rows = reg.open_rows()
            print(f"- 還沒結：{len(open_rows)}")
            if not reg.is_md:
                by = Counter(reg.val(r, "status") or "（空）" for r in reg.rows)
                print("- 狀態：" + "、".join(f"{s} {c}" for s, c in by.most_common()))
            unasked = [r for r in reg.rows if reg.val(r, "status") in reg.spec.get("unasked", [])]
            if reg.spec.get("unasked"):
                print(f"- 還沒問出去：{len(unasked)}")
            if reg.spec.get("to"):
                by_to = Counter(reg.val(r, "to") or "（沒寫對象）" for r in open_rows)
                print("- 還沒結的，依對象：" + "、".join(f"{s} {c}" for s, c in by_to.most_common()))
            for role, label in (("owner", "負責人"), ("due", "期限")):
                if reg.spec.get(role):
                    n = sum(1 for r in open_rows if not reg.val(r, role))
                    print(f"- 還沒結又沒填{label}：{n}")
                elif not reg.is_md:
                    print(f"- 這份表沒有{label}欄")
            late = overdue_rows(reg, args.today)
            if late:
                print(f"- 逾期 {len(late)} 列：")
                for d, r in late[:10]:
                    print(f"  - {r['_id']}（{d}，{reg.val(r, 'owner') or '沒有負責人'}）{reg.val(r, 'title')[:60]}")
        if reg.is_md and reg.tracks_status():
            for r in reg.rows:
                mark = "✓" if reg.is_closed(r) else " "
                print(f"  - [{mark}] {r['_id']} {reg.val(r, 'title')[:40]}｜{reg.val(r, 'status')[:50]}")
        if reg.spec.get("date") and reg.rows:
            print("- 最近 5 列：")
            for r in reg.rows[-5:]:
                print(f"  - {r['_id']}（{reg.val(r, 'date')[:10]}）{reg.val(r, 'title')[:70]}")
        print()

    for link, a, b, blocked in link_counts(cfg, regs):
        if not blocked:
            continue
        print(f"## 被最多還沒結的 {a.key} 卡住的 {b.key}")
        titles = {r["_id"]: b.val(r, "title") for r in b.rows}
        for bid, aids in sorted(blocked.items(), key=lambda kv: -len(kv[1]))[:8]:
            print(f"- {bid} {titles.get(bid, '')[:36]}：{len(aids)} 題（{' '.join(aids)}）")
        print()
    return 0


def cmd_open(cfg, root, args):
    regs = load_registers(cfg, root)
    reg = regs.get(args.register)
    if not reg:
        print(f"沒有叫 {args.register} 的登記表，有的是：{'、'.join(regs)}", file=sys.stderr)
        return 2
    rows = reg.open_rows() if reg.tracks_status() else reg.rows
    if args.to:
        rows = [r for r in rows if args.to in reg.val(r, "to")]
    links = [l for l in cfg.get("links", []) if l["from"] == args.register]
    for r in rows:
        parts = [r["_id"]]
        for role in ("to", "status", "owner", "due"):
            if reg.spec.get(role):
                parts.append(reg.val(r, role) or "-")
        for l in links:
            parts.append(r.get(l["col"], "") or "-")
        parts.append(reg.val(r, "title"))
        print("\t".join(parts))
    print(f"\n{len(rows)} 列", file=sys.stderr)
    return 0


def cmd_next_id(cfg, root, args):
    regs = load_registers(cfg, root)
    reg = regs.get(args.register)
    if not reg:
        print(f"沒有叫 {args.register} 的登記表", file=sys.stderr)
        return 2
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
            print(f"表是空的，而且從 {reg.spec['id']} 猜不出編號格式，請手動給第一個", file=sys.stderr)
            return 2
        prefix, width = m.group(1), int(m.group(2))
    for i in range(1, args.count + 1):
        print(f"{prefix}{best + i:0{width}d}")
    return 0


def cmd_init(args):
    root = Path(args.root or ".").resolve()
    made = []
    cfg_path = root / CONFIG_NAME
    if not cfg_path.exists():
        cfg_path.write_text(json.dumps(DEFAULT_CONFIG, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        made.append(CONFIG_NAME)
    for rel, body in TEMPLATES.items():
        p = root / rel
        if not p.exists():
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(body, encoding="utf-8")
            made.append(rel)
    print("建立了：" + "、".join(made) if made else "都已經有了，沒有動任何檔案")
    return 0


def cmd_guard():
    """PreToolUse hook。exit 2 會擋下這次工具呼叫，stderr 的文字會交給 Claude。"""
    try:
        data = json.load(sys.stdin)
    except ValueError:
        return 0
    tool = data.get("tool_name", "")
    inp = data.get("tool_input") or {}
    root = find_root(os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd") or ".")
    if not root:
        return 0  # 不是 archkit 專案，不管
    external = None
    try:
        cfg = load_config(root)
    except (ValueError, OSError) as e:
        cfg, external = None, f"{CONFIG_NAME} 讀不了（{e}）"

    defaults = DEFAULT_CONFIG["external_tools"]
    is_external = any(p in tool for p in (cfg or {}).get("external_tools", defaults))
    if is_external:
        if cfg is None:  # 保密這一關寧可擋錯
            print(f"archkit：{external}，修好之前不放行對外查詢。", file=sys.stderr)
            return 2
        text = json.dumps(inp, ensure_ascii=False).lower()
        hits = [t for t in cfg.get("confidential_terms", []) if t and t.lower() in text]
        if hits:
            print(
                "archkit：這次對外查詢帶了專案的保密詞（" + "、".join(hits) + "）。"
                "改用通用的技術關鍵字再查一次，不要帶客戶名、人名、案名。",
                file=sys.stderr,
            )
            return 2
        return 0

    if tool in WRITE_TOOLS and cfg:
        target = inp.get("file_path") or inp.get("notebook_path")
        if not target:
            return 0
        p = Path(target)
        p = (p if p.is_absolute() else root / p).resolve()
        try:
            rel = p.relative_to(root).as_posix()
        except ValueError:
            return 0
        hit = next((g for g in cfg.get("readonly", []) if fnmatch.fnmatch(rel, g)), None)
        if hit and p.exists():
            print(
                f"archkit：{rel} 在唯讀範圍（{hit}），已經存在的檔案不改。"
                "要改內容就開新版本或新檔；真的要動這一份，先問使用者。",
                file=sys.stderr,
            )
            return 2
    return 0


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "guard":
        try:
            return cmd_guard()
        except Exception:  # hook 自己壞掉不該卡住整個 session
            return 0

    ap = argparse.ArgumentParser(prog="archkit", description="專案登記表的檢查與摘要")
    ap.add_argument("--root", help="專案根目錄（預設從目前資料夾往上找 archkit.json）")
    ap.add_argument("--config", help="改用這份設定檔（測試用）")
    ap.add_argument("--today", type=datetime.date.fromisoformat, default=datetime.date.today(), help="把今天當成這一天")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("lint", help="檢查登記表")
    sub.add_parser("status", help="數字與卡點")
    p = sub.add_parser("open", help="列出還沒結的列")
    p.add_argument("register")
    p.add_argument("--to", help="只看對象含這個字的列")
    p = sub.add_parser("next-id", help="下一個可用編號")
    p.add_argument("register")
    p.add_argument("--count", type=int, default=1)
    sub.add_parser("init", help="放一份設定檔與空的登記表")
    args = ap.parse_args()

    if args.cmd == "init":
        return cmd_init(args)
    root = Path(args.root).resolve() if args.root else find_root(".")
    if not root or not (args.config or (root / CONFIG_NAME).is_file()):
        print(f"找不到 {CONFIG_NAME}。在專案根目錄跑 archkit init，或用 --root 指過去。", file=sys.stderr)
        return 2
    try:
        cfg = load_config(root, args.config)
    except ValueError as e:
        print(f"{CONFIG_NAME} 不是合法的 JSON：{e}", file=sys.stderr)
        return 2
    return {"lint": cmd_lint, "status": cmd_status, "open": cmd_open, "next-id": cmd_next_id}[args.cmd](cfg, root, args)


if __name__ == "__main__":
    sys.exit(main())
