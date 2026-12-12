"""archkit docs：這個專案要寫的文件，範本、原始檔、產出各在不在。"""

from pathlib import Path

from .config import party_map, party_name
from .schema import SHARING


def count_files(path):
    if path.is_file():
        return 1
    return sum(
        1 for p in path.rglob("*") if p.is_file() and not p.name.startswith((".", "~$"))
    )


def cmd_docs(cfg, root, args):
    docs = cfg.get("documents", [])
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
        mark = "→" if cfg.get("stage") and doc.get("stage") == cfg.get("stage") else " "
        print(f"{mark} " + "｜".join(bits))
    if docs and cfg.get("stage"):
        print(f"\n→ 是目前階段（{cfg['stage']}）的文件")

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
