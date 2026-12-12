"""PreToolUse hook：對外查詢不帶保密詞；唯讀範圍裡已存在的檔案不改。

每次工具呼叫都會跑，只 import 讀設定要用的東西。"""

import json
import os
import re
import sys
from pathlib import Path

from .config import find_root, load_config, matches
from .schema import CONFIG_NAME, DEFAULT_CONFIG

WRITE_TOOLS = {"Write", "Edit", "MultiEdit", "NotebookEdit"}
NET_CMDS = {"curl", "wget", "gh", "glab", "az", "aws", "gcloud", "http", "https"}
# 站在指令前面、後面才是真正要跑的程式
PREFIX_WORDS = set("sudo env command builtin exec time nohup nice eval".split())
PREFIX_WORDS |= set("sh bash dash zsh do then else elif if while until { } !".split())
SEGMENT_RE = re.compile(r"[\n;&|(`]+")
ASSIGN_RE = re.compile(r"[A-Za-z_]\w*=")


def runs_net_command(command):
    """Bash 指令裡有沒有連外的程式站在指令的位置上；引號裡的參數與網址不算。

    一段一段拆字來看，不用一條大正則：每次 Bash 都會跑，指令再長也要是線性時間。"""
    for segment in SEGMENT_RE.split(command):
        words = segment.split()
        for i, word in enumerate(words):
            if i and (words[i - 1].startswith("-") or words[i - 1] == "eval"):
                word = word.lstrip("\"'")  # sh -c 'curl …'
            name = word.rsplit("/", 1)[-1]
            name = name[:-4] if name.endswith(".exe") else name
            if name in NET_CMDS:
                return True
            if name == "xargs":
                return any(w.rsplit("/", 1)[-1] in NET_CMDS for w in words[i + 1 :])
            if not (
                name in PREFIX_WORDS or word.startswith("-") or ASSIGN_RE.match(word)
            ):
                break
    return False


def cmd_guard():
    """PreToolUse hook。exit 2 會擋下這次工具呼叫，stderr 的文字會交給 Claude。"""
    try:
        data = json.load(sys.stdin)
    except ValueError:
        return 0
    tool = data.get("tool_name", "")
    inp = data.get("tool_input") or {}
    root = find_root(os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd") or ".")
    if not root:
        return 0  # 不是 archkit 專案，不管
    external = None
    try:
        cfg = load_config(root)
    except (ValueError, OSError) as e:
        cfg, external = None, f"{CONFIG_NAME} 讀不了（{e}）"
    if cfg and cfg["_shape"][0]:  # 形狀不對：保密詞不能信，唯讀範圍能用多少用多少
        external = f"{CONFIG_NAME} 有問題（{cfg['_shape'][0][0]}）"
        ro = cfg.get("readonly")
        cfg = {
            "readonly": [x for x in ro if isinstance(x, str)]
            if isinstance(ro, list)
            else []
        }

    defaults = DEFAULT_CONFIG["external_tools"]
    is_internal = not external and any(
        p in tool for p in (cfg or {}).get("internal_tools", []) if p
    )
    bash_external = tool == "Bash" and runs_net_command(str(inp.get("command") or ""))
    is_external = bash_external or (
        not is_internal
        and (
            any(p in tool for p in (cfg or {}).get("external_tools", defaults) if p)
            or (bool(external) and tool.startswith("mcp__"))
        )
    )
    if is_external:
        if external:  # 保密這一關寧可擋錯
            print(f"archkit：{external}，修好之前不放行對外查詢。", file=sys.stderr)
            return 2
        text = json.dumps(inp, ensure_ascii=False).lower()
        hits = [t for t in cfg.get("confidential_terms", []) if t and t.lower() in text]
        if hits:
            print(
                "archkit：這次對外查詢帶了專案的保密詞（" + "、".join(hits) + "）。"
                "改用通用的技術關鍵字再查一次，不要帶客戶名、人名、案名。",
                file=sys.stderr,
            )
            return 2
        return 0

    if tool in WRITE_TOOLS and cfg:
        target = inp.get("file_path") or inp.get("notebook_path")
        if not target:
            return 0
        p = Path(target)
        p = (p if p.is_absolute() else root / p).resolve()
        try:
            rel = p.relative_to(root).as_posix()
        except ValueError:
            return 0
        hit = matches(rel, cfg.get("readonly", []))
        if hit and p.exists():
            print(
                f"archkit：{rel} 在唯讀範圍（{hit}），已經存在的檔案不改。"
                "要改內容就開新版本或新檔；真的要動這一份，先問使用者。",
                file=sys.stderr,
            )
            return 2
    return 0
