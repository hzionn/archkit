"""一項變了之後告訴人下游是誰：archkit refs、add 與 set 寫完之後的提示、lint 的提醒。"""

import sys

from .registers import link_counts, load_registers
from .trace import citations, find, live_files, refs_lines, state_line


def cmd_refs(cfg, root, args):
    regs = load_registers(cfg, root)
    cites = citations(regs, live_files(cfg, root, regs))
    rc = 0
    for rid in args.ids:
        reg, row = find(regs, rid)
        if not row:
            print(f"{rid} 不在任何一份登記表裡", file=sys.stderr)
            rc = 2
            continue
        print(state_line(reg, row))
        lines = refs_lines(regs, cites, rid)
        print("\n".join(lines) if lines else "  沒有文件、圖或還沒結的登記表列引用它")
    return rc


def snapshot(regs):
    return {
        r["_id"]: (reg.void_reason(r), reg.is_assumed(r))
        for reg in regs.values()
        for r in reg.rows
    }


def announce(cfg, root, before):
    """add、set 寫完之後：這次讓哪些項目不算數了、哪些假設有了答案，下游是誰。"""
    regs = load_registers(cfg, root)
    after = snapshot(regs)
    gone = [i for i, (v, _) in after.items() if v and not before.get(i, ("",))[0]]
    settled = [
        i
        for i, (v, a) in after.items()
        if not v and not a and before.get(i, ("", False))[1]
    ]
    if not gone and not settled:
        return
    cites = citations(regs, live_files(cfg, root, regs))
    for rid in gone + settled:
        reg, row = find(regs, rid)
        lines = refs_lines(regs, cites, rid)
        head = (
            f"{rid} 不算數了（{reg.void_reason(row)}）"
            if rid in gone
            else f"{rid} 原本照假設走，現在不是假設了"
        )
        if lines:
            print(f"下游  {head}。還引用它的，對一次：")
            print("\n".join(lines))
        else:
            print(f"下游  {head}。沒有文件、圖或還沒結的列引用它。")


def lint_downstream(cfg, root, regs):
    """提醒：下游還引用著不算數的項目；還沒結的列掛在不算數的項目上；標成照假設走卻沒寫假設的內容。"""
    warns = []
    cites = citations(regs, live_files(cfg, root, regs))
    for link, a, b, blocked in link_counts(cfg, regs):
        for row in b.rows:
            why, held = b.void_reason(row), blocked.get(row["_id"])
            if why and held:
                warns.append(
                    f"{'、'.join(held)} 的「{link['col']}」還掛著已經不算數的 {row['_id']}（{why}）：改掛到新的那一項，或結掉"
                )
    for rid in sorted(cites):
        reg, row = find(regs, rid)
        why = reg.void_reason(row)
        if why:
            where = [f"{'、'.join(labels)}｜{w}" for w, labels, _ in cites[rid]]
            more = f" 等 {len(where)} 處" if len(where) > 3 else ""
            warns.append(
                f"{rid} 已經不算數（{why}），還被引用：{'、'.join(where[:3])}{more}"
            )
    for key, reg in regs.items():
        if not reg.spec.get("answer"):
            continue
        bare = [
            r["_id"]
            for r in reg.rows
            if reg.is_assumed(r) and not reg.val(r, "answer") and not reg.void_reason(r)
        ]
        if bare:
            warns.append(
                f"{key}：{len(bare)} 列標成照假設先走，卻沒寫假設的內容"
                f"（{'、'.join(bare[:5])}）。寫在「{reg.spec['answer']}」欄"
            )
    return warns
