"""playbook：找檔案、列出、印出。"""

import sys

from .config import PLUGIN_ROOT


def front_matter(path):
    meta = {}
    try:
        lines = path.read_text(encoding="utf-8-sig").split("\n")
    except OSError:
        return meta
    if lines and lines[0].strip() == "---":
        for line in lines[1:]:
            if line.strip() == "---":
                break
            if ":" in line:
                k, v = line.split(":", 1)
                meta[k.strip()] = v.strip()
    return meta


def find_playbook(name, root):
    """名稱先當成專案裡的路徑找，再找 plugin 附的。"""
    if root:
        p = root / name
        if p.is_file():
            return p
    p = PLUGIN_ROOT / "playbooks" / f"{name}.md"
    return p if p.is_file() else None


def cmd_playbooks(cfg, root, args):
    if args.name:
        p = find_playbook(args.name, root)
        if not p:
            print(f"找不到 playbook「{args.name}」", file=sys.stderr)
            return 2
        sys.stdout.write(p.read_text(encoding="utf-8-sig"))
        return 0
    enabled = (cfg or {}).get("playbooks", [])
    print("archkit 附的（* 是這個專案有掛的）：")
    for p in sorted((PLUGIN_ROOT / "playbooks").glob("*.md")):
        mark = "*" if p.stem in enabled else " "
        print(f"{mark} {p.stem}　{front_matter(p).get('description', '')}")
    local = [n for n in enabled if root and (root / n).is_file()]
    if local:
        print("\n專案自己的：")
        for n in local:
            print(f"* {n}　{front_matter(root / n).get('description', '')}")
    print(
        "\n看內容：archkit playbooks <名稱>。要掛上，把名稱（或專案裡的路徑）加進 archkit.json 的 playbooks。"
    )
    return 0
