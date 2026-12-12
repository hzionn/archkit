"""archkit init：起手設定、空的登記表、建議的資料夾。"""

import json
import sys
from pathlib import Path

from .config import load_config
from .schema import (
    CONFIG_NAME,
    DEFAULT_CONFIG,
    LAYOUT,
    STARTER_CONFIG,
    STATE_STUB,
    TEMPLATES,
)


def cmd_init(args):
    root = Path(args.root or ".").resolve()
    made = []
    cfg_path = root / CONFIG_NAME
    if not cfg_path.exists():
        cfg_path.write_text(
            json.dumps(STARTER_CONFIG, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        made.append(CONFIG_NAME)
    try:
        cfg = load_config(root)
    except ValueError as e:
        print(f"{CONFIG_NAME} 讀不了：{e}", file=sys.stderr)
        return 2
    custom = []
    for key, spec in cfg["registers"].items():
        p = root / spec["path"]
        if p.exists():
            continue
        if spec != DEFAULT_CONFIG["registers"].get(key):
            custom.append(spec["path"])  # 欄位是自訂的，不知道表頭該長怎樣
            continue
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(TEMPLATES[key], encoding="utf-8")
        made.append(spec["path"])
    if args.layout:
        for name, _ in LAYOUT:
            d = root / name
            if not d.exists():
                d.mkdir(parents=True)
                made.append(name + "/")
        state_rel = cfg.get("state_file") or DEFAULT_CONFIG["state_file"]
        state = root / state_rel
        if not state.exists():
            state.parent.mkdir(parents=True, exist_ok=True)
            state.write_text(STATE_STUB.format(name=root.name), encoding="utf-8")
            made.append(state_rel)
    print("建立了：" + "、".join(made) if made else "都已經有了，沒有動任何檔案")
    if custom:
        print("這幾份登記表還不存在，欄位又是自訂的，要自己建：" + "、".join(custom))
    if args.layout:
        print("\n資料夾各自放什麼：")
        for name, what in LAYOUT:
            print(f"  {name}/　{what}")
    return 0
