"""寫登記表：archkit add、archkit set。"""

import re
import sys

from .registers import (
    load_registers,
    next_ids,
    read_tsv_raw,
    tsv_register,
    write_tsv_raw,
)


def parse_assignments(pairs, header, id_col):
    out = {}
    for pair in pairs:
        if "=" not in pair:
            raise ValueError(f"「{pair}」要寫成 欄=值")
        k, v = pair.split("=", 1)
        if k == id_col:
            raise ValueError("編號不能改；加列時編號自動給")
        if k not in header:
            raise ValueError(f"沒有「{k}」這一欄，有的是：{'、'.join(header)}")
        out[k] = re.sub(r"\s*[\r\n]+\s*", " / ", v).replace("\t", " ").strip()
    return out


def cmd_add(cfg, root, args):
    regs = load_registers(cfg, root)
    try:
        reg = tsv_register(regs, args.register)
        lines, nl, bom = read_tsv_raw(reg.path)
        header = lines[0].split("\t")
        id_col = reg.spec.get("id_col", "id")
        values = parse_assignments(args.pairs, header, id_col)
    except ValueError as e:
        print(str(e), file=sys.stderr)
        return 2
    ids = next_ids(reg, 1)
    if ids is None:
        print(f"從 {reg.spec['id']} 猜不出編號格式，第一列請手動寫", file=sys.stderr)
        return 2
    values[id_col] = ids[0]
    status_col, date_col = reg.spec.get("status"), reg.spec.get("date")
    first = reg.spec.get("default_status") or (reg.spec.get("unasked") or [""])[0]
    if status_col and status_col not in values and first:
        values[status_col] = first
    if date_col and date_col in header and date_col not in values:
        values[date_col] = str(args.today)
    lines.append("\t".join(values.get(h, "") for h in header))
    write_tsv_raw(reg.path, lines, nl, bom)
    print(ids[0])
    return 0


def cmd_set(cfg, root, args):
    regs = load_registers(cfg, root)
    key = next(
        (k for k, r in regs.items() if re.fullmatch(r.spec["id"], args.id)), None
    )
    try:
        if not key:
            raise ValueError(f"{args.id} 不像任何一份登記表的編號")
        reg = tsv_register(regs, key)
        lines, nl, bom = read_tsv_raw(reg.path)
        header = lines[0].split("\t")
        id_col = reg.spec.get("id_col", "id")
        values = parse_assignments(args.pairs, header, id_col)
        if not values:
            raise ValueError("沒有給要改的欄位")
    except ValueError as e:
        print(str(e), file=sys.stderr)
        return 2
    idx = header.index(id_col)
    hits = [
        i
        for i, line in enumerate(lines[1:], 1)
        if line.split("\t")[idx : idx + 1] == [args.id]
    ]
    if len(hits) != 1:
        print(
            f"{reg.spec['path']} 裡 {args.id} 有 {len(hits)} 列，要剛好一列才改",
            file=sys.stderr,
        )
        return 2
    cells = lines[hits[0]].split("\t")
    cells += [""] * (len(header) - len(cells))
    for k, v in values.items():
        i = header.index(k)
        print(f"{args.id} {k}：{cells[i] or '（空）'} → {v or '（空）'}")
        cells[i] = v
    lines[hits[0]] = "\t".join(cells)
    write_tsv_raw(reg.path, lines, nl, bom)
    return 0
