#!/usr/bin/env python3
"""archkit 的進入點。只用標準函式庫，Python 3.9 以上。程式在同一層的 archkit_lib/，指令清單見 archkit_lib/cli.py。

兩個 hook（guard、brief）每次工具呼叫或開 session 都會跑，所以在這裡直接分派，只載入各自需要的模組。
"""

import sys


def main():
    if len(sys.argv) > 1 and sys.argv[1] in ("guard", "brief"):
        try:
            if sys.argv[1] == "guard":
                from archkit_lib.guard import cmd_guard

                return cmd_guard()
            from archkit_lib.status import cmd_brief

            return cmd_brief()
        except Exception:  # hook 自己壞掉不該卡住整個 session
            return 0
    from archkit_lib.cli import main as run

    try:
        return run()
    except BrokenPipeError:  # 接在 | head 後面，對方先關了
        sys.stderr.close()
        return 0


if __name__ == "__main__":
    sys.exit(main())
