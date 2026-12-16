"""archkit lint：登記表與設定的檢查。"""

import fnmatch
import re
from collections import Counter, defaultdict
from pathlib import Path

from .config import matches, party_map, party_name
from .downstream import lint_downstream
from .playbooks import find_playbook
from .registers import load_registers, md_body_lines, overdue_rows, parse_date
from .schema import CONFIG_NAME, HISTORY, PEOPLE, SHARING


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


def lint_registers(cfg, root, today, regs):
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
                errs.append(
                    f"{reg.spec['path']}:{r['_line']}：編號「{r['_id']}」不符合 {reg.spec['id']}"
                )
        nums = sorted(
            int(m.group(1)) for m in (re.search(r"(\d+)$", i) for i in ids) if m
        )
        if nums:
            missing = sorted(set(range(nums[0], nums[-1] + 1)) - set(nums))
            if missing:
                warns.append(
                    f"{key}：編號跳號，缺 {missing[:8]}{'…' if len(missing) > 8 else ''}"
                )
        open_rows = reg.open_rows()
        for role, label in (("owner", "負責人"), ("due", "期限")):
            if reg.spec.get(role) and open_rows and not reg.spec.get("remind"):
                empty = [r["_id"] for r in open_rows if not reg.val(r, role)]
                if empty:
                    warns.append(
                        f"{key}：{len(empty)}/{len(open_rows)} 列還沒結、也沒填{label}"
                    )
        late = overdue_rows(reg, today)
        if late and reg.spec.get("remind"):
            ids = "、".join(r["_id"] for _, r in late[:5])
            warns.append(
                f"{key}：{len(late)} 則過了到期日還標成有效（{ids}）。確認還算不算數：不算就標失效，還算就改到期日"
            )
        elif late:
            warns.append(
                f"{key}：{len(late)} 列逾期（最早 {late[0][0]} 的 {late[0][1]['_id']}）"
            )
        if reg.spec.get("recheck") and reg.rows:
            max_age = cfg["facts"]["max_age_days"]
            dated = [(parse_date(reg.val(r, "recheck")), r) for r in reg.rows]
            undated = [r["_id"] for d, r in dated if not d]
            stale = sorted(
                (d, r["_id"]) for d, r in dated if d and (today - d).days > max_age
            )
            if undated:
                warns.append(
                    f"{key}：{len(undated)} 列沒有查證日期（{'、'.join(undated[:5])}）"
                )
            if stale:
                warns.append(
                    f"{key}：{len(stale)} 列超過 {max_age} 天沒重查（最舊 {stale[0][1]}，{stale[0][0]}）"
                )

    ignore_refs = set(cfg.get("ignore_refs", []))
    terminology = {k: v for k, v in (cfg.get("terminology") or {}).items() if k}
    readonly = cfg.get("readonly", [])
    dangling, banned = defaultdict(list), defaultdict(list)
    for path, rel in scan_files(cfg, root):
        try:
            text = path.read_text(encoding="utf-8-sig")
        except (UnicodeDecodeError, OSError):
            continue
        if matches(rel, readonly):  # 唯讀的檔案改不了，編號引用與用語都不檢查
            continue
        lines = text.split("\n")
        numbered = (
            md_body_lines(lines)
            if path.suffix.lower() == ".md"
            else enumerate(lines, 1)
        )
        for n, line in numbered:
            for key, reg in regs.items():
                for rid in reg.ids_in(line):
                    if rid not in defined[key] and rid not in ignore_refs:
                        dangling[rid].append(f"{rel}:{n}")
            for term in terminology:
                if term in line:
                    banned[term].append(f"{rel}:{n}")
    for rid in sorted(dangling):
        where = dangling[rid]
        more = f" 等 {len(where)} 處" if len(where) > 3 else ""
        errs.append(f"{rid} 不存在，但被引用：{'、'.join(where[:3])}{more}")
    for term in sorted(banned):
        where = banned[term]
        more = f" 等 {len(where)} 處" if len(where) > 3 else ""
        warns.append(
            f"用語：「{term}」要寫成「{terminology[term]}」：{'、'.join(where[:3])}{more}"
        )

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
    return errs, warns


def lint_config(cfg, root, today):
    errs, warns = list(cfg["_shape"][0]), list(cfg["_shape"][1])
    if errs:  # 形狀不對就先不看內容
        return errs, warns
    stages = cfg["stages"]
    stage = cfg["stage"]
    if stage and stage not in stages:
        errs.append(f"{CONFIG_NAME}：stage「{stage}」不在 {'、'.join(stages)} 裡")
    if cfg["history"] not in HISTORY:
        errs.append(f"{CONFIG_NAME}：history 要寫 {' 或 '.join(HISTORY)}")
    if cfg["writing"]["people"] not in PEOPLE:
        errs.append(f"{CONFIG_NAME}：writing.people 要寫 {' 或 '.join(PEOPLE)}")
    nxt = cfg["next"]
    if nxt["date"]:
        d = parse_date(nxt["date"])
        if not d:
            errs.append(f"{CONFIG_NAME}：next.date「{nxt['date']}」要寫成 YYYY-MM-DD")
        elif d < today:
            warns.append(
                f"{CONFIG_NAME}：next 寫的 {nxt['date']}（{nxt['what'] or '沒寫是什麼'}）已經過了，該更新了"
            )

    readers = cfg["readers"]
    outbound = cfg["outbound"]["paths"]
    pm = party_map(cfg)
    outsiders = [pid for pid in pm if pid != "us"]
    seen = set()
    for i, doc in enumerate(cfg["documents"]):
        did = doc.get("id") or f"第 {i + 1} 份"
        if not doc.get("id") or not doc.get("name"):
            errs.append(f"documents：{did} 少了 id 或 name")
        if doc.get("id") in seen:
            errs.append(f"documents：id「{doc['id']}」重複")
        seen.add(doc.get("id"))
        sharing = doc.get("sharing")
        if sharing not in SHARING:
            errs.append(f"documents：{did} 的 sharing 要寫 external 或 internal")
        if doc.get("stage") and doc["stage"] not in stages:
            errs.append(
                f"documents：{did} 的 stage「{doc['stage']}」不在 {'、'.join(stages)} 裡"
            )
        for rid in doc.get("readers", []):
            if rid not in readers:
                errs.append(f"documents：{did} 的讀者「{rid}」沒有定義在 readers 裡")
        if sharing == "external" and not doc.get("readers"):
            warns.append(f"documents：{did} 是對外文件，還沒寫給誰看（readers）")
        to = doc.get("to", [])
        for pid in to:
            if pid not in pm:
                errs.append(f"documents：{did} 的收件方「{pid}」沒有定義在 parties 裡")
        if sharing == "internal" and [pid for pid in to if pid != "us"]:
            errs.append(
                f"documents：{did} 是內部文件，卻寫了要給 {'、'.join(pid for pid in to if pid != 'us')}"
            )
        if sharing == "external" and not to and len(outsiders) > 1:
            warns.append(
                f"documents：{did} 是對外文件，外部有 {len(outsiders)} 方，還沒寫給哪幾方（to）"
            )
        for rid in doc.get("readers", []):
            rp = (readers.get(rid) or {}).get("party")
            if to and rp and rp in pm and rp not in to:
                warns.append(
                    f"documents：{did} 的讀者「{rid}」是 {party_name(pm, rp)} 的人，但收件方（to）沒有這一方"
                )
        raw_out = (doc.get("output") or "").strip()
        out = Path(raw_out).as_posix().rstrip("/") if raw_out else ""
        if out == ".":
            out = ""
        if out and outbound:
            in_outbound = bool(matches(out + "/x", outbound) or matches(out, outbound))
            if sharing == "internal" and in_outbound:
                errs.append(f"documents：{did} 是內部文件，產出卻放在外寄範圍 {out}")
            if sharing == "external" and not in_outbound:
                warns.append(
                    f"documents：{did} 是對外文件，產出 {out} 不在外寄範圍 {outbound}，外寄前檢查掃不到它"
                )
        tpl = doc.get(
            "template"
        )  # 原始檔還沒有是正常的（還沒開始寫），archkit docs 看得到
        if tpl and not (root / tpl).exists():
            warns.append(f"documents：{did} 的範本 {tpl} 還不存在")
    for rid, r in readers.items():
        if not r.get("who"):
            warns.append(f"readers：{rid} 沒寫是誰（who）")
        if r.get("party") and r["party"] not in pm:
            errs.append(f"readers：{rid} 的 party「{r['party']}」沒有定義在 parties 裡")

    for key, spec in cfg["registers"].items():
        if not isinstance(spec.get("path"), str) or not spec["path"].strip():
            errs.append(f"registers.{key}：缺少 path 字串")
        if not isinstance(spec.get("id"), str) or not spec["id"].strip():
            errs.append(f"registers.{key}：缺少 id 正規表示式")
        else:
            try:
                re.compile(spec["id"])
            except re.error as e:
                errs.append(f"registers.{key}：id 正規表示式無效（{e}）")

    for name in cfg["playbooks"]:
        if not find_playbook(name, root):
            errs.append(f"playbooks：找不到「{name}」。跑 archkit playbooks 看有哪些")
    return errs, warns


def cmd_lint(cfg, root, args):
    regs = load_registers(cfg, root)
    errs, warns = lint_config(cfg, root, args.today)
    e2, w2 = lint_registers(cfg, root, args.today, regs)
    errs, warns = errs + e2, warns + w2
    if not cfg["_shape"][0]:
        warns += lint_downstream(cfg, root, regs)
    for w in warns:
        print("提醒  " + w)
    for e in errs:
        print("錯誤  " + e)
    total = sum(len(r.rows) for r in regs.values())
    print(
        f"\n檢查了 {len(regs)} 份登記表、{total} 列：{len(errs)} 個錯誤、{len(warns)} 個提醒"
    )
    return 1 if errs else 0
