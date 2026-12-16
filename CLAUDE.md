# CLAUDE.md

在這個 repo 工作時的規則。archkit 是給解決方案架構師用的 Claude Code plugin，結構與用法見 `README.md`。

## 不能進這個 repo 的東西

這個 repo 之後可能公開。下列內容一律不放，測試資料與範例也一樣：

- 任何真實客戶、原廠窗口、同事的名字，以及真實的案名、案號
- 客戶文件、會議紀錄、架構圖的內容，即使只有片段
- 公司內部的範本、報價、人天、文件慣例
- 從某個專案資料夾直接複製過來的腳本（裡面通常寫死了客戶名，要先改成讀設定）

範例一律用編的名字：「範例銀行」「範例雲端」。

`private/denylist.txt`（不進版控）一行一個不能出現的詞，測試會拿它掃整個 repo。接到新案子，就把客戶與案子的名字加進去。

## 已經定案的設計

動手改之前先想清楚，這幾條是整個 plugin 的根本前提：

- **做的是流程，不是工具。** plugin 的價值在一件事怎麼從上一站走到下一站：問題 → 關鍵決策 → 決策 → 文件與圖 → 寄出，以及上游變了之後下游怎麼跟上。只做單一動作的工具（轉檔、估算、畫圖）由使用者自己接。
- **流程要走得回頭。** 答案會晚到、會跟原本想的不一樣，決策會被推翻。等不到答案就把假設寫下來先走（Q 的 `assumed`）；推翻決策是加一筆新的去取代舊的，舊的不回頭改（`replaces`）；哪些文件與圖要跟著改由指令算（`archkit refs`、`archkit docs <代號>`），不靠重讀一遍。
- **沒有一次做完這回事。** 每個 skill 做的是一輪：從上一輪留下的地方接著做，把現在定得下來的定下來，定不下來的留在登記表或文件裡（有編號、寫明在等誰），下一輪找得到。進度不留在對話裡。
- **plugin 與專案分開。** plugin 只放方法與工具，專案資料全部留在專案資料夾。專案裡只會多出 `archkit.json`、登記表，以及 agent 指引檔裡的一小段。
- **不附文件範本。** 範本屬於各公司，由使用者放進專案的 `templates/`。plugin 只提供「各類文件要回答哪些問題」的通用清單（`skills/write-doc/documents.md`）。
- **核心不分雲、不分產業、不分案型。** skill、指令與 agent 裡不寫死特定廠商做法；特定領域的經驗放進 `playbooks/` 或專案設定。各廠商官方來源清單集中放在 `skills/is-it-true/sources.md`。
- **playbook 只放問題與判斷。** 不寫產品事實（會過期），也不寫客戶內容。
- **讓設定配合既有檔案。** 既有專案的登記表不必改欄名或搬路徑，用 `archkit.json` 對應過去即可。
- **外寄永遠由人執行。** skill 只做檢查與判定，不代替使用者寄出。
- **會變的事集中進 `archkit.json`。** 因案而異的做法與會變動的狀態，skill 與指令一律從設定讀（`archkit config <key>`），不寫死在 skill 文字裡。
- **每份文件都有明確讀者。** 讀者定義在設定的 `readers`。正確是前提，讀得懂排第一；`cold-reader` 是檢驗可讀性的手段。
- **使用者講的話不是全都進設定。** 整個案子都成立、且有指令或檢查要讀的事才進設定；一段時間內有效的事進備忘（登記表 `N`，帶到期日）；拿不準就先進備忘。分流規則寫在 remember skill。
- **能不能設定，問指令不靠記憶。** 設定的形狀與影響寫在程式裡（`SCHEMA`、`EFFECTS`），skill 用 `archkit config --explain` 查詢、用 `--set` 修改，不在 skill 文字裡重抄欄位表。沒有程式會讀的 key 不收。
- **不只兩方。** 案子裡有幾方都寫在 `parties`；skill 文字一律寫「各方」「收件方」，不假設只有我方與客戶。
- **工具不內建。** 畫圖與官方文件查詢工具由使用者自行接上，plugin 只在設定裡記用哪一個；查官方文件優先用廠商的查詢工具（MCP）。

## 什麼時候加東西

- 一句話交代得清楚、agent 照做就做得好的事，不收成 skill。skill 只收順序、交接、判斷標準弄錯就會出事的流程。
- 一件事做過兩次、兩次做法一樣，才收成 skill 或指令。只做過一次的先記在 README 的「之後可能加的」。
- 同一條規則在 skill、agent 或文件裡寫到第二次，就 formalize（下一節）。
- 一個 skill 只管一件事。變長就把查閱用的內容搬到同資料夾的另一個檔案，從 `SKILL.md` 用連結指過去。

## Formalize：規則改成程式

skill 裡的一句話，模型可能跳過；程式每次都會跑。一條規則必須成立，就放到撐得住它的最強落點：

1. 指令讓錯誤做不出來（`add` 管欄數、`set` 不給改已經被取代的項目）
2. hook 擋下（唯讀範圍裡的檔案不給改）
3. `lint` 或指令的輸出指出來（`archkit docs <代號>` 的「放錯地方」）
4. skill 裡的一句話

formalize 一條規則時：

- **先找形狀。** 規則要看的東西（欄位、狀態、編號、引用落在哪一節）程式讀得到，才做得了。讀不到就先讓它被記成讀得到的樣子：事實的判定原本只是一欄文字，當成狀態之後才查得出誰引用了不成立的事實。
- **落點挑最強的那一級。** 做得到第 1 級就不停在第 3 級。
- **skill 裡那幾句刪掉。** 換成一句指到檢查結果的話（「『放錯地方』要是空的」）。規則只留在程式一處。
- **判斷不了的要講出來。** 檢查碰到看不懂的情況（整份沒有標題的檔案），在輸出裡列出是哪幾個，skill 才知道哪裡還得自己讀。靜靜跳過會被當成檢查過了。
- **寫清楚查的是形狀。** 檢查看的是引用落在哪一節，看不出一句話對不對。語意那一半留給 skill 或 agent（`doc-reviewer`）。
- **舊專案會多看到什麼，寫進 `CHANGELOG.md`。** 新檢查會讓既有專案多出提醒或數字。

這四種留成文字：

- **判斷。** 沒有檢查得出來的形狀：一句話是意見還是決議、是口頭還是書面。
- **程式看不到的事。** 人在 plugin 外面做的動作，例如寄出。
- **雜訊比抓到的多。** 「每一節都要對得到編號」做成檢查，封面與目錄都會被報出來。
- **要多一層或多一個工具才做得到，而現狀沒出過事。** 先留著，等模型真的跳過了再做。

## 寫 skill

- 繁體中文、台灣用語、口語。像在跟同事交代事情。
- `description` 是給模型判斷要不要用的：一句講做什麼，再列使用者實際會講的話。每一種情境寫一次。
- 開頭先接上一輪：上次留下什麼查得到就先查（`archkit docs <代號>`、`archkit open`、會議資料夾的 README），已經有的東西接著改，不重做。
- 步驟寫成編號清單，最後寫「做完的樣子」：這一輪收工的條件，一句檢查得出來。要求的是沒有東西掉在地上（「每一項都對得到編號，或列在還在等的清單」），不要求這一輪把整件事做完。
- 寫要做的事。「不要 X」換成「做 Y」；真的需要禁止的才寫禁止。
- 模型本來就會做的事不寫。每一句都要能改變它的行為。
- 每個 skill 結尾有「回報」：告訴使用者什麼、先講什麼。
- 會改登記表的 skill，先列出變更、等使用者確認再寫。TSV 一律用 `archkit add`、`archkit set` 寫。
- 一個 skill 需要另一個時，講名稱（「用 setup skill」），不寫跨資料夾的路徑。
- skill 裡不寫任何專案的事實，也不重抄 `archkit.json` 查得到的東西。
- skill 裡出現「每個專案可能不一樣」的數字、路徑、名稱、做法，就是該進設定的訊號：加一個設定欄位，skill 改成讀它。

## 改指令與 hook

- 只用 Python 標準函式庫。`scripts/archkit.py` 是進入點，程式在 `scripts/archkit_lib/`，一個模組管一件事：

  | 模組 | 管什麼 |
  | --- | --- |
  | `schema` | 設定的資料表：預設值、形狀、改了會怎樣、起手設定。只有資料 |
  | `config` | 找專案、讀設定、檢查形狀 |
  | `registers` | 讀寫登記表 |
  | `lint` | `archkit lint` |
  | `status` | `status`、`open`、`next-id`、SessionStart 的 `brief` |
  | `write` | `add`、`set` |
  | `trace` | 下游是誰：哪些檔案算下游、引用了哪些編號、每個編號還算不算數。只算不印 |
  | `downstream` | `refs`、`add` 與 `set` 寫完之後印的「下游」、`lint` 的下游提醒 |
  | `documents`、`outbound`、`extract`、`playbooks`、`settings`（與 `settings_spec`）、`init` | 各自同名的指令（`settings` 是 `archkit config`） |
  | `ooxml`、`docx`、`pptx`、`xlsx`、`odf` | `extract` 讀各種格式。`ooxml` 是 Office 三種格式共用的：照檔案自己的關聯表找部件 |
  | `guard` | PreToolUse hook |
  | `cli` | 參數與分派 |

- 新指令開新模組，在 `cli` 接上。模組之間只能單向相依；`schema`、`config`、`registers` 是底層，不依賴指令的模組。
- 兩個 hook 的入口直接在 `scripts/archkit.py` 分派，只載入自己需要的模組。`guard` 只能用到 `config` 與 `schema`。
- 檔案有長度上限（`tests/test_repo.py` 的 `SizeTest`）：Python 模組 300 行、`SKILL.md` 120 行。超過就拆，不調高上限。行數以 `ruff format` 排版之後為準。排版用 ruff 的預設值；檢查的規則寫死在 `ruff.toml`（基本規則加 import 排序），換 ruff 版本不會多出別的規則。
- 登記表的檔名、欄名、狀態值都從 `archkit.json` 讀，不寫死在程式裡。
- `archkit init` 寫進專案的只有 `STARTER_CONFIG`。新的設定欄位預設要能讓舊專案照常運作。
- 新增設定欄位要同步改六個地方：`schema.py` 的 `DEFAULT_CONFIG`、`SCHEMA`、`EFFECTS`（修改影響，`archkit config --explain` 會印出來），加上 `docs/config.md`、`examples/archkit.example.json`，以及讀取它的 skill 或指令。成組設定若需支援只寫部分子欄位，記得加進 `MERGE_KEYS`。
- hook 在沒有 `archkit.json` 的專案裡必須完全靜默，不做任何動作也不印任何輸出。
- hook 自身發生錯誤時預設放行，唯一例外是對外查詢：設定檔讀不了就擋下。
- 每個新指令與每條新檢查都要補測試。

## 改完要跑

```bash
ruff check --fix scripts tests
```

```bash
ruff format scripts tests
```

```bash
python3 -m unittest discover -s tests
```

```bash
claude plugin validate .
```

`tests/test_repo.py` 會檢查：每個 skill 的 `name` 與資料夾同名、連結指到的檔案存在、playbook 的格式、README 列的 skill 與 playbook 跟實際的一致、檔案長度、模組的相依方向、只用標準函式庫、denylist。

測試依範圍分檔（`test_lint`、`test_commands`、`test_write`、`test_trace`、`test_worklist`、`test_documents`、`test_config`、`test_outbound`、`test_extract`、`test_extract_sheets`、`test_guard`），共用的小專案在 `tests/support.py`，extract 的測試檔怎麼組在 `tests/extract_support.py`。

## 版本

`.claude-plugin/plugin.json` 的 `version`。新增 skill 或指令調第二碼，修正調第三碼。同時在 `CHANGELOG.md` 加一段。
