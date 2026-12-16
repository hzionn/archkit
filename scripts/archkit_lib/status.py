"""現況：archkit status、open、next-id，以及 SessionStart hook 用的 brief。"""

import datetime
import json
import os
import sys
from collections import Counter

from .config import find_root, load_config, party_map
from .registers import link_counts, load_registers, next_ids, overdue_rows, parse_date
from .schema import CONFIG_NAME


def party_line(cfg):
    labels = {"us": "我方", "customer": "客戶"}
    bits, plain = [], []
    for pid, p in party_map(cfg).items():
        if not p["name"]:
            continue
        if pid in labels:
            bits.append(
                f"{labels[pid]} {p['name']}" + (f"（{p['role']}）" if p["role"] else "")
            )
        elif p["role"]:
            bits.append(f"{p['role']} {p['name']}")
        else:
            plain.append(p["name"])
    if plain:
        bits.append("其他 " + "、".join(plain))
    return "｜".join(bits)


def next_line(cfg, today):
    nxt = cfg["next"]
    d = parse_date(nxt["date"])
    if not d:
        return nxt["what"]
    days = (d - today).days
    when = (
        "今天"
        if days == 0
        else f"還有 {days} 天"
        if days > 0
        else f"已經過了 {-days} 天"
    )
    return f"{nxt['date']} {nxt['what']}（{when}）".replace(" （", "（")


def cmd_status(cfg, root, args):
    regs = load_registers(cfg, root)
    print(f"# archkit status（{args.today}）\n")
    print(f"- 階段：{cfg.get('stage') or '（沒填）'}")
    if next_line(cfg, args.today):
        print(f"- 下一個時間點：{next_line(cfg, args.today)}")
    if party_line(cfg):
        print(f"- {party_line(cfg)}")
    if cfg["vendors"]:
        print("- 廠商：" + "、".join(cfg["vendors"]))
    docs = cfg.get("documents", [])
    if docs:
        now = [d for d in docs if d.get("stage") == cfg.get("stage")]
        print(
            f"- 文件：登記了 {len(docs)} 份，這個階段的 {len(now)} 份（細節跑 archkit docs）"
        )
    if cfg.get("playbooks"):
        print("- playbook：" + "、".join(cfg["playbooks"]))
    print()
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
            unasked = [
                r
                for r in reg.rows
                if reg.val(r, "status") in reg.spec.get("unasked", [])
            ]
            if reg.spec.get("unasked"):
                print(f"- 還沒問出去：{len(unasked)}")
            assumed = [r["_id"] for r in open_rows if reg.is_assumed(r)]
            if reg.spec.get("assumed"):
                ids = f"（{'、'.join(assumed[:10])}）" if assumed else ""
                print(f"- 照假設先走、還沒人確認：{len(assumed)}{ids}")
            if reg.spec.get("to"):
                by_to = Counter(reg.val(r, "to") or "（沒寫對象）" for r in open_rows)
                print(
                    "- 還沒結的，依對象："
                    + "、".join(f"{s} {c}" for s, c in by_to.most_common())
                )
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
                    print(
                        f"  - {r['_id']}（{d}，{reg.val(r, 'owner') or '沒有負責人'}）{reg.val(r, 'title')[:60]}"
                    )
        if reg.is_md and reg.tracks_status():
            for r in reg.rows:
                void = reg.void_reason(r)
                mark = "✗" if void else "✓" if reg.is_closed(r) else " "
                print(
                    f"  - [{mark}] {r['_id']} {reg.val(r, 'title')[:40]}｜{void or reg.val(r, 'status')[:50]}"
                )
        if reg.spec.get("date") and reg.rows:
            print("- 最近 5 列：")
            for r in reg.rows[-5:]:
                void = f"｜{reg.void_reason(r)}" if reg.void_reason(r) else ""
                print(
                    f"  - {r['_id']}（{reg.val(r, 'date')[:10]}）{reg.val(r, 'title')[:70]}{void}"
                )
        print()

    for link, a, b, blocked in link_counts(cfg, regs):
        if not blocked:
            continue
        print(f"## 被最多還沒結的 {a.key} 卡住的 {b.key}")
        titles = {r["_id"]: b.val(r, "title") for r in b.rows}
        void = {r["_id"]: b.void_reason(r) for r in b.rows}
        for bid, aids in sorted(blocked.items(), key=lambda kv: -len(kv[1]))[:8]:
            gone = (
                f"｜已經不算數（{void[bid]}），這幾題改掛或結掉"
                if void.get(bid)
                else ""
            )
            print(
                f"- {bid} {titles.get(bid, '')[:36]}：{len(aids)} 題（{' '.join(aids)}）{gone}"
            )
        print()
    return 0


def cmd_brief():
    """SessionStart hook：一行現況。不是 archkit 專案、或任何地方出錯，就什麼都不印。"""
    cwd = None
    if not sys.stdin.isatty():
        try:
            cwd = (json.load(sys.stdin) or {}).get("cwd")
        except (ValueError, OSError, AttributeError):
            cwd = None
    root = find_root(os.environ.get("CLAUDE_PROJECT_DIR") or cwd or ".")
    if not root:
        return 0
    cfg = load_config(root)
    if cfg["_shape"][0]:
        print(
            f"archkit｜{CONFIG_NAME} 有問題，修好之前對外查詢會被擋。跑 archkit lint 看。"
        )
        return 0
    regs = load_registers(cfg, root)
    today = datetime.date.today()
    bits = [f"階段 {cfg.get('stage') or '沒填'}"]
    if next_line(cfg, today):
        bits.append(f"下一個時間點 {next_line(cfg, today)}")
    broken, notes = False, []
    for key, reg in regs.items():
        broken = broken or bool(reg.problems)
        if not reg.tracks_status():
            continue
        open_rows = reg.open_rows()
        if reg.spec.get("remind"):  # 備忘：還有效的每一則都印出來，這就是專案的記憶
            for r in open_rows:
                until = reg.val(r, "due")
                d = parse_date(until)
                tail = (
                    "（已過到期日，先確認還算不算數）"
                    if d and d < today
                    else f"（到 {until}）"
                    if until
                    else ""
                )
                notes.append(f"- {r['_id']} {reg.val(r, 'title')[:120]}{tail}")
            continue
        extra = []
        unasked = [
            r for r in open_rows if reg.val(r, "status") in reg.spec.get("unasked", [])
        ]
        if unasked:
            extra.append(f"{len(unasked)} 沒問出去")
        assumed = sum(1 for r in open_rows if reg.is_assumed(r))
        if assumed:
            extra.append(f"{assumed} 照假設先走")
        late = overdue_rows(reg, today)
        if late:
            extra.append(f"{len(late)} 逾期")
        bits.append(
            f"{key} 還沒結 {len(open_rows)}"
            + (f"（{'、'.join(extra)}）" if extra else "")
        )
    if broken:
        bits.append("登記表讀檔有問題，跑 archkit lint")
    print("archkit｜" + "｜".join(bits) + "。要看細節跑 archkit status。")
    if notes:
        print(f"這個專案目前有效的備忘（{len(notes)} 則）：")
        for line in notes[:12]:
            print(line)
        if len(notes) > 12:
            print(f"…還有 {len(notes) - 12} 則，跑 archkit open N")
    return 0


def cmd_open(cfg, root, args):
    regs = load_registers(cfg, root)
    reg = regs.get(args.register)
    if not reg:
        print(
            f"沒有叫 {args.register} 的登記表，有的是：{'、'.join(regs)}",
            file=sys.stderr,
        )
        return 2
    rows = reg.open_rows() if reg.tracks_status() else reg.rows
    if args.to:
        rows = [r for r in rows if args.to in reg.val(r, "to")]
    links = [link for link in cfg.get("links", []) if link["from"] == args.register]
    for r in rows:
        parts = [r["_id"]]
        for role in ("to", "status", "owner", "due"):
            if reg.spec.get(role):
                parts.append(reg.val(r, role) or "-")
        for link in links:
            parts.append(r.get(link["col"], "") or "-")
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
    ids = next_ids(reg, args.count)
    if ids is None:
        print(
            f"表是空的，而且從 {reg.spec['id']} 猜不出編號格式，請手動給第一個",
            file=sys.stderr,
        )
        return 2
    print("\n".join(ids))
    return 0
