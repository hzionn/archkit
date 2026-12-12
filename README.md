# archkit

給解決方案架構師用的 Claude Code plugin。管的是每個案子都在重複的事：把專案資料夾整理起來、開會前要問什麼、開完會要記什麼、現在卡在哪、文件怎麼寫給對的人看、圖怎麼畫、寄出去之前查什麼、這句產品事實到底是不是真的。

不分哪一朵雲、哪個產業、哪一類案子。特定類型案子的經驗放在 playbook，要用才掛。

目前是 0.3.1。

## 裡面有什麼

| 東西 | 怎麼叫 | 做什麼 |
| --- | --- | --- |
| 接上專案 | `/archkit:setup` | 看過資料夾之後，問幾個問題、寫好 `archkit.json` 與登記表。可以從零開，也可以對應既有的資料夾或幫忙調整結構 |
| 現在到哪了 | `/archkit:where-are-we` | 讀登記表與現況檔，講出卡點與該先做的三件事 |
| 開會前 | `/archkit:before-meeting` | 依對象挑題、改寫成對方答得出來的問法，出對外版議程與內部版準備 |
| 開完會 | `/archkit:after-meeting` | 把筆記或逐字稿分成決議、答案、新問題、會後事項，給你看過再寫進登記表 |
| 寫文件 | `/archkit:write-doc` | 先認讀者，再依公司範本與登記表寫 SOW、設計文件這類文件；寫完派冷讀者讀一次。也回答這個階段該寫哪些 |
| 畫圖 | `/archkit:draw-it` | 架構圖、網路圖、資料流、草圖。先列元件與連線，畫完看成品、對文字、留底 |
| 寄出去之前 | `/archkit:before-sending` | 最後一關：內部用語、沒定案的承諾、出處、讀不讀得懂、產出檔本身 |
| 記下來 | `/archkit:remember` | 你講了一件之後還要算數的事，它先分流：暫時的記成有到期日的備忘，整個案子都成立且有指令要讀的才改 `archkit.json`，決定與問題進登記表 |
| 這是真的嗎 | `/archkit:is-it-true` | 一句主張對到原廠官方文件：URL、日期、GA 或 Preview |
| playbook | `/archkit:playbook` | 把某類案子該問的事對進登記表，或把自己的經驗收成新的 playbook |
| `fact-checker` | 由 is-it-true 派出 | 一次查一句，不知道你希望的答案 |
| `doc-reviewer` | 由 before-sending 派出 | 沒參與撰寫的複核者，只拿到文件與登記表，找矛盾與沒依據的承諾 |
| `cold-reader` | 由 write-doc、before-sending 派出 | 扮演文件的目標讀者第一次讀，回報讀到什麼、哪裡看不懂 |
| `archkit` 指令 | 見下 | 登記表、文件清單、外寄檢查，純 Python 標準函式庫 |
| hook | 自動 | 對外查詢帶到保密詞就擋；唯讀範圍裡已存在的檔案不給改；session 開始時給一行現況 |

不用記 skill 名稱，直接講「幫我開一個新案子」「幫我準備禮拜一的會」「剛開完會，這是逐字稿」「這份可以寄了嗎」就會觸發。

## plugin 在哪裡、專案裡會多什麼

archkit 裝在專案資料夾外面，一份 plugin 給所有案子用。專案資料夾裡只會多三樣：

- `archkit.json`：這個專案的設定檔。每個專案不一樣的事、會隨時間變的事都在這裡，skill 與指令從這裡讀。見下面「archkit.json 管什麼」。
- 登記表：預設放在 `tracking/`，既有的專案可以指到原本的檔案。
- `CLAUDE.md` 或 `AGENTS.md` 裡一小段 `## archkit`。

沒有 `archkit.json` 的資料夾，archkit 的 hook 完全不會動作。

資料夾結構由你決定。`/archkit:setup` 會先看資料夾現在的樣子，再給三種做法：空資料夾就建一套建議的結構；已經有結構就不搬檔案，讓設定去配合；想整理的話，它會列出「舊路徑 → 新路徑」，你說好才搬。

## archkit.json 管什麼

| 類別 | 欄位 |
| --- | --- |
| 這個案子 | `language`、`stage`（與可改的 `stages`）、`next`（下一個時間點）、`parties`（有哪幾方、各自的角色、各自不能看到的字眼）、`vendors`、`history`（變更歷史靠資料夾版本還是 git） |
| 寫給誰、怎麼寫 | `readers`（每一種讀者是誰、懂什麼、要什麼、用詞）、`writing`（提到人用角色或名字、專案的寫作規則）、`terminology` |
| 文件 | `documents`（每份：對外或內部、寄給哪幾方、給誰看、範本、原始檔、產出、建置指令、版本、狀態）、`templates_dir` |
| 保密與外寄 | `confidential_terms`、`external_tools`、`readonly`、`outbound` |
| 查證 | `facts`（多久要重查、筆記放哪） |
| 工具 | `tools`（正式的圖、草圖、各廠商的文件查詢工具）、`diagrams`（圖放哪、留底放哪、樣式） |
| 登記表 | `registers`、`links`、`scan`、`ignore`、`ignore_refs` |
| 其他 | `state_file`、`meetings_dir`、`playbooks` |

沒寫的欄位用預設值。`archkit config` 印出實際生效的值，`archkit config facts.max_age_days` 只看一項。`archkit lint` 會檢查設定的形狀與內容：型別不對、打錯的欄位名、文件指到沒定義的讀者、過期的下一個時間點。

狀態變了（階段往前、文件出新版、換工具）就改 `archkit.json`，其他地方不用跟著改。

**用講的就好，但不是每句話都進設定。** 直接講要什麼，`/archkit:remember` 會先看這件事會維持多久、有沒有指令要照著做：

| 你說的 | 放哪 |
| --- | --- |
| 「這份先用條列」 | 不記，照做 |
| 「這週先不要寄東西給客戶」 | 備忘，帶到期日 |
| 「報價定案前，給客戶的文件不能出現金額」 | 設定，加一則備忘寫明定案後拿掉 |
| 「多一家代理商」 | 設定 |
| 「決定走單一專線」 | 決策登記表 |

拿不準是暫時還是長期，先進備忘。

進設定的那一類：

- 先問指令這個設定能不能改、改了會怎樣（`archkit config --explain`），不靠記憶。
- 能改的：試跑給你看改前改後與副作用，再寫入。會讓別的地方報錯的，指令不寫入並列出要一起改的項目。
- 設定表達不了的：先判斷有沒有必要（有沒有指令或檢查要讀它）。沒必要就當紀錄放別處；有必要就給替代做法，並把需要 plugin 支援的部分列成一條需求。

## 安裝

從 GitHub 裝（repo 是私有的時候，這台機器的 git 要有權限讀它）：

```bash
claude plugin marketplace add hzionn/archkit
```

或是從本機的 clone 裝，改完馬上能試：

```bash
claude plugin marketplace add ~/DEVs/archkit
```

兩種擇一，接著：

```bash
claude plugin install archkit@archkit
```

需要 Python 3.9 以上（`python3` 在 PATH 上）。

skill 會跑 `archkit` 指令，Claude Code 每次都會問你要不要執行。想少按幾次，可以自己在專案的權限設定裡允許 `archkit` 開頭的指令。

裝好之後，在專案資料夾裡開 Claude Code，講「把這個專案接上 archkit」。

## 文件範本

archkit 不附任何文件範本。SOW、WBS、設計文件的章節與條款每家公司都不同，範本也常常不能公開。

做法是把公司的範本放進專案的 `templates/`，在 `archkit.json` 的 `documents` 記下哪份文件用哪個範本。`/archkit:write-doc` 會照範本的章節寫；沒有範本時，它會先問一次，再用通用的章節起草並標明「未套公司範本」。

`templates/` 預設是唯讀的：範本本身不改，要用就複製出去。

## 登記表

archkit 預設六份登記表。名稱、路徑、欄位都可以在設定裡改。

| 代號 | 記什麼 | 預設檔案 |
| --- | --- | --- |
| D | 已經做的決定與原因 | `tracking/decisions.tsv` |
| Q | 還沒有答案的事：要問誰、不問會卡住什麼 | `tracking/questions.tsv` |
| AI | 會後事項：誰、做什麼、哪天前 | `tracking/actions.tsv` |
| KD | 要對方點頭的關鍵決策，以及各自帶來的限制與義務 | `tracking/key-decisions.md` |
| F | 查證過的產品事實：主張、判定、官方 URL、GA 或 Preview、查證日期、有沒有實測 | `tracking/facts.tsv` |
| N | 備忘：一段時間內有效的事，帶到期日。專案的記憶 | `tracking/notes.tsv` |

先後順序是 Q（不知道的事）→ KD（選項與後果）→ D（定了）→ 文件與圖。文件引用產品事實時寫 F 的編號；超過 `facts.max_age_days` 天沒重查的，`lint` 會列出來。F 與 N 是選用的，沒有這個檔案不算錯。

還有效的備忘，每次開 session 都會列出來；過了到期日還標成有效的，`lint` 會提醒去確認。

## 指令

| 指令 | 做什麼 |
| --- | --- |
| `archkit init [--layout]` | 放一份起手設定與空的登記表；`--layout` 連建議的資料夾一起建。已經存在的檔案不動 |
| `archkit lint` | 檢查設定與登記表：欄數、重複編號、指到不存在的編號、兩邊對不上的關聯、不該出現的用語、放錯資料夾的文件 |
| `archkit status` | 階段、各登記表的數字、被卡最多的決策、逾期的事 |
| `archkit open Q [--to 對象]` | 列出還沒結的列 |
| `archkit add Q 欄=值 ...` | 加一列。編號、欄數、預設狀態與日期由指令處理 |
| `archkit set Q012 欄=值 ...` | 改某一列的欄位，印出改了什麼 |
| `archkit next-id Q` | 下一個可用編號 |
| `archkit docs` | 這個專案要寫的文件：範本、原始檔、產出各在不在 |
| `archkit outbound [--to 代號] [路徑 ...]` | 外寄前檢查：有沒有內部用語、有沒有不能給收件方看的字眼。讀得懂 docx、xlsx、pptx 與文字檔 |
| `archkit playbooks [名稱]` | 列出 playbook，或印出某一份 |
| `archkit config [key]` | 印出實際生效的設定，含預設值 |
| `archkit config --explain [key]` | 這個設定是什麼形狀、能不能自己加 key、改了會怎樣 |
| `archkit config --set key=值` | 改設定：先驗過，會弄壞就不寫入。`key+=值` 加進陣列，`--unset key` 拿掉，`--dry-run` 只看不寫 |

設定檔的欄位在 [docs/config.md](docs/config.md)，範例在 [examples/archkit.example.json](examples/archkit.example.json)。

## playbook

核心不綁任何雲或產業；特定類型案子的經驗寫成 playbook。一份 playbook 是一張清單：該先問的事、通常要做的選擇、常見的坑。裡面只有問題與判斷，沒有產品事實。

plugin 附的：

| 名稱 | 什麼案子 |
| --- | --- |
| `multi-party` | 客戶、原廠、我方三方一起談 |
| `regulated-industry` | 金融、醫療、公部門這類受監管的客戶 |
| `data-platform` | 資料平台、分析與報表 |
| `hybrid-network` | 地端與雲端互通、私有連線 |
| `genai-app` | 生成式 AI：問答、RAG、agent |

這五份是從一個案子整理出來的起點，用過會再改。

自己的 playbook 放在專案的 `playbooks/`，或公司自己的地方，在 `archkit.json` 的 `playbooks` 用路徑掛上。格式照附的任何一份。

## 搭配的工具

archkit 不內建這些工具；`/archkit:setup` 會看 session 裡有哪些，記進 `archkit.json` 的 `tools`。

| 用途 | 工具 | 備註 |
| --- | --- | --- |
| 查 Azure 與 Microsoft 的官方文件 | Microsoft Learn MCP Server | 端點 `https://learn.microsoft.com/api/mcp` |
| 查 AWS 的官方文件與區域可用性 | AWS MCP Server | |
| 查 Google 的官方文件 | Developer Knowledge MCP server | 需要 API key 或登入；沒接就直接開文件網頁 |
| 正式的架構圖 | next-ai-drawio MCP（draw.io） | |
| 討論用的草圖 | Excalidraw | |

各家官方來源的細節在 [skills/is-it-true/sources.md](skills/is-it-true/sources.md)。

## 幾個原則

- **plugin 放做法與工具，專案資料夾放資料。** 這個 repo 裡沒有任何客戶的名字、文件、設定，也沒有公司的範本。
- **核心不分雲、不分產業。** 特定的東西進 playbook 或專案設定。
- **用過兩次才收進來。** 只做過一次的事先不要抽成 skill。
- **能用程式擋的就不要只寫成規則。** 保密和唯讀是 hook，登記表一致性、用語、設定的形狀、過期的事實是 `lint`，內部資訊外流是 `outbound`，TSV 的欄數是 `add` 與 `set`。
- **對客戶講的事實要有出處。** 讀過文件不等於測過，兩種分開標。
- **正確是前提，讀得懂排第一。** 每份文件先決定給誰看；同一件事給不同的人，用詞與觀點都不同。
- **會變的事寫進設定。** skill 裡不寫死專案的做法，從 `archkit.json` 讀。
- **定了才進文件。** 還沒定的事進待定事項。
- **AI 寫的東西，寫進登記表之前人要看過。** 會改登記表的 skill 都先列出變更、等確認。寄出去這個動作永遠是人做。

## hook 與檢查擋不到的地方

- 守門只看 `Write`、`Edit` 這類檔案工具，用 shell 指令改檔不會被擋。
- 保密詞與內部用語都是字串比對。換個寫法、縮寫或譯名就比不到，清單要自己列齊。
- 哪些工具算「對外」看 `external_tools` 的設定，新接的搜尋工具要自己加進去。
- `outbound` 讀不了 PDF 與圖片，會把這些檔案列出來請你自己看。

## 開發

```bash
python3 -m unittest discover -s tests
```

```bash
claude plugin validate .
```

第一次 clone 之後跑一次，讓 commit 前自動跑測試：

```bash
git config core.hooksPath .githooks
```

測試會檢查 repo 的結構，也會拿 `private/denylist.txt`（不進版控，一行一個詞）裡的詞掃過所有檔案。把不能出現在這個 repo 的名字寫在那裡。

程式在 `scripts/archkit_lib/`，一個模組管一件事（`scripts/archkit.py` 只是進入點）；測試依範圍分檔。檔案有長度上限，超過測試會擋，該拆就拆。

在這個 repo 工作的規則見 [CLAUDE.md](CLAUDE.md)，改了什麼見 [CHANGELOG.md](CHANGELOG.md)。

## 之後可能加的

等第二次用到再做：架構版本快照、Markdown 轉 docx、WBS 與人天估算、架構圖函式庫、變更申請；進入建置期之後是測試證據、驗收、交接。公司自己的範本與文件慣例不放這個 repo。
