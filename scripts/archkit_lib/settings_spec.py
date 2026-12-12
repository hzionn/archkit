"""設定檔路徑走訪與形狀說明：給 settings.py 共用。"""

import difflib
import json

from .schema import CONFIG_NAME, EFFECTS, MERGE_KEYS, SCHEMA, TYPE_NAMES


def dig(value, parts):
    """沿著路徑往下取值。回傳 (有沒有, 值)。"""
    for part in parts:
        if isinstance(value, dict) and part in value:
            value = value[part]
        elif isinstance(value, list) and part.isdigit() and int(part) < len(value):
            value = value[int(part)]
        else:
            return False, None
    return True, value


def spec_at(parts):
    """沿著 SCHEMA 走到某個設定路徑。回傳 (形狀, 查 EFFECTS 用的路徑, 問題)。形狀是 None 代表那一塊不檢查。"""

    def obj(spec):
        return (
            next((a for a in spec if isinstance(a, dict)), spec[0])
            if isinstance(spec, tuple)
            else spec
        )

    spec, walked, pattern = SCHEMA, [], []
    for part in parts:
        spec = obj(spec)
        if isinstance(spec, list):
            spec = obj(spec[0])
            if part.isdigit():
                walked.append(part)
                continue
        if spec is None:
            return None, pattern, None
        here = ".".join(walked) or CONFIG_NAME
        if not isinstance(spec, dict):
            return (
                None,
                pattern,
                f"{here} 是{TYPE_NAMES.get(spec, '一個值')}，底下沒有欄位。",
            )
        if part in spec:
            spec = spec[part]
            pattern.append(part)
        elif "*" in spec:
            spec = spec["*"]
            pattern.append("*")
        else:
            near = difflib.get_close_matches(part, list(spec), n=1)
            guess = f"是不是要寫 {near[0]}？" if near else ""
            return (
                None,
                pattern,
                f"archkit 不認得 {'.'.join(walked + [part])}：{here} 只認 {'、'.join(spec)}。{guess}寫進去也不會有指令或 skill 讀它。",
            )
        walked.append(part)
    return spec, pattern, None


def describe(spec):
    if spec is None:
        return "沒有固定形狀，由讀它的指令決定認哪些欄位"
    if isinstance(spec, str):
        return TYPE_NAMES[spec]
    if isinstance(spec, list):
        return "陣列，可以任意增減；每一項是" + describe(spec[0])
    if isinstance(spec, tuple):
        return " 或 ".join(describe(a) for a in spec)
    named = [k for k in spec if k != "*"]
    if "*" in spec:
        fixed = f"（{'、'.join(named)} 有固定用途）" if named else ""
        return f"物件，key 自己取、幾個都可以{fixed}；每一個是" + describe(spec["*"])
    return f"物件，只認這幾個 key：{'、'.join(named)}"


def merge_rule(top):
    if top in MERGE_KEYS:
        return f"{top} 只寫其中幾個 key 時，其餘沿用預設值"
    if top == "external_tools":
        return "你寫的會加在預設清單後面，預設的拿不掉"
    return f"{top} 有寫就整個取代預設值，不會合併"


def effect_of(pattern):
    for n in range(len(pattern), 0, -1):
        hit = EFFECTS.get(".".join(pattern[:n]))
        if hit:
            return hit
    return ""


def show(value, limit=160):
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
    return text if len(text) <= limit else text[:limit] + "…"
