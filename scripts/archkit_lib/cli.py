"""指令列：參數與分派。hook 的兩個入口（guard、brief）不經過這裡，見 scripts/archkit.py。

archkit init [--layout]      放一份起手設定檔與空的登記表；--layout 連建議的資料夾一起建
archkit lint                 檢查設定與登記表：欄數、重複編號、指到不存在的編號、兩邊對不上的關聯、用語
archkit status               階段、各登記表的數字、最卡的決策、逾期的事
archkit open Q [--to 對象]    列出還沒結的列
archkit next-id Q            下一個可用編號
archkit add Q 欄=值 ...       加一列，編號自動給
archkit set Q012 欄=值 ...    改某一列的欄位
archkit docs [代號]          這個專案要寫的文件；給代號就列那一份下一輪要做什麼
archkit refs D005 ...        這幾個編號還被哪些文件、圖、登記表引用
archkit outbound [--to 代號] [路徑 ...]  外寄前檢查：有沒有內部用語、有沒有不能給收件方看的字眼
archkit extract <檔案>       把 docx、xlsx、pptx、ODF 或 .drawio 抽成可讀純文字
archkit playbooks [名稱]      列出 playbook；給名稱就印出內容
archkit config [key]         印出實際生效的設定（含預設值），例如 archkit config facts.max_age_days
archkit config --explain [key]   這個設定是什麼形狀、能不能加 key、改了會怎樣
archkit config --set key=值 [--dry-run]   改設定：先驗過再寫入；key+=值 是加進陣列；--unset key 是拿掉
"""

import argparse
import datetime
import sys
from pathlib import Path

from .config import find_root, load_config, plugin_version
from .documents import cmd_docs
from .downstream import cmd_refs
from .extract import cmd_extract
from .init import cmd_init
from .lint import cmd_lint
from .outbound import cmd_outbound
from .playbooks import cmd_playbooks
from .schema import CONFIG_NAME
from .settings import cmd_config
from .status import cmd_next_id, cmd_open, cmd_status
from .write import cmd_add, cmd_set


def main():
    ap = argparse.ArgumentParser(
        prog="archkit", description="專案登記表、文件清單與外寄前檢查"
    )
    ap.add_argument(
        "--version", action="version", version=f"archkit {plugin_version()}"
    )
    ap.add_argument("--root", help="專案根目錄（預設從目前資料夾往上找 archkit.json）")
    ap.add_argument("--config", help="改用這份設定檔（測試用）")
    ap.add_argument(
        "--today",
        type=datetime.date.fromisoformat,
        default=datetime.date.today(),
        help="把今天當成這一天",
    )
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("init", help="放一份起手設定檔與空的登記表")
    p.add_argument(
        "--layout", action="store_true", help="連建議的資料夾與 state file 一起建"
    )
    sub.add_parser("lint", help="檢查設定與登記表")
    sub.add_parser("status", help="階段、數字與卡點")
    p = sub.add_parser("open", help="列出還沒結的列")
    p.add_argument("register")
    p.add_argument("--to", help="只看對象含這個字的列")
    p = sub.add_parser("next-id", help="下一個可用編號")
    p.add_argument("register")
    p.add_argument("--count", type=int, default=1)
    p = sub.add_parser("add", help="加一列，編號自動給")
    p.add_argument("register")
    p.add_argument("pairs", nargs="*", metavar="欄=值")
    p = sub.add_parser("set", help="改某一列的欄位")
    p.add_argument("id")
    p.add_argument("pairs", nargs="*", metavar="欄=值")
    p = sub.add_parser("docs", help="這個專案要寫的文件與範本")
    p.add_argument("id", nargs="?", help="只看這一份：它引用的編號現在各是什麼狀況")
    p = sub.add_parser("refs", help="這幾個編號還被哪些文件、圖、登記表引用")
    p.add_argument("ids", nargs="+", metavar="編號")
    p = sub.add_parser("outbound", help="外寄前檢查內部用語")
    p.add_argument(
        "paths", nargs="*", help="只檢查這些檔案或資料夾（預設是 outbound.paths）"
    )
    p.add_argument(
        "--to",
        action="append",
        default=[],
        metavar="代號",
        help="收件的是哪一方（parties 的代號），可以給多次；加查那一方不能看到的字眼",
    )
    p = sub.add_parser("extract", help="把 docx/xlsx/pptx/drawio 抽成純文字")
    p.add_argument("path", help="要抽取文字的檔案路徑")
    p = sub.add_parser("playbooks", help="列出 playbook，或印出某一份")
    p.add_argument("name", nargs="?")
    p = sub.add_parser("config", help="印出實際生效的設定")
    p.add_argument("key", nargs="?", help="只看某一項，例如 facts.max_age_days")
    p.add_argument(
        "--explain",
        action="store_true",
        help="這個設定是什麼形狀、能不能加 key、改了會怎樣",
    )
    p.add_argument(
        "--set",
        action="append",
        default=[],
        metavar="key=值",
        help="改設定，驗過才寫入。key+=值 加進陣列，key-=值 從陣列移除",
    )
    p.add_argument(
        "--unset",
        action="append",
        default=[],
        metavar="key",
        help="把這一項從設定檔拿掉，回到預設值",
    )
    p.add_argument("--dry-run", action="store_true", help="只顯示會怎樣，不寫入")
    args = ap.parse_args()

    if args.cmd == "init":
        return cmd_init(args)
    if args.cmd == "extract":
        return cmd_extract(args)
    root = Path(args.root).resolve() if args.root else find_root(".")
    has_config = bool(root) and (args.config or (root / CONFIG_NAME).is_file())
    if args.cmd == "playbooks" and not has_config:
        return cmd_playbooks(None, None, args)
    if not has_config:
        print(
            f"找不到 {CONFIG_NAME}。在專案根目錄跑 archkit init，或用 --root 指過去。",
            file=sys.stderr,
        )
        return 2
    try:
        cfg = load_config(root, args.config)
    except ValueError as e:
        print(f"{CONFIG_NAME} 讀不了：{e}", file=sys.stderr)
        return 2
    fixing = args.cmd == "config" and (args.explain or args.set or args.unset)
    if (
        cfg["_shape"][0] and args.cmd != "lint" and not fixing
    ):  # 形狀不對的設定只讓 lint 與修設定的指令跑
        print(f"{CONFIG_NAME} 有問題，先修好：", file=sys.stderr)
        for e in cfg["_shape"][0]:
            print("  " + e, file=sys.stderr)
        return 2
    commands = {
        "lint": cmd_lint,
        "status": cmd_status,
        "open": cmd_open,
        "next-id": cmd_next_id,
        "add": cmd_add,
        "set": cmd_set,
        "docs": cmd_docs,
        "refs": cmd_refs,
        "outbound": cmd_outbound,
        "playbooks": cmd_playbooks,
        "config": cmd_config,
    }
    return commands[args.cmd](cfg, root, args)
