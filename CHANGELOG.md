# 改了什麼

## 0.3.1

整理結構，指令與 hook 的行為不變：

- `scripts/archkit.py` 從一支 1576 行的程式拆成進入點加 `scripts/archkit_lib/` 的 13 個模組，一個模組管一件事。兩個 hook 只載入自己需要的模組。
- 測試依範圍拆成六個檔，共用的小專案搬到 `tests/support.py`。
- 新的結構測試：Python 模組 300 行、`SKILL.md` 120 行的上限；模組的相依方向；只用標準函式庫。
- setup skill 的搬檔規則搬到 `moving.md`。
- 所有 Python 檔用 `ruff format` 的預設值排版，`ruff check` 零問題；`ruff.toml` 多開 import 排序的檢查。

## 0.3.0

用講的記事情與改設定：

- 新的 skill `remember`：使用者講了一件之後還要算數的事，先分流再決定放哪。只有這一次的不記；一段時間內有效的進備忘；整個案子都成立且有指令要讀的才改設定；決定與問題進登記表。拿不準先進備忘。
- 第六份登記表 `N`（備忘），選用：一段時間內有效的事，帶到期日。還有效的每次開 session 都會列出來；過了到期日還標成有效的，`lint` 提醒去確認。
- 改設定的部分：能改的驗過再改；設定表達不了的，先判斷有沒有必要，再給替代做法。
- `archkit config --explain [key]`：每個設定的形狀、能不能自己加 key、合併規則、改了會怎樣。問到不認得的欄位會說同一層認哪些，並猜是不是打錯字。
- `archkit config --set key=值`、`key+=值`、`--unset key`、`--dry-run`：在副本上改，型別不對或 `lint` 會多出錯誤就不寫入，並列出是哪幾項；archkit 不認得的欄位也不寫入。
- 設定壞掉時，`config --explain` 與 `--set` 照樣能跑，可以用來修。

## 0.2.0

新的 skill：

- `setup`：把專案接上 archkit。先看資料夾，再問，寫之前給使用者看過。可以對應既有的資料夾，也可以幫忙調整結構。
- `write-doc`：先認讀者，再依公司範本與登記表寫文件，寫完派冷讀者讀一次。plugin 不附範本，只有各類文件要回答哪些問題的通用清單。
- `draw-it`：架構圖與草圖。工具由設定指定。
- `before-sending`：寄出去之前的檢查與判定。
- `playbook`：把某類案子該問的事對進登記表，或把經驗收成新的 playbook。

新的 agent：`doc-reviewer`（獨立複核要給外部的文件）、`cold-reader`（扮演目標讀者第一次讀）。

新的指令：

- `archkit add`、`archkit set`：寫 TSV 登記表，編號與欄數由指令處理。
- `archkit docs`：文件清單與範本、原始檔、產出的狀態。
- `archkit outbound`：掃要寄出去的檔案裡有沒有內部用語，讀得懂 docx、xlsx、pptx。
- `archkit playbooks`：列出或印出 playbook。
- `archkit init --layout`：連建議的資料夾與現況檔一起建。
- `archkit config`：印出實際生效的設定。
- `archkit --version`。

`archkit.json` 成為專案的設定檔，會變的事都收進來：

- 新欄位：`language`、`stage`、`stages`、`next`、`parties`、`vendors`、`history`、`readers`、`writing`、`terminology`、`templates_dir`、`documents`、`playbooks`、`outbound`、`facts`、`tools`、`diagrams`。舊的 `archkit.json` 不用改。
- 設定有形狀檢查：型別不對時，除了 `lint` 之外的指令都會拒絕執行並列出問題；打錯的欄位名是提醒。
- `parties` 可以寫任意多方，每一方有代號、名稱、角色與不能看到的字眼（`withhold`）。文件多了 `to`（寄給哪幾方），`archkit outbound --to <代號>` 照收件方加查。舊寫法照樣能用。
- `external_tools` 改成加在預設清單後面，不再整組取代。
- 第五份登記表 `F`（查證過的事實），選用。超過 `facts.max_age_days` 天沒重查的，`lint` 會列出來。

其他：

- 附五份 playbook：`multi-party`、`regulated-industry`、`data-platform`、`hybrid-network`、`genai-app`。
- `lint` 多檢查設定：階段、文件放錯資料夾、找不到的 playbook、不認得的 key、不該出現的用語。
- `archkit init` 寫進專案的設定只剩專案自己的欄位；已經有 `archkit.json` 時照設定建登記表。
- SessionStart hook：在 archkit 專案裡開 session 時給一行現況。
- 原本四個 skill 改寫：加上做完的條件，寫登記表改用指令。
- `skills/is-it-true/sources.md`：三家雲端廠商的官方文件查詢工具（MCP）、官方來源、推出階段的名稱，逐一確認過。查證時先用查詢工具。
- repo 的結構測試與 denylist 掃描。

## 0.1.0

骨架：`where-are-we`、`before-meeting`、`after-meeting`、`is-it-true` 四個 skill，`fact-checker` agent，`archkit lint`、`status`、`open`、`next-id`、`init`，保密與唯讀的 PreToolUse hook。
