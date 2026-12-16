# archkit.json

專案的設定檔，放在專案根目錄。每個專案不一樣的事、以及會隨時間變動的事都集中在這裡，所有 skill 與指令統一從這裡讀。

- 只寫這個專案自己的設定，沒寫的欄位沿用預設值。
- `archkit config` 印出實際生效的完整設定（含預設值）；`archkit config facts.max_age_days` 可單獨查看一項。
- `archkit init` 會產生起手設定；`/archkit:setup` 會逐項確認後幫你填好。
- 完整設定範例見 [examples/archkit.example.json](../examples/archkit.example.json)。
- 之後要改設定，直接用 `/archkit:remember` 講需求，或自己下指令。暫時性的事不進設定，記成備忘（登記表 `N`）：

| 指令 | 做什麼 |
| --- | --- |
| `archkit config --explain [key]` | 說明該設定的型別、能不能自訂 key、合併規則與修改後的影響；不帶 key 列出全部 |
| `archkit config --set key=值` | 在副本上修改並驗證，通過才寫入。值優先當 JSON 解析，不是 JSON 就當字串；可重複指定多個 |
| `archkit config --set key+=值` | 追加進陣列；若該陣列原本沒寫過，會從目前生效的預設清單往上加 |
| `archkit config --set key-=值` | 從陣列移除單一項目；移除暫時加入的保密詞或 `withhold` 時用 |
| `archkit config --unset key` | 從設定檔移除該欄位，恢復預設值 |
| `--dry-run` | 只顯示改前改後、影響範圍與新增提醒，不寫入檔案 |

`--set` 的回傳碼：`0` 表示已寫入；`1` 表示會弄壞設定（型別不符或導致 `lint` 新增錯誤），未寫入；`3` 表示 archkit 不認得該欄位，未寫入。透過指令寫入時，檔案會自動以兩格縮排重新排版。

**合併規則。** 最上層的 key 只要有寫，就會整組取代預設值（例如自行定義 `registers` 時，要把所有會用到的登記表一併列出）。例外是以下六組：`next`、`writing`、`facts`、`tools`、`diagrams`、`outbound`，只寫其中幾個子欄位時，其餘沿用預設值。另一個例外是 `external_tools`：自己填的項目會附加在預設清單後面，預設的不會被拿掉。

**形狀檢查。** 設定型別不對（例如該是陣列卻寫成字串）時，除了 `archkit lint` 之外的所有指令都會拒絕執行並列出錯誤；不認得的欄位名則視為提醒，多半是打錯字。

## 這個案子

| key | 預設 | 意思 |
| --- | --- | --- |
| `language` | `zh-TW` | 文件與登記表用的語言。skill 寫東西時照這個 |
| `stages` | 售前、簽約、啟動、設計、建置、驗收、交接 | 這個專案的階段名稱與順序。公司的說法不同就改這裡 |
| `stage` | 空 | 目前階段，要是 `stages` 裡的一個 |
| `next` | 空 | 下一個時間點：`date`（`YYYY-MM-DD`）與 `what`。`status` 與開 session 的那一行會顯示還有幾天；過期了 `lint` 會提醒 |
| `parties` | `{}` | 這個案子有哪幾方、各自是什麼角色，見下 |
| `vendors` | `[]` | 用到哪幾家廠商的產品，例如 `["Azure"]`。查證時用來決定找哪一家的官方來源 |
| `history` | `folders` | 變更歷史怎麼留：`folders`（版本資料夾與歸檔）或 `git`。是 `folders` 時 skill 不會提議用 git |
| `state_file` | `README.md` | 記「目前狀態」的檔案。專案只該有一個地方寫現況 |
| `meetings_dir` | `meetings` | 會議資料夾。一場會一個子資料夾 `YYYY-MM-DD_<名稱>` |

`parties` 的 key 是各方的代號。`us` 是我方、`customer` 是客戶，這兩個代號固定；其他方的代號自己取，幾方都可以（原廠、代理商、合作廠商、客戶的另一個單位）。每一方：

| 欄位 | 意思 |
| --- | --- |
| `name` | 文件裡用的簡稱 |
| `role` | 這一方在案子裡的角色，自由填寫，例如「原廠」「代理商」「經銷與導入」 |
| `withhold` | 不能讓這一方看到的字眼。`archkit outbound` 檢查給這一方的檔案時會加查 |

```json
"parties": {
  "us": {"name": "範例雲端", "role": "經銷與導入"},
  "customer": {"name": "範例銀行", "role": "客戶"},
  "vendor": {"name": "原廠", "role": "原廠", "withhold": ["報價", "折扣"]},
  "disti": {"name": "範例代理", "role": "代理商", "withhold": ["客戶預算"]}
}
```

只有兩方時可以寫簡短的：`{"us": "範例雲端", "customer": "範例銀行"}`。舊寫法的 `"others": ["原廠"]` 還認得，代號就是名稱本身。

## 寫給誰、怎麼寫

| key | 預設 | 意思 |
| --- | --- | --- |
| `readers` | `{}` | 這個案子的文件會給哪幾種人看，見下 |
| `writing.people` | `roles` | 文件裡提到人：`roles`（用角色）或 `names`（用名字） |
| `writing.rules` | `[]` | 專案自己的寫作規則，一條一句。write-doc 會照著寫 |
| `writing.assumption_headings` | `["前提", "假設"]` | 文件裡「前提假設」那一節，標題會出現的字。公司範本的標題不一樣就改這裡 |
| `writing.pending_headings` | `["待定", "待確認", "未定"]` | 文件裡「待定事項」那一節，標題會出現的字 |
| `terminology` | `{}` | 不要出現的寫法與該用的寫法，例如 `{"甲方": "範例銀行"}`。`lint` 會把出現的地方列成提醒；唯讀範圍裡的檔案不檢查 |

`readers` 的 key 是讀者的代號，文件的 `readers` 欄用它。每一位：

| 欄位 | 意思 |
| --- | --- |
| `who` | 是誰：哪一方、什麼角色 |
| `party` | 是哪一方的人：`parties` 的代號。選填；寫了的話，`lint` 會對文件的收件方 |
| `knows` | 已經懂什麼、不懂什麼 |
| `wants` | 讀文件是為了決定什麼、做什麼 |
| `voice` | 用詞與形式的偏好 |

```json
"readers": {
  "customer-it": {
    "who": "客戶資訊單位的網路與系統工程師",
    "party": "customer",
    "knows": "熟地端網路與既有系統，第一次用這朵雲",
    "wants": "知道自己要配合做什麼、哪天前要做完",
    "voice": "產品與設定名稱用官方英文；步驟用編號"
  }
}
```

## 文件與 playbook

| key | 預設 | 意思 |
| --- | --- | --- |
| `templates_dir` | `templates` | 公司範本放哪裡。archkit 不附範本 |
| `documents` | `[]` | 這個專案要寫的文件，見下 |
| `playbooks` | `[]` | 掛上的 playbook。寫 plugin 附的名稱（`archkit playbooks` 列得出來），或專案裡的路徑（`playbooks/ours.md`） |

`documents` 的每一項：

| 欄位 | 必填 | 意思 |
| --- | --- | --- |
| `id` | 是 | 短代號，不能重複 |
| `name` | 是 | 文件名稱 |
| `sharing` | 是 | `external`（會給對方）或 `internal`（不外流） |
| `to` | | 寄給哪幾方：`parties` 的代號。`archkit outbound` 會照這裡加查各方的 `withhold`。外部不只一方時，對外文件沒寫會提醒 |
| `readers` | | 給誰看：`readers` 裡的代號，第一個是主要讀者。對外文件沒寫會提醒；寫了沒定義的代號是錯誤 |
| `stage` | | 哪個階段要交 |
| `template` | | 範本的路徑。指到的檔案不存在時 `lint` 會提醒 |
| `source` | | 原始檔的路徑 |
| `output` | | 產出放哪裡。內部文件的產出放在外寄範圍裡是錯誤；對外文件的產出不在外寄範圍裡是提醒 |
| `build` | | 從原始檔產出檔案的指令。沒有就是直接編輯產出檔 |
| `version` | | 現行版本，例如 `v0.3` |
| `status` | | 自由填寫，例如「草稿」「已寄出」 |

同一份內容有對外版與內部版時，登記成兩項。給客戶的版本與給原廠的版本內容不同時，也登記成兩項，`to` 各寫各的。

## 保密與外寄

| key | 預設 | 意思 |
| --- | --- | --- |
| `confidential_terms` | `[]` | 保密詞。對外查詢的內容出現任何一個就擋下，不分大小寫 |
| `external_tools` | 網頁搜尋與各家文件查詢工具 | 工具名稱含這些字串的算「對外」。新接的搜尋工具寫在這裡，會加在預設清單後面 |
| `internal_tools` | `[]` | 工具名稱含這些字串的視為本機或內部工具，即使符合 `external_tools` 也不攔保密詞（設定檔損壞時不生效） |
| `readonly` | `[]` | 唯讀範圍。符合的檔案如果已經存在就不給改；在裡面新增檔案可以 |
| `outbound.paths` | `["deliverables/*"]` | 會寄出去的東西放哪裡。`archkit outbound` 不給路徑時掃這些 |
| `outbound.internal_terms` | `[]` | 出現在外寄檔案裡就代表內部資訊外流的字眼，例如「人天」「毛利」。對所有收件方都查。是空的話 `archkit outbound` 會拒絕判定通過 |

路徑樣式裡的 `*` 會跨資料夾：`inbound/*` 涵蓋底下所有層。

`archkit outbound` 查兩層字眼：`outbound.internal_terms`（誰都不能看），加上收件方的 `withhold`（那一方不能看）。收件方怎麼決定：指令有給 `--to <代號>` 就用它；沒給的話，檔案落在某份文件的 `output` 或 `source` 底下，就用那份文件的 `to`。

## 查證

| key | 預設 | 意思 |
| --- | --- | --- |
| `facts.dir` | `research` | 查證筆記放哪裡 |
| `facts.max_age_days` | `30` | 查過的事實幾天後要重查。事實登記表裡超過的列，`lint` 會提醒 |

## 工具

archkit 不內建這些工具，只記這個專案用哪一個。臨時的簡單圖不看這裡，draw-it 直接在對話裡用 Mermaid 畫。

| key | 預設 | 意思 |
| --- | --- | --- |
| `tools.diagram` | 空 | 正式的圖（完整、要匯出或進文件）用什麼畫，例如 `next-ai-drawio` |
| `tools.sketch` | 空 | 草圖（要留存當筆記）用什麼畫，例如 `excalidraw`。沒接畫圖工具就填 `mermaid`，把原始碼存成檔案 |
| `tools.docs` | `{}` | 每家廠商的官方文件用哪個工具查，例如 `{"Azure": "Microsoft Learn MCP"}`。沒寫的廠商照 is-it-true 的來源清單 |
| `diagrams.dir` | `diagrams` | 圖的工作檔放哪裡 |
| `diagrams.snapshots` | `diagrams/baselines` | 給外部看過的版本留底放哪裡。建議加進 `readonly` |
| `diagrams.style` | 空 | 這個專案對圖的樣式要求，一句話 |

## 登記表

| key | 預設 | 意思 |
| --- | --- | --- |
| `registers` | 六份，見下 | 登記表的定義 |
| `links` | Q 的 `blocks` 欄 ↔ KD 的「關聯」欄 | 兩份登記表之間要互相對得上的關聯 |
| `scan` | `["**/*.md", "**/*.tsv"]` | `lint` 會到這些檔案裡找「指到不存在的編號」與不該出現的用語 |
| `ignore` | `["archived/*", "templates/*", ".git/*"]` | 不掃的路徑 |
| `ignore_refs` | `[]` | 長得像編號但不是的字，例如 `D365` |

`registers` 的 key 是登記表的代號（例如 `Q`），用在 `archkit open Q`、`archkit add Q`。副檔名是 `.md` 的當成 Markdown 登記表，其他當成 TSV。

預設的六份：

| 代號 | 檔案 | 記什麼 |
| --- | --- | --- |
| `D` | `tracking/decisions.tsv` | 定了的事 |
| `Q` | `tracking/questions.tsv` | 還不知道、要去問的事。有特別意義的狀態值：`new`（還沒問出去）、`assumed`（照假設先走）、`answered`、`dropped`（不問了）；中間的狀態自己取 |
| `AI` | `tracking/actions.tsv` | 會後要做的事 |
| `KD` | `tracking/key-decisions.md` | 要對方點頭的關鍵決策 |
| `F` | `tracking/facts.tsv` | 查證過的產品事實。選用：沒有這個檔案不算錯。`verdict` 欄是它的狀態：還沒填算還沒查完；`不成立`、`文件互相矛盾`、`查不到` 算不能用的事實。既有的表用別的字，就把 `registers.F` 的 `closed`、`void` 改成那些字 |
| `N` | `tracking/notes.tsv` | 備忘：一段時間內有效的事，欄位是 `note`、`why`、`since`、`until`、`status`（有效、失效）。選用 |

既有的專案把 `path` 與欄名指到原本的檔案就好，不用改檔案。

| 欄位 | 必填 | 意思 |
| --- | --- | --- |
| `path` | 是 | 檔案路徑，相對於專案根目錄 |
| `id` | 是 | 編號的正規表示式，例如 `Q\\d{3}`、`KD-\\d{2}` |
| `id_col` | | TSV 的編號欄名，預設 `id` |
| `heading` | | Markdown 登記表每一項的標題前綴，預設 `### `，標題寫成 `### KD-01 標題` |
| `title` | | 當標題顯示的欄。Markdown 登記表不填就用標題文字 |
| `status` | | 狀態欄。沒有這一欄的登記表不分是否結案 |
| `closed` | | 哪些狀態值算結案。TSV 採完全比對；Markdown 狀態是一句話，採開頭比對 |
| `unasked` | | 哪些狀態值算「還沒問出去」。`archkit add` 沒指定狀態時用第一個 |
| `assumed` | | 哪些狀態值算「還沒有答案，照寫下來的假設先走」。算還沒結；`status` 會另外數出來，文件引用到時歸在「照假設寫的」 |
| `answer` | | 答覆欄。狀態是 `assumed` 時這一欄寫假設的內容，沒寫 `lint` 會提醒 |
| `void` | | 哪些狀態值算「已經不算數」（不問了、取消了）。通常也要列在 `closed` 裡 |
| `replaces` | | 「這一項取代了誰」的欄名（Markdown 登記表是欄位名）。取代關係只寫在新的那一項，舊的不改；被取代的項目算已經不算數。TSV 還沒有這一欄時，第一次用到會自動補在最後 |
| `to` | | 對象欄（要問誰） |
| `owner` | | 負責人欄 |
| `due` | | 期限欄，值須以 `YYYY-MM-DD` 開頭才會納入逾期計算；還沒定可以寫「待定」這類文字 |
| `date` | | 日期欄。`status` 會列出最近五筆；`archkit add` 沒指定日期時自動填今天 |
| `recheck` | | 查證日期欄。超過 `facts.max_age_days` 天或未填日期的項目，`lint` 會提醒 |
| `optional` | | 設為 `true` 時，檔案不存在不算錯誤 |
| `default_status` | | `archkit add` 未指定狀態時自動填入的預設值 |
| `remind` | | 設為 `true` 時，該登記表作為專案備忘：尚未失效的項目每次開 session 都會列出；過了 `due` 日期時，`lint` 會提醒確認還算不算數（沒填日期不提醒） |

事實登記表的欄：`id`、`claim`（主張）、`verdict`（判定）、`source`（官方 URL）、`maturity`（GA 或 Preview；協定標準填 RFC 的狀態）、`checked`（查證日期）、`tested`（有沒有實測）、`used_in`（用在哪份文件）、`note`。

Markdown 登記表的欄位寫成清單：

```markdown
### KD-01 正式環境建在既有租戶的新訂閱

- **決策**：……
- **狀態**：提案
- **關聯**：Q001、Q015
```

`links` 的一項：

```json
{"from": "Q", "col": "blocks", "to": "KD", "field": "關聯"}
```

意思是：Q 每一列的 `blocks` 欄列出它卡住的 KD；KD 每一項的「關聯」欄列出卡住它的 Q。兩邊要一致。`status` 也用它算「哪個 KD 被最多還沒結的 Q 卡住」。

### 已經不算數的項目與它的下游

一項「已經不算數」有兩種：狀態是 `void` 列的值，或被另一項的 `replaces` 欄指到。預設值：

| 代號 | `assumed` | `void` | `replaces` |
| --- | --- | --- | --- |
| `D` | | | `replaces` 欄 |
| `Q` | `assumed` | `dropped` | |
| `AI` | | `dropped` | |
| `KD` | | `取消` | 「取代」欄位 |
| `F` | | `不成立`、`文件互相矛盾`、`查不到` | |

自己定義 `registers` 的專案，這幾個 key 沒寫就是沒有這個功能，其餘照常。要用就在那份登記表的定義裡加上，欄名指到既有的欄即可。

下游是「還會再改、又寫了編號的檔案」：`documents` 每一份的 `source`（不存在才看 `output`）、`diagrams.dir`（`diagrams.snapshots` 除外）、`state_file`。符合 `readonly` 或 `ignore` 的檔案、登記表自己，都不算。Office 檔與 `.drawio` 會先抽成文字再找編號。

- `archkit refs <編號> ...`：這幾項現在的狀況，以及還被哪些下游與還沒結的登記表列引用。
- `archkit docs <代號>`：這份文件引用的每個編號，分成要改（不算數了）、放錯地方、可以補了（問題有答案）、照假設寫的、還在等、要重查（事實過了 `facts.max_age_days`）；再列出它引用到哪一筆決策為止、之後還有哪幾筆沒被引用。
- 「放錯地方」看引用落在哪一節：還沒定的項目出現在「待定事項」「前提假設」以外的地方，或照假設先走的問題沒有出現在「前提假設」。這兩節靠標題認（`writing.assumption_headings`、`writing.pending_headings`，子標題算在上一層裡）；Markdown 看 `#`，Word 看標題樣式。整份沒有標題的檔案不判斷，指令會講是哪幾個檔。
- 已經被取代的項目，`archkit set` 不給改。
- `archkit add`、`archkit set` 寫完之後，這次的變動讓哪一項不算數、或讓哪個假設有了答案，會接著印「下游」。

## lint 檢查什麼

錯誤（回傳碼 1）：

- `archkit.json` 的型別不對
- 登記表檔案不存在（`optional` 的除外）、表頭缺欄、某一列的欄數跟表頭不同
- 編號重複，或不符合 `id` 的樣式
- `scan` 範圍裡引用了不存在的編號
- `links` 兩邊對不上
- `stage` 不在 `stages` 裡；`history`、`writing.people` 寫了不認得的值；`next.date` 不是日期
- `documents` 缺 `id` 或 `name`、`id` 重複、`sharing` 寫錯、`stage` 不在 `stages` 裡、`readers` 或 `to` 寫了沒定義的代號、內部文件寫了外部的收件方、內部文件的產出放在外寄範圍
- `readers` 的 `party` 寫了沒定義的代號
- `playbooks` 列了找不到的 playbook

提醒（不影響回傳碼）：

- 編號跳號
- 還沒結案的項目缺負責人或期限（該登記表有設這兩欄才檢查）
- 有逾期項目
- 事實超過效期未重查，或缺少查證日期
- 備忘已過到期日卻仍標為有效
- 文件、圖或現況檔還引用著已經不算數的項目（被取代、取消、不問了）
- 還沒結的列透過 `links` 掛在已經不算數的項目上
- 狀態是照假設先走，卻沒寫假設的內容
- 出現 `terminology` 列出的禁用寫法
- `next` 的日期已經過去
- 對外文件沒填讀者；讀者定義沒填 `who`
- 外部不只一方時，對外文件沒填收件方；文件指定的讀者不屬於任何收件方
- `documents` 指到的範本不存在；對外文件的產出落在外寄範圍之外
- `archkit.json` 出現不認得的欄位
