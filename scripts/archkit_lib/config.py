"""找專案、讀設定、檢查設定的形狀，以及幾個到處都用的小工具。"""

import fnmatch
import json
from pathlib import Path

from .schema import CONFIG_NAME, DEFAULT_CONFIG, MERGE_KEYS, SCHEMA, TYPE_NAMES

PLUGIN_ROOT = (
    Path(__file__).resolve().parent.parent.parent
)  # scripts/archkit_lib/ 往上兩層


def find_root(start):
    p = Path(start).resolve()
    for d in [p, *p.parents]:
        if (d / CONFIG_NAME).is_file():
            return d
    return None


def load_config(root, config_path=None):
    path = Path(config_path) if config_path else root / CONFIG_NAME
    return build_config(json.loads(path.read_text(encoding="utf-8-sig")))


def build_config(user):
    """使用者寫的設定 → 實際生效的設定（補上預設值），形狀檢查的結果放在 _shape。"""
    if not isinstance(user, dict):
        raise ValueError("最外層要是一個物件")
    errs, warns = [], []
    check_shape(user, SCHEMA, CONFIG_NAME, errs, warns)
    cfg = dict(DEFAULT_CONFIG)
    cfg.update(user)  # 最上層的 key 整個換掉；只有 MERGE_KEYS 那幾組會跟預設值合併一層
    if not errs:
        for key in MERGE_KEYS:
            cfg[key] = {**DEFAULT_CONFIG[key], **user.get(key, {})}
        # 對外工具只能加不能減：少列一個，保密詞就漏擋一個
        base = DEFAULT_CONFIG["external_tools"]
        cfg["external_tools"] = base + [
            t for t in user.get("external_tools", []) if t not in base
        ]
    cfg["_shape"] = (errs, warns)
    return cfg


def check_shape(value, spec, where, errs, warns):
    if spec is None:
        return
    if isinstance(spec, tuple):
        tries = []
        for alt in spec:
            e, w = [], []
            check_shape(value, alt, where, e, w)
            if not e:
                warns.extend(w)
                return
            tries.append(e)
        same_kind = [
            e
            for alt, e in zip(spec, tries)
            if isinstance(alt, dict) and isinstance(value, dict)
        ]
        errs.extend(
            same_kind[0] if same_kind else [f"{where} 要是字串，或是寫了 name 的物件"]
        )
        return
    if isinstance(spec, str):
        ok = {
            "str": isinstance(value, str),
            "bool": isinstance(value, bool),
            "int": isinstance(value, int) and not isinstance(value, bool),
        }[spec]
        if not ok:
            errs.append(f"{where} 要是{TYPE_NAMES[spec]}")
    elif isinstance(spec, list):
        if not isinstance(value, list):
            errs.append(f"{where} 要是陣列")
            return
        for i, v in enumerate(value):
            check_shape(v, spec[0], f"{where}[{i}]", errs, warns)
    else:
        if not isinstance(value, dict):
            errs.append(f"{where} 要是物件")
            return
        for k, v in value.items():
            if k in spec:
                check_shape(v, spec[k], f"{where}.{k}", errs, warns)
            elif "*" in spec:
                check_shape(v, spec["*"], f"{where}.{k}", errs, warns)
            else:
                warns.append(f"{where} 有不認得的欄位「{k}」，是不是打錯字")


def plugin_version():
    try:
        return json.loads(
            (PLUGIN_ROOT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8")
        )["version"]
    except (OSError, ValueError, KeyError):
        return "unknown"


def matches(rel, globs):
    return next((g for g in globs if fnmatch.fnmatch(rel, g)), None)


def party_map(cfg):
    """各方：代號 → {name, role, withhold}。舊寫法（值是字串、others 是名稱陣列）也認，others 的代號就是名稱。"""
    out = {}
    for pid, v in (cfg.get("parties") or {}).items():
        if pid == "others" and isinstance(v, list):
            for name in v:
                out[name] = {"name": name, "role": "", "withhold": []}
        elif isinstance(v, str):
            out[pid] = {"name": v, "role": "", "withhold": []}
        elif isinstance(v, dict):
            out[pid] = {
                "name": v.get("name", ""),
                "role": v.get("role", ""),
                "withhold": v.get("withhold", []),
            }
    return out


def party_name(pm, pid):
    return (pm.get(pid) or {}).get("name") or pid
