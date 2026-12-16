# 改了什麼

## 0.6.0

- **`is-it-true` 改名 `look-it-up`，多一個入口。** 原本第一步就要把內容拆成判斷得出真假的主張；只是想知道官網怎麼說的時候，等於要先替使用者編一個說法再去驗。現在先分兩種：只是想知道的，整理官網的重點、限制與沒提到的部分，不寫登記表；要寫進文件或講給其他方聽的，照原本的做法逐句查證、給判定、記進登記表。看不出是哪一種就先當成前者。
- `/archkit:is-it-true` 不能再用，改打 `/archkit:look-it-up`；直接用講的照常觸發。既有專案的設定、登記表與指引檔都不用改。
- 來源清單跟著搬到 `skills/look-it-up/sources.md`。

## 0.5.0

讓流程走得回頭。之前登記表只記得住往前走的事：問了、答了、定了。實際的案子是答案晚到、跟原本想的不一樣、決策被推翻，而上游變了之後哪些文件要跟著改，只能靠重讀一遍。

- **照假設先走。** Q 多一個狀態 `assumed`：還沒有答案，把假設寫在答覆欄先往下做。算還沒結；`status` 與開 session 的那一行會另外數出來；沒寫假設的內容 `lint` 會提醒。
- **取代，不回頭改。** 推翻決策是加一筆新的並寫 `replaces=D005`（關鍵決策是 `archkit set KD-07 取代=KD-02`），舊的那一筆不動，各處顯示成「被 D012 取代」。寫了不存在的編號或取代自己會擋下。既有專案的決策表沒有這一欄，第一次用到時自動補在最後。
- **下游由指令算。** `add`、`set` 讓某一項不算數（被取代、`dropped`、`取消`）或讓某個假設有了答案時，接著印出還引用它的文件、圖與還沒結的登記表列。新指令 `archkit refs <編號> ...` 在動手之前先看影響範圍。`lint` 多三種提醒：下游還引用著不算數的項目、還沒結的列掛在不算數的項目上、標了假設卻沒寫內容。
- **`archkit docs <代號>`：一份文件下一輪要做什麼。** 它引用的每個編號分成要改、可以補了、照假設寫的、還在等、要重查，再列出引用到哪一筆決策為止、之後還有哪幾筆沒被引用。`archkit docs` 的清單每一份多一段「要跟的」。Office 檔與 `.drawio` 先抽成文字再找編號。
- **skill 改成一輪一輪做。** `write-doc` 分成起稿、接著寫、要給人看之前三段：起稿時每一節標明依據的編號、照哪條假設、或在等哪一題；之後每一輪從 `archkit docs <代號>` 的單子接著做。`after-meeting` 多一節「會上推翻了之前的事」。`before-meeting` 把照假設先走的題目排最前面、改成確認題。`before-sending` 的「對定案」改用 `archkit docs <代號>`，修不完的記成會後事項。`where-are-we`、`remember`、`draw-it`、`setup` 寫進專案的那一段、`doc-reviewer` 跟著改。
- **「定了才進文件」改成查得出來。** 這條規則原本在四個地方各寫一次，都靠人讀。`archkit docs <代號>` 現在看每個引用落在哪一節，多一堆「放錯地方」：還沒定的項目寫在待定事項與前提假設以外的章節、照假設寫的沒列進前提假設。兩節的標題用字在 `writing.assumption_headings`、`writing.pending_headings`。
- **事實的判定是狀態。** F 的 `verdict` 欄當狀態用：還沒填算還沒查完；文件引用到不成立、文件互相矛盾、查不到的事實，歸在「要改」，`lint` 也會提醒；判定寫了不認得的字會提醒。
- **被取代的項目不給改。** `archkit set` 碰到已經被取代的編號會擋下，並指到現行的那一筆。
- `after-meeting`：會上沒確認的事記成待確認事項（有編號、寫明問誰），不另外留一段文字。
- 登記表的定義多四個 key：`assumed`、`answer`、`void`、`replaces`（見 `docs/config.md`）。自己定義 `registers` 的專案沒寫就是沒有這個功能，其餘照常。
- `CLAUDE.md` 多三條定案的設計：做的是流程不是工具、流程要走得回頭、沒有一次做完這回事。
- 修：指令接在 `| head` 後面，對方先關掉管線時不再印出一長串錯誤。
- `ruff.toml` 把檢查的規則寫死。新版 ruff 的預設規則變多，`ruff check --fix` 會改到沒要動的檔案。

## 0.4.3

把對外這一段的網路收進來：CDN、入口防護、出狀況時的排查。不綁任何一家廠商。

- 新增三份 playbook：`cdn-delivery`（掛上 CDN：網域與 DNS、憑證、回源、快取、切換與退回）、`edge-security`（WAF、DDoS、bot、API 防護：觀察期、誤擋、白名單前移）、`cdn-incident`（CDN 後面的服務出狀況：重現、分層、留證據、報修單）。地端與雲端的私有連線仍是 `hybrid-network`。
- `skills/is-it-true/sources.md` 多一節「不屬於任何廠商的」：RFC、IANA 登記表、WHATWG、CA/Browser Forum、OWASP 的入口，以及 RFC 狀態怎麼看。
- `is-it-true` 與 `fact-checker`：主張講的是通訊協定本身時，依據是標準文件；「協定這樣規定」與「這家產品這樣做」拆成兩句各自查。事實登記表的 `maturity` 欄，協定標準填 RFC 的狀態。
- `playbook` skill 的觸發情境加上 CDN、WAF 與 CDN 出狀況。
- 修測試：`brief` 在專案外靜默的那一條不再繼承外面的 stdin；外面是開著的管線時整輪測試會卡住。

## 0.4.2

重寫 `archkit extract`，抽出來的內容要跟打開檔案看到的一致：

- 各個部件照檔案自己的關聯表（`.rels`）找，不從檔名猜。pptx 的投影片照簡報裡的順序、備忘掛在對的那一張；xlsx 的工作表名稱與順序照活頁簿的登記。找不到關聯表才退回照檔名排，並且印提醒。
- pptx：標題排在最前面，表格一列一行，SmartArt 與圖表的文字也抽；隱藏的投影片會標出來；頁碼與日期的欄位不算內容。
- xlsx：空的儲存格會留位置，欄位對得上表頭；日期印成 `YYYY-MM-DD`、百分比印成 `7%`、`0.30000000000000004` 這種浮點尾巴會收掉；公式沒有存結果時印公式本身；隱藏的工作表會標出來；注音不算內容。
- docx：標題依樣式加上 `#`，清單加上 `- `；儲存格裡的表格、內容控制項裡的段落、文字方塊（只印一次）、註腳、章節附註、頁首頁尾都抽；追蹤修訂裡刪掉與搬走的字不算；定位點的設定不再變成多餘的 tab。
- ODF：儲存格裡的表格不重複輸出，追蹤修訂與註解不算，ods 的空格重複次數有上限，odt 的頁首頁尾也抽。
- drawio：有自訂屬性的圖形（`<object label>`）也抽；另外列出誰連到誰、線上寫了什麼。
- 抽不到或沒把握的事印在 stderr，不混進內容：有幾張圖片、順序或名稱是不是猜的、哪張工作表找不到內容。
- 壞掉的檔案會明講：加了密碼或舊版二進位格式、找不到主文件、帶 DTD 的 XML 都回 2，不再印出空白當成功。
- 多認幾種副檔名：範本（`.dotx`、`.potx`、`.xltx`）與播放檔（`.ppsx`）。
- 程式拆成 `ooxml`（共用）、`docx`、`pptx`、`xlsx`、`odf` 五個模組。

## 0.4.1

修 0.4.0 的寫入、同步與守門：

- `archkit set` 改 Markdown 登記表時，找欄位的規則跟讀取一致：略過程式碼區塊與 HTML 註解，行尾的註解會留著。之前會改到區塊裡的範例那一行。
- 關聯同步兩個方向都做：改 Markdown 那邊的關聯欄（`archkit set KD-01 關聯=…`）會回頭改 TSV 那邊；另一邊那一節還沒有關聯欄就補一行；同步不了會印提醒，不再靜靜跳過。
- 日期欄改回可以寫「待定」「TBD」這類文字；只有看起來是日期卻寫錯的（`2030-02-30`、`2030/3/5`）才擋。
- `guard` 的 Bash 檢查改成逐段拆字來看：認得寫在迴圈與條件裡（`do`、`then`）、接在 `sudo`、`env`、`xargs`、`sh -c` 後面、帶路徑的連外程式；引號裡的 `|curl`、`(aws)` 與開頭是網址的行不再誤判。指令再長也是線性時間。
- `bin/archkit.cmd` 會把 Python 的結束碼傳回去；之前裝了 `py` 的機器上永遠回 0。這一條還沒在 Windows 上實測。
- 測試的子行程不繼承外面的 stdin，讀 stdin 的指令不會卡住。

## 0.4.0

補齊寫入防呆、雙向關聯同步、Office 純文字抽取與 Bash 外連守門：

- `archkit extract <檔案>`：新指令，以純標準函式庫抽取 `.docx`（段落與表格）、`.pptx`（投影片與備忘）、`.xlsx`（工作表與儲存格）、ODF 與壓縮 `.drawio` 的可讀純文字；專案外也能執行，供 `cold-reader`、`doc-reviewer` 與 `after-meeting` 直接讀取 Office 檔。
- `archkit add` / `archkit set`：驗證日期欄（`due`/`date`/`recheck`）須以 `YYYY-MM-DD` 開頭；對不在已知狀態集合裡的值印出拼寫提醒；`archkit set` 支援直接修改既有 Markdown 登記表小節欄位（如 `KD-01` 的狀態）；更新 `links` 欄位（如 `Q` 的 `blocks`）時自動雙向同步目標 Markdown 登記表的關聯欄。
- `guard`（PreToolUse hook）：新增 `Bash` 外連命令（`curl`、`wget`、`gh`、`glab`、`az`、`aws`、`gcloud` 等）的保密詞檢查，僅比對命令位置，不誤攔本機指令與參數。
- 新增 `bin/archkit.cmd` 支援 Windows 執行。

## 0.3.3

強化外寄檢查、守門、agent 權限、設定指令與 `setup` 輕量開工流程：

- `archkit outbound`：不存在的路徑改回傳錯誤（不再靜默通過）；同檔回報全部命中（每處上限 10 筆）；掃描 Office XML 屬性與 `.rels`、支援壓縮格式 `.drawio`；自動偵測未接受的追蹤修訂、殘留註解與作者／公司檔案屬性；修正路徑正規化與僅設 `withhold` 時的判定。
- 三個 agent（`cold-reader`、`doc-reviewer`、`fact-checker`）在 frontmatter 硬性限制 `tools`／`disallowedTools`，並由 `test_repo.py` 驗證；`is-it-true` 派 `fact-checker` 時帶入 `tools.docs` 與官方網域，`write-doc`／`before-sending` 改傳純文字或原始 Markdown 給 `cold-reader`。
- `guard` 新增 `internal_tools` 本機白名單、擴充預設 `external_tools`，並在 `archkit.json` 損壞時保守封鎖未知 `mcp__.*`。
- `archkit config` 拆出 `settings_spec.py` 維持模組行數上限；新增陣列移除語法 `key-=值`、支援陣列索引查詢、目標為字串欄位時保留純數字案號。
- `lint` 與登記表：編號正則右邊界改為 `(?![A-Za-z0-9])`、跳過唯讀檔與 Markdown 程式碼區塊／HTML 註解、驗證 `registers` 正則合法性、TSV 改原子寫入、`AI` 補上預設狀態 `open`、`init --layout` 遵循自訂 `state_file`、`brief` 支援 stdin `cwd`。
- `setup` 改為預設輕量接軌（先收手邊隨筆／信件、1～2 輪建好保密詞與起手設定，其餘用到再補），完整清單移至 `skills/setup/full-setup.md`；並釐清 `setup`/`remember`、`where-are-we`/`playbook` 觸發邊界。

## 0.3.2

畫圖分三層：

- `draw-it`：看圖畫完要去哪裡。臨時的簡單圖直接在對話裡用 Mermaid 畫；要留存當筆記的用草圖的工具；完整、要匯出或進文件的用正式的圖的工具。
- `tools.diagram`、`tools.sketch` 可以填 `mermaid`，沒接畫圖工具的專案也能畫。
- `archkit outbound` 會讀 Mermaid 原始檔（`.mmd`、`.mermaid`）。
- marketplace 補上 description。
- 授權定為 MIT：加上 `LICENSE`，`plugin.json` 填 `license`。
- skill、agent、playbook、README 與設定說明的用字整理過一輪，行為不變。

## 0.3.1

整理結構，指令與 hook 的行為不變：

- `scripts/archkit.py` 從一支 1576 行的程式拆成進入點加 `scripts/archkit_lib/` 的 13 個模組，一個模組管一件事。兩個 hook 只載入自己需要的模組。
- 測試依範圍拆成六個檔，共用的小專案搬到 `tests/support.py`。
- 新的結構測試：Python 模組 300 行、`SKILL.md` 120 行的上限；模組的相依方向；只用標準函式庫。
- setup skill 的搬檔規則搬到 `moving.md`。
- 所有 Python 檔用 `ruff format` 的預設值排版，`ruff check` 零問題；`ruff.toml` 多開 import 排序的檢查。

## 0.3.0

用講的記事情與改設定：

- 新的 skill `remember`：使用者講了一件之後還要算數的事，先分流再決定落點。只有這一次的不記；一段時間內有效的進備忘；整個案子成立且有指令要讀的才改設定；決定與問題進登記表。拿不準就先進備忘。
- 第六份登記表 `N`（備忘），選用：記錄一段時間內有效的約束或提醒，帶到期日。仍有效的每次開 session 都會列出來；過了到期日還標成有效的，`lint` 會提醒重新確認。
- 改設定的流程：能改的先驗證再寫入；現有欄位表達不了的，先判斷有沒有必要，再給替代做法。
- `archkit config --explain [key]`：說明設定的型別、能不能自訂 key、合併規則與修改後的影響。問到不認得的欄位會列出同一層認得的 key，並猜測是不是打錯字。
- `archkit config --set key=值`、`key+=值`、`--unset key`、`--dry-run`：先在副本上改，型別不對或導致 `lint` 新增錯誤就不寫入，並列出問題項目；archkit 不認得的欄位同樣不寫入。
- 設定檔壞掉時，`config --explain` 與 `--set` 仍可正常執行，方便直接修復。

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
