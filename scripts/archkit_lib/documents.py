"""archkit docs：這個專案要寫的文件，範本、原始檔、產出各在不在；給代號就列那一份下一輪要做什麼。"""

import sys
from pathlib import Path

from .config import party_map, party_name
from .registers import load_registers
from .schema import SHARING
from .trace import GROUPS, clip, doc_base, worklist


def count_files(path):
    if path.is_file():
        return 1
    return sum(
        1 for p in path.rglob("*") if p.is_file() and not p.name.startswith((".", "~$"))
    )


def show_worklist(cfg, root, regs, doc, today):
    """這份文件引用的編號，現在各是什麼狀況。文件是一輪一輪寫的，這張單子就是下一輪的起點。"""
    base = doc_base(root, doc)
    state = " ".join(x for x in (doc.get("version"), doc.get("status")) if x)
    print("｜".join(x for x in (doc.get("id"), doc.get("name"), state) if x))
    if not base:
        print("還沒有可以看的檔案：原始檔與產出都還不存在。")
        return
    n_files, n_cites, groups, basis = worklist(cfg, root, regs, doc, today)
    print(f"看了 {base}（{n_files} 個檔），引用了 {n_cites} 個編號。")
    if not n_cites:
        print(
            "這份文件沒有引用任何編號，對不回登記表。每一段依據哪個決策、在等哪一題，"
            "把編號寫進原始檔（不想出現在產出裡就寫成註解）。"
        )
    for kind, title in GROUPS:
        if groups.get(kind):
            print(f"\n{title}")
        for rid, name, why, where in groups.get(kind, []):
            more = f" 等 {len(where)} 處" if len(where) > 3 else ""
            print(f"  - {rid} {name}｜{why}：{'、'.join(where[:3])}{more}")
    for reg, last, later in basis:
        if not later:
            continue
        upto = f"引用到 {last} 為止" if last else f"沒有引用任何一筆還算數的 {reg.key}"
        print(f"\n{upto}。之後還有 {len(later)} 筆沒被引用，跟這份有沒有關自己判斷：")
        for r in later[-8:]:
            print(
                f"  - {r['_id']}（{reg.val(r, 'date')[:10]}）{clip(reg.val(r, 'title'))}"
            )
    if groups.get("unplaced"):
        files = sorted(
            {w.rpartition(":")[0] or w for *_, ws in groups["unplaced"] for w in ws}
        )
        print(
            f"\n分不出寫在哪一節（檔案裡沒有標題）：{'、'.join(files)}。"
            "上面「還在等」「照假設寫的」有沒有放對地方，這幾個檔自己讀過。"
        )
    if n_cites and not groups:
        print("\n引用的編號都還算數，沒有要跟的。")


def cmd_docs(cfg, root, args):
    docs = cfg.get("documents", [])
    regs = load_registers(cfg, root)
    if getattr(args, "id", None):
        doc = next((d for d in docs if d.get("id") == args.id), None)
        if not doc:
            have = "、".join(d.get("id", "?") for d in docs) or "（還沒登記）"
            print(f"documents 裡沒有「{args.id}」，有的是：{have}", file=sys.stderr)
            return 2
        show_worklist(cfg, root, regs, doc, args.today)
        return 0
    tdir = cfg.get("templates_dir", "templates")
    if not docs:
        print("archkit.json 的 documents 是空的：還沒登記這個專案要寫哪些文件。")
    used = set()
    order = {s: i for i, s in enumerate(cfg["stages"])}
    for doc in sorted(docs, key=lambda d: order.get(d.get("stage"), 99)):
        bits = [
            doc.get("id", "?"),
            doc.get("name", "?"),
            doc.get("stage") or "階段沒填",
            SHARING.get(doc.get("sharing"), "對外或內部沒填"),
            " ".join(x for x in (doc.get("version"), doc.get("status")) if x)
            or "狀態沒填",
            "給 " + "、".join(doc["readers"]) if doc.get("readers") else "讀者沒填",
        ]
        if doc.get("to"):
            pm = party_map(cfg)
            bits.append("收件 " + "、".join(party_name(pm, pid) for pid in doc["to"]))
        tpl = doc.get("template")
        if tpl:
            used.add(Path(tpl).as_posix())
            bits.append(f"範本 {tpl}（{'有' if (root / tpl).exists() else '還沒放'}）")
        else:
            bits.append("範本 沒指定")
        src = doc.get("source")
        if src:
            bits.append(
                f"原始檔 {src}（{'有' if (root / src).exists() else '還沒有'}）"
            )
        out = doc.get("output")
        if out:
            n = count_files(root / out) if (root / out).exists() else 0
            bits.append(f"產出 {out}（{n} 個檔）")
        if doc.get("build"):
            bits.append(f"建置 {doc['build']}")
        groups = worklist(cfg, root, regs, doc, args.today)[2] if src or out else {}
        follow = [
            f"{title.split('：')[0]} {len(groups[kind])}"
            for kind, title in GROUPS
            if groups.get(kind)
        ]
        if follow:
            bits.append("要跟的：" + "、".join(follow))
        mark = "→" if cfg.get("stage") and doc.get("stage") == cfg.get("stage") else " "
        print(f"{mark} " + "｜".join(bits))
    if docs and cfg.get("stage"):
        print(f"\n→ 是目前階段（{cfg['stage']}）的文件")
    if docs:
        print("某一份下一輪要做什麼：archkit docs <代號>")

    troot = root / tdir
    files = (
        sorted(
            p.relative_to(root).as_posix()
            for p in troot.rglob("*")
            if p.is_file() and not p.name.startswith((".", "~$"))
        )
        if troot.is_dir()
        else []
    )
    loose = [f for f in files if f not in used]
    print()
    if not files:
        print(
            f"{tdir}/ 是空的。archkit 不附文件範本：把公司的範本放進 {tdir}/，再寫進 documents 的 template。"
        )
    elif loose:
        print(f"{tdir}/ 裡還沒對到任何文件的範本：")
        for f in loose:
            print(f"  - {f}")
    return 0
