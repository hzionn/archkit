# CLAUDE.md

在這個 repo 工作時的規則。archkit 是給解決方案架構師用的 Claude Code plugin，結構與用法見 `README.md`。

## 不能進這個 repo 的東西

這個 repo 之後可能公開。下列內容一律不放，測試資料與範例也一樣：

- 任何真實客戶、原廠窗口、同事的名字，以及真實的案名、案號
- 客戶文件、會議紀錄、架構圖的內容，即使只有片段
- 公司內部的範本、報價、人天、文件慣例
- 從某個專案資料夾直接複製過來的腳本（裡面通常寫死了客戶名，要先改成讀設定）

範例一律用編的名字，例如「範例銀行」。

## 什麼時候加東西

- 一件事做過兩次、兩次做法一樣，才收成 skill 或指令。只做過一次的先記在 README 的「之後可能加的」。
- 能用程式檢查或擋下的規則，寫進 `scripts/archkit.py` 或 hook，不要只寫成 skill 裡的一句話。
- 一個 skill 只管一件事。變長就拆。

## 寫 skill

- 用繁體中文、台灣用語、口語。像在跟同事交代事情，不用寫成規格書。
- `description` 寫清楚什麼時候該用，放使用者實際會講的話。
- 講判斷的依據，不只列步驟。使用的人要能理解為什麼這樣做。
- 會改登記表的 skill，一律先列出變更、等使用者確認再寫。
- skill 裡不寫任何專案的事實。專案的事實在專案自己的資料夾。

## 改指令與 hook

- `scripts/archkit.py` 只用 Python 標準函式庫，維持單一檔案。
- 登記表的檔名、欄名、狀態值都從 `archkit.json` 讀，不寫死在程式裡。
- hook 在沒有 `archkit.json` 的專案裡必須什麼都不做。
- hook 自己出錯時放行，唯一的例外是對外查詢：設定檔讀不了就擋下。
- 改完跑 `python3 -m unittest discover -s tests -v` 和 `claude plugin validate .`。
- 設定欄位有增減，同步改 `docs/config.md` 與 `examples/archkit.example.json`。

## 版本

`.claude-plugin/plugin.json` 的 `version`。新增 skill 或指令調第二碼，修正調第三碼。
