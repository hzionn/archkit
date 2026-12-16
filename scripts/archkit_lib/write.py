"""寫登記表：archkit add、archkit set（日期與狀態的防呆、Markdown 欄位、關聯兩邊同步）。"""

import re
import sys

from .downstream import announce, snapshot
from .registers import (
    load_registers,
    next_ids,
    parse_date,
    read_tsv_raw,
    tsv_register,
    write_md_fields,
    write_tsv_raw,
)
from .trace import find


def parse_assignments(pairs, header, id_col):
    out = {}
    for pair in pairs:
        if "=" not in pair:
            raise ValueError(f"「{pair}」要寫成 欄=值")
        k, v = pair.split("=", 1)
        if id_col and k == id_col:
            raise ValueError("編號不能改；加列時編號自動給")
        if header is not None and k not in header:
            raise ValueError(f"沒有「{k}」這一欄，有的是：{'、'.join(header)}")
        out[k] = re.sub(r"\s*[\r\n]+\s*", " / ", v).replace("\t", " ").strip()
    return out


DATE_LIKE_RE = re.compile(r"\d{4}\s*[-/.]\s*\d{1,2}\s*[-/.]\s*\d{1,2}")


def validate_values(reg, values):
    """日期寫錯就擋（待定、TBD 這類文字照收）；狀態不在已知值裡印出提醒。"""
    for role in ("due", "date", "recheck"):
        col = reg.spec.get(role)
        val = values.get(col, "") if col else ""
        if DATE_LIKE_RE.match(val) and not parse_date(val):
            raise ValueError(
                f"{col}「{val}」看起來是日期但不對，寫成 YYYY-MM-DD（例如 2030-03-15）；"
                "還沒定就寫「待定」或留空"
            )
    status_col = reg.spec.get("status")
    if status_col and status_col in values and values[status_col]:
        val = values[status_col]
        known = set()
        for role in ("closed", "unasked", "assumed", "void"):
            known |= set(reg.spec.get(role, []))
        if reg.spec.get("default_status"):
            known.add(reg.spec["default_status"])
        known |= {reg.val(r, "status") for r in reg.rows if reg.val(r, "status")}
        matched = any(val.startswith(k) for k in known) if reg.is_md else (val in known)
        if known and not matched:
            print(
                f"提醒：{reg.key} 的 {status_col}「{val}」不在已知狀態（{'、'.join(sorted(known))}）裡，請確認沒有打錯字。",
                file=sys.stderr,
            )


def ensure_replaces_col(reg, pairs):
    """既有專案的 TSV 還沒有「取代了誰」那一欄：第一次用到時補在最後，舊的列留空。"""
    col = reg.spec.get("replaces")
    if not col or reg.is_md or not any(p.startswith(col + "=") for p in pairs):
        return
    lines, nl, bom = read_tsv_raw(reg.path)
    if col in lines[0].split("\t"):
        return
    lines = [line + "\t" + (col if i == 0 else "") for i, line in enumerate(lines)]
    write_tsv_raw(reg.path, lines, nl, bom)
    print(f"{reg.spec['path']} 多了一欄「{col}」：記這一項取代了誰", file=sys.stderr)


def check_replaces(regs, reg, rid, values):
    """取代的對象要是登記表裡真的有的編號，而且不是自己。"""
    col = reg.spec.get("replaces")
    if not col or not values.get(col):
        return
    ids = [i for other in regs.values() for i in other.ids_in(values[col])]
    if not ids:
        raise ValueError(f"{col}「{values[col]}」裡沒有編號，要寫被取代的那一項")
    for oid in ids:
        if oid == rid:
            raise ValueError(f"{rid} 不能取代自己")
        if not find(regs, oid)[1]:
            raise ValueError(f"{col} 寫的 {oid} 不在登記表裡")


def set_tsv_cells(reg, rid, values):
    """改 TSV 登記表裡 rid 那一列的欄位，回傳 {欄: 舊值}。"""
    lines, nl, bom = read_tsv_raw(reg.path)
    header = lines[0].split("\t")
    for k in values:
        if k not in header:
            raise ValueError(
                f"{reg.spec['path']} 沒有「{k}」這一欄，有的是：{'、'.join(header)}"
            )
    idx = header.index(reg.spec.get("id_col", "id"))
    hits = [
        i
        for i, line in enumerate(lines[1:], 1)
        if line.split("\t")[idx : idx + 1] == [rid]
    ]
    if len(hits) != 1:
        raise ValueError(
            f"{reg.spec['path']} 裡 {rid} 有 {len(hits)} 列，要剛好一列才改"
        )
    cells = lines[hits[0]].split("\t")
    cells += [""] * (len(header) - len(cells))
    old = {}
    for k, v in values.items():
        old[k], cells[header.index(k)] = cells[header.index(k)], v
    lines[hits[0]] = "\t".join(cells)
    write_tsv_raw(reg.path, lines, nl, bom)
    return old


def add_id_to_text(text, rid):
    cleaned = (text or "").strip()
    if not cleaned or re.fullmatch(r"（.*）|\(.*\)|無|-", cleaned):
        return rid
    return f"{cleaned}、{rid}"


def remove_id_from_text(text, rid):
    pat = re.compile(r"(?<![A-Za-z0-9])" + re.escape(rid) + r"(?![A-Za-z0-9])")
    out = pat.sub("", text or "")
    out = re.sub(r"[、,，]\s*[、,，]+", "、", out)
    out = re.sub(r"[；;]\s*[、,，]+", "；", out)
    out = re.sub(r"[、,，]\s*[；;]+", "；", out)
    return re.sub(r"^[、,，；;\s]+|[、,，；;\s]+$", "", out)


def sync_one(reg, rid, other, oid, col, add):
    """在 other 的 oid 那一項的 col 欄補上或拿掉 rid。"""
    row = next((r for r in other.rows if r["_id"] == oid), None)
    if not row:
        if add:
            print(
                f"提醒：{oid} 還不在 {other.spec['path']} 裡，沒有同步關聯。",
                file=sys.stderr,
            )
        return
    cur = row.get(col) or ""
    if (rid in reg.ids_in(cur)) == add:
        return
    updated = add_id_to_text(cur, rid) if add else remove_id_from_text(cur, rid)
    try:
        if other.is_md:
            write_md_fields(other, oid, {col: updated}, create=True)
        else:
            set_tsv_cells(other, oid, {col: updated})
    except ValueError as e:
        print(f"提醒：{oid} 的「{col}」沒有同步，請手動改（{e}）。", file=sys.stderr)
        return
    row[col] = updated
    print(f"同步  {oid} {col}：{'加上' if add else '移除'} {rid}")


def sync_links(cfg, regs, reg, rid, col, old, new):
    """關聯欄改了，另一份登記表對應的那一欄跟著補上或拿掉；links 的兩個方向都管。"""
    for link in cfg.get("links", []):
        ends = [(link["from"], link["col"]), (link["to"], link["field"])]
        for (src, src_col), (dst, dst_col) in (ends, ends[::-1]):
            other = regs.get(dst)
            if (src, src_col) != (reg.key, col) or not other or other.problems:
                continue
            before, after = set(other.ids_in(old)), set(other.ids_in(new))
            for oid in sorted(after - before):
                sync_one(reg, rid, other, oid, dst_col, True)
            for oid in sorted(before - after):
                sync_one(reg, rid, other, oid, dst_col, False)


def cmd_add(cfg, root, args):
    regs = load_registers(cfg, root)
    before = snapshot(regs)
    try:
        reg = tsv_register(regs, args.register)
        ensure_replaces_col(reg, args.pairs)
        lines, nl, bom = read_tsv_raw(reg.path)
        header = lines[0].split("\t")
        id_col = reg.spec.get("id_col", "id")
        values = parse_assignments(args.pairs, header, id_col)
        validate_values(reg, values)
        check_replaces(regs, reg, "", values)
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
    for col, val in values.items():
        if val:
            sync_links(cfg, regs, reg, ids[0], col, "", val)
    announce(cfg, root, before)
    return 0


def cmd_set(cfg, root, args):
    regs = load_registers(cfg, root)
    before = snapshot(regs)
    key = next(
        (k for k, r in regs.items() if re.fullmatch(r.spec["id"], args.id)), None
    )
    try:
        if not key:
            raise ValueError(f"{args.id} 不像任何一份登記表的編號")
        reg = regs[key]
        if args.id in reg.replaced:
            raise ValueError(
                f"{args.id} 已經被 {reg.replaced[args.id]} 取代，舊的那一筆不回頭改。"
                f"要改現行的做法就改 {reg.replaced[args.id]}，或再加一筆去取代它"
            )
        if reg.is_md:
            if not reg.path.is_file():
                raise ValueError(f"{reg.spec['path']} 還沒建立，先跑 archkit init")
            values = parse_assignments(args.pairs, None, None)
        else:
            reg = tsv_register(regs, key)
            ensure_replaces_col(reg, args.pairs)
            header = read_tsv_raw(reg.path)[0][0].split("\t")
            values = parse_assignments(args.pairs, header, reg.spec.get("id_col", "id"))
        if not values:
            raise ValueError("沒有給要改的欄位")
        validate_values(reg, values)
        check_replaces(regs, reg, args.id, values)
        if reg.is_md:  # 「取代」那一行舊的小節通常沒有，沒有就補上；其他欄位要本來就有
            rep = {k: v for k, v in values.items() if k == reg.spec.get("replaces")}
            rest = {k: v for k, v in values.items() if k not in rep}
            old = write_md_fields(reg, args.id, rest) if rest else {}
            if rep:
                old.update(write_md_fields(reg, args.id, rep, create=True))
        else:
            old = set_tsv_cells(reg, args.id, values)
    except ValueError as e:
        print(str(e), file=sys.stderr)
        return 2
    for k, v in values.items():
        print(f"{args.id} {k}：{old[k] or '（空）'} → {v or '（空）'}")
    for k, v in values.items():
        sync_links(cfg, regs, reg, args.id, k, old[k], v)
    announce(cfg, root, before)
    return 0
