# CLAUDE.md

archkit 是給解決方案架構師用的 Claude Code plugin。結構與用法見 `README.md`，這裡只寫動手改之前要知道的規則。

## 不能進這個 repo 的東西

這個 repo 是公開的，推上去就收不回來。下列內容一律不放，測試資料與範例也一樣：

- 真實的客戶、原廠窗口、同事的名字，以及案名、案號
- 客戶文件、會議紀錄、架構圖的內容，片段也算
- 公司內部的範本、報價、人天、文件慣例
- 從專案資料夾直接複製過來的腳本（通常寫死了客戶名，先改成讀設定）

範例用編的名字：「範例銀行」「範例雲端」「範例原廠」。接到新案子，就把客戶與案子的名字加進 `private/denylist.txt`（不進版控，一行一個詞），測試會拿它掃整個 repo。

## 定案的設計

- **做的是流程，不是工具。** 價值在一件事怎麼從上一站走到下一站：問題 → 關鍵決策 → 決策 → 文件與圖 → 寄出。轉檔、估算、畫圖、查官方文件的工具由使用者自己接，設定裡只記用哪一個。
- **流程走得回頭。** 等不到答案就把假設寫下來先走（`assumed`）；推翻決策是加一筆新的取代舊的（`replaces`），舊的留著不改；哪些文件與圖要跟著改由指令算（`archkit refs`、`archkit docs <代號>`）。
- **一輪一輪做。** 每個 skill 從上一輪留下的地方接著做，定不下來的留在登記表或文件裡，有編號、寫明在等誰。進度不留在對話裡。
- **外寄永遠由人執行。** skill 只檢查與判定。
- **每份文件都有明確讀者**（設定的 `readers`）。正確是前提，讀得懂排第一。
- **不只兩方。** 各方寫在 `parties`；skill 文字一律寫「各方」「收件方」。
- **plugin 放方法，專案放資料。** 專案裡只會多出 `archkit.json`、登記表，以及 agent 指引檔裡的一小段。文件範本屬於各公司，放專案的 `templates/`；plugin 只列各類文件要回答哪些問題（`skills/write-doc/documents.md`）。
- **核心不分雲、不分產業、不分案型。** 特定領域的經驗放 `playbooks/`，只寫問題與判斷，不寫會過期的產品事實。各廠商的官方來源集中在 `skills/look-it-up/sources.md`。
- **因案而異、會變動的事都從 `archkit.json` 讀**（`archkit config <key>`）。skill 裡出現「每個專案可能不一樣」的數字、路徑、名稱、做法，就加一個設定欄位，改成讀它。沒有 skill 或指令會讀的 key 不收。
- **設定的形狀與影響只寫在程式裡**（`SCHEMA`、`EFFECTS`）。skill 用 `archkit config --explain` 查、用 `--set` 改，不重抄欄位表。
- **讓設定配合既有檔案。** 既有專案的登記表不改欄名、不搬路徑，用 `archkit.json` 對應過去。
- **使用者講的話先分流。** 整個案子都成立、而且有 skill 或指令會讀的進設定；一段時間內有效的進備忘（登記表 `N`，帶到期日）；拿不準先進備忘。細節在 remember skill。

## 什麼時候加東西

- 做過兩次、兩次做法一樣，才收成 skill 或指令。只做過一次的記在 README 的「之後可能加的」。
- skill 只收順序、交接、判斷標準弄錯就會出事的流程。一句話交代、agent 就做得好的事不收。
- 一個 skill 只管一件事。查閱用的內容搬到同資料夾的另一個檔案，從 `SKILL.md` 用連結指過去。

## Formalize：規則改成程式

文字模型可能跳過，程式每次都會跑。同一條規則在 skill、agent 或文件裡寫到第二次，就放到做得到的最強一級：

1. 指令讓錯誤做不出來（`add` 管欄數、`set` 不給改已經被取代的項目）
2. hook 擋下（唯讀範圍裡的檔案）
3. `lint` 或指令的輸出指出來（`archkit docs <代號>` 的「放錯地方」）
4. skill 裡的一句話

做的時候：

- 規則要看的東西程式讀不到，就先讓它被記成讀得到的樣子：事實的判定從一欄文字改當狀態，才查得出誰引用了不成立的事實。
- skill 裡那幾句換成一句指到檢查結果的話（「『放錯地方』要是空的」），規則只留在程式一處。
- 檢查看不懂的情況（整份沒有標題的檔案）在輸出裡列出來；靜靜跳過會被當成檢查過了。
- 檢查只看形狀，例如引用落在哪一節。一句話對不對，留給 skill 或 agent。
- 既有專案會因此多看到哪些提醒，寫進 `CHANGELOG.md`。

這四種留成文字：要靠判斷的（一句話是意見還是決議）；程式看不到的（人在外面寄出）；雜訊比抓到的多的（每一節都要有編號，封面與目錄也會被報）；要多一層或多一個工具才做得到、而現狀沒出過事的。

## 寫 skill

- 繁體中文、台灣用語、口語，像在跟同事交代事情。
- `description` 給模型判斷要不要用：一句講做什麼，再列使用者實際會講的話，每一種情境寫一次。
- 開頭先接上一輪：查得到的先查（`archkit docs <代號>`、`archkit open`、會議資料夾的 README），已經有的接著改。
- 步驟寫成編號清單。每一段流程最後寫「做完的樣子」：這一輪收工的條件，一句檢查得出來，要求的是沒有東西掉在地上（「每一項都對得到編號，或列在還在等的清單」）。
- 整份結尾寫「回報」：告訴使用者什麼、先講什麼。
- 每一句都要能改變模型的行為，它本來就會做的不寫。寫要做的事；真的需要禁止的才寫禁止。
- 會改登記表的 skill，先列出變更、等使用者確認，再用 `archkit add`、`archkit set` 寫。
- 需要另一個 skill 時講名稱（「用 setup skill」），不寫跨資料夾的路徑。

## 改指令與 hook

- Python 3.9 以上，只用標準函式庫。進入點是 `scripts/archkit.py`，程式在 `scripts/archkit_lib/`，一個模組管一件事，管什麼寫在第一行（`head -n 1 scripts/archkit_lib/*.py`）。新指令開新模組，在 `cli` 接上。
- 模組之間單向相依，`schema`、`config`、`registers` 在最底層。hook 常常跑，載入要少：`guard` 只用 `config` 與 `schema`，`brief`（在 `status`）多一個 `registers`。
- hook 在沒有 `archkit.json` 的專案裡完全靜默。hook 自己出錯就放行；唯一的例外是對外查詢，設定檔讀不了或形狀不對就擋下。
- 登記表的檔名、欄名、狀態值都從 `archkit.json` 讀。
- 新增設定欄位要同步改六處：`schema.py` 的 `DEFAULT_CONFIG`、`SCHEMA`、`EFFECTS`，`docs/config.md`，`examples/archkit.example.json`，以及讀它的 skill 或指令。預設值要讓舊專案照常運作；新專案一開始就要看到的才放 `STARTER_CONFIG`；可以只寫部分子欄位的加進 `MERGE_KEYS`。
- 檔案超過長度上限（`tests/test_repo.py` 的 `SizeTest`）就拆，上限不調高。
- 每個新指令與每條新檢查都補測試，放進同範圍的 `tests/test_*.py`。測試用的小專案在 `tests/support.py`。

## 改完要跑

```bash
ruff check --fix scripts tests
ruff format scripts tests
python3 -m unittest discover -s tests
claude plugin validate .
```

## 版本

新增或改名 skill、指令調第二碼，其他調第三碼。三處一起改：`.claude-plugin/plugin.json` 的 `version`、`CHANGELOG.md` 加一段、`README.md` 的「目前是」。
