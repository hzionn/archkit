"""寫登記表：archkit add、archkit set（含日期防呆、狀態提醒、Markdown 欄位修改與雙向關聯同步）。"""

import re
import sys

from .registers import (
    load_registers,
    md_body_lines,
    next_ids,
    parse_date,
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
        if id_col and k == id_col:
            raise ValueError("編號不能改；加列時編號自動給")
        if header is not None and k not in header:
            raise ValueError(f"沒有「{k}」這一欄，有的是：{'、'.join(header)}")
        out[k] = re.sub(r"\s*[\r\n]+\s*", " / ", v).replace("\t", " ").strip()
    return out


def validate_values(reg, values):
    """檢查日期欄必須以 YYYY-MM-DD 開頭；狀態欄若不在已知值裡則印出提醒。"""
    for role in ("due", "date", "recheck"):
        col = reg.spec.get(role)
        if col and col in values and values[col] and not parse_date(values[col]):
            raise ValueError(
                f"{col}「{values[col]}」不是有效日期，請以 YYYY-MM-DD 開頭（例如 2030-03-15）"
            )
    status_col = reg.spec.get("status")
    if status_col and status_col in values and values[status_col]:
        val = values[status_col]
        known = set(reg.spec.get("closed", [])) | set(reg.spec.get("unasked", []))
        if reg.spec.get("default_status"):
            known.add(reg.spec["default_status"])
        known |= {reg.val(r, "status") for r in reg.rows if reg.val(r, "status")}
        matched = any(val.startswith(k) for k in known) if reg.is_md else (val in known)
        if known and not matched:
            print(
                f"提醒：{reg.key} 的 {status_col}「{val}」不在已知狀態（{'、'.join(sorted(known))}）裡，請確認沒有打錯字。",
                file=sys.stderr,
            )


def find_md_section(reg, lines, target_id):
    """在 Markdown 登記表找到指定編號的小節範圍 [start_idx, end_idx)（0-based）。"""
    head = reg.spec.get("heading", "### ")
    level = len(head.strip())
    start_re = re.compile(r"^%s(%s)(?:\s|$)" % (re.escape(head), reg.spec["id"]))
    other_re = re.compile(r"^#{1,%d}\s" % level)
    matches = []
    body = list(md_body_lines(lines))
    for pos, (n, line) in enumerate(body):
        m = start_re.match(line)
        if m and m.group(1) == target_id:
            end = len(lines)
            for n2, line2 in body[pos + 1 :]:
                if other_re.match(line2):
                    end = n2 - 1
                    break
            matches.append((n - 1, end))
    return matches


def set_md_fields(reg, target_id, values, silent_missing=False):
    lines, nl, bom = read_tsv_raw(reg.path)
    hits = find_md_section(reg, lines, target_id)
    if len(hits) != 1:
        if silent_missing:
            return False
        raise ValueError(
            f"{reg.spec['path']} 裡 {target_id} 有 {len(hits)} 節，要剛好一節才改"
        )
    start, end = hits[0]
    field_re = re.compile(r"^(- \*\*(.+?)\*\*\s*[：:]\s*)(.*)$")
    loc = {}
    for idx in range(start + 1, end):
        m = field_re.match(lines[idx])
        if m:
            loc[m.group(2)] = (idx, m.group(1), m.group(3).strip())
    for k in values:
        if k not in loc:
            if silent_missing:
                return False
            have = "、".join(loc) or "（沒有欄位）"
            raise ValueError(
                f"{reg.spec['path']} 的 {target_id} 裡沒有「{k}」這一欄，有的是：{have}"
            )
    for k, v in values.items():
        idx, prefix, old = loc[k]
        lines[idx] = f"{prefix}{v}"
        if not silent_missing:
            print(f"{target_id} {k}：{old or '（空）'} → {v or '（空）'}")
    write_tsv_raw(reg.path, lines, nl, bom)
    return True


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


def sync_links(cfg, regs, from_reg, aid, old_cell, new_cell, col):
    """TSV 寫入關聯欄時，自動把對應 Markdown 目標表的反向欄位同步補齊或移除。"""
    for link in cfg.get("links", []):
        if link["from"] != from_reg.key or link["col"] != col:
            continue
        target = regs.get(link["to"])
        if not target or not target.is_md or not target.path.is_file():
            continue
        old_ids = set(target.ids_in(old_cell))
        new_ids = set(target.ids_in(new_cell))
        field = link["field"]
        for bid in sorted(new_ids - old_ids):
            row = next((r for r in target.rows if r["_id"] == bid), None)
            if not row:
                print(
                    f"提醒：{bid} 還不在 {target.spec['path']} 裡，未自動同步關聯。",
                    file=sys.stderr,
                )
                continue
            cur = row.get(field, "")
            if aid in from_reg.ids_in(cur):
                continue
            updated = add_id_to_text(cur, aid)
            if set_md_fields(target, bid, {field: updated}, silent_missing=True):
                row[field] = updated
                print(f"同步  {bid} {field}：加上 {aid}")
        for bid in sorted(old_ids - new_ids):
            row = next((r for r in target.rows if r["_id"] == bid), None)
            if not row:
                continue
            cur = row.get(field, "")
            if aid not in from_reg.ids_in(cur):
                continue
            updated = remove_id_from_text(cur, aid)
            if set_md_fields(target, bid, {field: updated}, silent_missing=True):
                row[field] = updated
                print(f"同步  {bid} {field}：移除 {aid}")


def cmd_add(cfg, root, args):
    regs = load_registers(cfg, root)
    try:
        reg = tsv_register(regs, args.register)
        lines, nl, bom = read_tsv_raw(reg.path)
        header = lines[0].split("\t")
        id_col = reg.spec.get("id_col", "id")
        values = parse_assignments(args.pairs, header, id_col)
        validate_values(reg, values)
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
            sync_links(cfg, regs, reg, ids[0], "", val, col)
    return 0


def cmd_set(cfg, root, args):
    regs = load_registers(cfg, root)
    key = next(
        (k for k, r in regs.items() if re.fullmatch(r.spec["id"], args.id)), None
    )
    try:
        if not key:
            raise ValueError(f"{args.id} 不像任何一份登記表的編號")
        reg = regs[key]
        if reg.is_md:
            if not reg.path.is_file():
                raise ValueError(f"{reg.spec['path']} 還沒建立，先跑 archkit init")
            values = parse_assignments(args.pairs, None, None)
            if not values:
                raise ValueError("沒有給要改的欄位")
            validate_values(reg, values)
            set_md_fields(reg, args.id, values)
            return 0
        reg = tsv_register(regs, key)
        lines, nl, bom = read_tsv_raw(reg.path)
        header = lines[0].split("\t")
        id_col = reg.spec.get("id_col", "id")
        values = parse_assignments(args.pairs, header, id_col)
        if not values:
            raise ValueError("沒有給要改的欄位")
        validate_values(reg, values)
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
    old_vals = {}
    for k, v in values.items():
        i = header.index(k)
        old_vals[k] = cells[i]
        print(f"{args.id} {k}：{cells[i] or '（空）'} → {v or '（空）'}")
        cells[i] = v
    lines[hits[0]] = "\t".join(cells)
    write_tsv_raw(reg.path, lines, nl, bom)
    for k, v in values.items():
        sync_links(cfg, regs, reg, args.id, old_vals[k], v, k)
    return 0
