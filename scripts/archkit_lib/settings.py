"""archkit config：看設定、解釋某一項能不能改、驗過再改。"""

import copy
import json
import re
import sys
from pathlib import Path

from .config import build_config
from .lint import lint_config
from .schema import CONFIG_NAME, DEFAULT_CONFIG, EFFECTS, SCHEMA
from .settings_spec import describe, dig, effect_of, merge_rule, show, spec_at


def parse_value(raw, spec, op):
    """依目標欄位形狀解析值：目標明確是字串時保留原字面，避免純數字案號被轉成整數。"""
    target = spec[0] if (op in ("+=", "-=") and isinstance(spec, list)) else spec
    if target == "str":
        if raw.startswith('"') and raw.endswith('"'):
            try:
                parsed = json.loads(raw)
                if isinstance(parsed, str):
                    return parsed
            except ValueError:
                pass
        return raw
    try:
        return json.loads(raw)
    except ValueError:
        return raw


def config_explain(cfg, key):
    if not key:
        for top, spec in SCHEMA.items():
            print(
                f"{top}\n  形狀：{describe(spec)}\n  合併：{merge_rule(top)}\n  改了會怎樣：{EFFECTS.get(top, '')}"
            )
        return 0
    parts = key.split(".")
    spec, pattern, problem = spec_at(parts)
    if problem:
        print(problem)
        return 3
    print(key)
    print(f"  形狀：{describe(spec)}")
    found, default = dig(DEFAULT_CONFIG, parts)
    if found:
        print(f"  預設：{show(default)}")
    found, now = dig({k: v for k, v in cfg.items() if not k.startswith("_")}, parts)
    print(f"  現在：{show(now) if found else '（還沒有）'}")
    print(f"  合併：{merge_rule(parts[0])}")
    if effect_of(pattern):
        print(f"  改了會怎樣：{effect_of(pattern)}")
    return 0


def config_change(cfg, root, args):
    """改 archkit.json：先在副本上改、驗過，沒有新的錯誤才寫入。回傳碼 1 是會弄壞，3 是設定表達不了。"""
    path = Path(args.config) if args.config else root / CONFIG_NAME
    user = json.loads(path.read_text(encoding="utf-8-sig"))
    new = copy.deepcopy(user)
    changed = []
    for item in args.set:
        m = re.match(r"^([^\s=]+?)\s*(\+=|-=|=)(.*)$", item, re.S)
        if not m:
            print(
                f"「{item}」看不懂。寫成 key=值、key+=值（加進陣列）或 key-=值（從陣列移除）。",
                file=sys.stderr,
            )
            return 2
        key, op, raw = m.group(1), m.group(2), m.group(3)
        parts = key.split(".")
        spec, pattern, problem = spec_at(parts)
        if problem:
            print(problem)
            return 3
        if op in ("+=", "-=") and spec is not None and not isinstance(spec, list):
            print(f"{key} 不是陣列，不能用 {op}。", file=sys.stderr)
            return 2
        value = parse_value(raw, spec, op)
        node = new
        for part in parts[:-1]:
            if isinstance(node, list) and part.isdigit() and int(part) < len(node):
                node = node[int(part)]
            elif isinstance(node, dict):
                node = node.setdefault(part, {})
            else:
                print(
                    f"{key}：走不到這個位置，{part} 的上一層不是物件。", file=sys.stderr
                )
                return 2
        last = parts[-1]
        if isinstance(node, list):
            if not (last.isdigit() and int(last) < len(node)):
                print(
                    f"{key}：陣列裡沒有第 {last} 項。要加一項用 +=。", file=sys.stderr
                )
                return 2
            last = int(last)
        elif not isinstance(node, dict):
            print(f"{key}：上一層不是物件。", file=sys.stderr)
            return 2
        if op in ("+=", "-="):
            current = node.get(last) if isinstance(node, dict) else node[last]
            if current is None:
                found, eff = dig(cfg, parts)
                current = (
                    list(eff)
                    if found and isinstance(eff, list) and parts != ["external_tools"]
                    else []
                )
            if not isinstance(current, list):
                print(f"{key} 不是陣列，不能用 {op}。", file=sys.stderr)
                return 2
            if op == "+=":
                if value in current:
                    print(f"{key} 裡已經有 {show(value)}，沒有改。")
                    continue
                node[last] = current + [value]
            else:
                if value not in current:
                    print(f"{key} 裡沒有 {show(value)}，沒有改。")
                    continue
                node[last] = [x for x in current if x != value]
        else:
            node[last] = value
        changed.append((parts, pattern))
    for key in args.unset:
        parts = key.split(".")
        found, parent = dig(new, parts[:-1])
        if not found or not isinstance(parent, dict) or parts[-1] not in parent:
            print(
                f"{CONFIG_NAME} 裡沒有寫 {key}（現在用的是預設值），沒有東西可以拿掉。",
                file=sys.stderr,
            )
            return 2
        del parent[parts[-1]]
        changed.append((parts, spec_at(parts)[1]))
    if not changed:
        return 0

    before, after = cfg, build_config(new)
    new_errs = [e for e in after["_shape"][0] if e not in before["_shape"][0]]
    unknown = [w for w in after["_shape"][1] if w not in before["_shape"][1]]
    if new_errs:
        print("沒有寫入。這樣改，設定的形狀會不對：")
        for e in new_errs:
            print("  " + e)
        return 1
    if unknown:
        print(
            "沒有寫入。值裡面有 archkit 不認得的欄位，寫進去也不會有指令或 skill 讀它："
        )
        for w in unknown:
            print("  " + w)
        return 3
    new_warns = []
    if not after["_shape"][0]:
        be, bw = (
            lint_config(before, root, args.today)
            if not before["_shape"][0]
            else ([], [])
        )
        ae, aw = lint_config(after, root, args.today)
        broke = [e for e in ae if e not in be]
        if broke:
            print("沒有寫入。這樣改會多出這些錯誤：")
            for e in broke:
                print("  " + e)
            return 1
        new_warns = [w for w in aw if w not in bw]

    seen = [
        {k: v for k, v in c.items() if not k.startswith("_")} for c in (before, after)
    ]
    for parts, pattern in changed:
        was, now = dig(seen[0], parts), dig(seen[1], parts)
        if was[0] and now[0] and isinstance(was[1], list) and isinstance(now[1], list):
            added = [x for x in now[1] if x not in was[1]]
            gone = [x for x in was[1] if x not in now[1]]
            bits = ["加了 " + "、".join(show(x) for x in added)] * bool(added) + [
                "拿掉 " + "、".join(show(x) for x in gone)
            ] * bool(gone)
            print(
                f"{'.'.join(parts)}：{'；'.join(bits) or '順序變了'}（共 {len(now[1])} 項）"
            )
        else:
            print(
                f"{'.'.join(parts)}：{show(was[1]) if was[0] else '（沒有）'} → {show(now[1]) if now[0] else '（沒有）'}"
            )
        if effect_of(pattern):
            print(f"  改了會怎樣：{effect_of(pattern)}")
    if new_warns:
        print("會多出這些提醒：")
        for w in new_warns:
            print("  " + w)
    if args.dry_run:
        print("試跑，沒有寫入。")
        return 0
    path.write_text(
        json.dumps(new, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"已寫入 {path.name}。")
    return 0


def cmd_config(cfg, root, args):
    if args.set or args.unset:
        return config_change(cfg, root, args)
    if args.explain:
        return config_explain(cfg, args.key)
    value = {k: v for k, v in cfg.items() if not k.startswith("_")}
    if args.key:
        found, value = dig(value, args.key.split("."))
        if not found:
            print(f"設定裡沒有 {args.key}", file=sys.stderr)
            return 2
    print(
        value
        if isinstance(value, str)
        else json.dumps(value, ensure_ascii=False, indent=2)
    )
    return 0
