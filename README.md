# archkit

給解決方案架構師用的 Claude Code plugin，專門處理每個專案都在重複的顧問與交付工作：整理專案資料夾、盤點現況與卡點、會前準備提問、會後拆解決議與待辦、依目標讀者寫文件與畫圖、外寄前最後把關，以及查證產品事實到底是不是真的。

核心不分雲端廠商、不分產業，也不假設案子只有甲乙雙方。特定類型案子的經驗收在 playbook，需要時才掛上去。

目前是 0.6.0。

## 裡面有什麼

| 功能 | 怎麼叫 | 做什麼 |
| --- | --- | --- |
| 接上專案 | `/archkit:setup` | 先看資料夾與你手邊的隨筆／信件，1～2 輪先建好保密守門與起手設定就開工；讀者、文件清單與工具等用到再補，成案時也可一次配齊 |
| 現在到哪了 | `/archkit:where-are-we` | 讀登記表與現況檔，兩分鐘內講出目前卡點與最該先做的三件事 |
| 開會前 | `/archkit:before-meeting` | 依與會對象挑題、改寫成對方答得出來的問法，產出對外版議程與內部版準備 |
| 開完會 | `/archkit:after-meeting` | 把筆記、逐字稿或口述拆成決議、答案、新問題、會後事項與關鍵決策變動；會上推翻了之前的事，連要跟著改的文件與圖一起列出來，經確認再寫進登記表 |
| 寫文件 | `/archkit:write-doc` | 一輪一輪寫 SOW、設計文件等：第一輪認讀者、套範本、每一節標明依據或在等什麼；之後每一輪從「上游變了哪些」接著寫。要給人看之前派冷讀者試讀，也回答現階段該寫哪些文件 |
| 畫圖 | `/archkit:draw-it` | 畫架構圖、網路圖、資料流與草圖：先列元件與連線，畫完驗成品、對文字、留底 |
| 寄出去之前 | `/archkit:before-sending` | 外寄最後一關：檢查內部用語、收件方保密界線、未定案承諾、事實出處、可讀性與產出檔本身 |
| 記下來 | `/archkit:remember` | 收到之後還要算數的事先分流：暫時的記成帶到期日備忘、整個案子成立且有指令讀取的才改 `archkit.json`、決定與問題進登記表 |
| 去查一下 | `/archkit:look-it-up` | 查原廠官方文件。只想知道官網怎麼說：整理重點、限制與官網沒提到的部分；要寫進文件或對外講的：逐句查證，給判定、URL、查證日期、GA 或 Preview 狀態 |
| playbook | `/archkit:playbook` | 把特定案型該問的事對照進登記表，或把實戰經驗整理成新的 playbook |
| `fact-checker` | 由 look-it-up 派出 | 一次只查一句主張，不知情背景與期待答案，避免確認偏誤 |
| `doc-reviewer` | 由 before-sending 派出 | 未參與撰寫的獨立複核者，只看文件與登記表，專抓前後矛盾與無依據的承諾 |
| `cold-reader` | 由 write-doc、before-sending 派出 | 扮演目標讀者第一次讀文件，回報讀到的重點與看不懂的地方 |
| `archkit` 指令 | 見下 | 登記表讀寫、一致性檢查、文件清單、外寄掃描與設定管理，純 Python 標準函式庫 |
| hook | 自動執行 | 對外查詢帶到保密詞立即攔截；唯讀範圍內既有檔案不給修改；開 session 時帶出現況與有效備忘 |

不用背 skill 名稱，直接講「幫我開一個新案子」「幫我準備禮拜一的會」「剛開完會，這是逐字稿」「這份可以寄了嗎」就會自動觸發。

## plugin 裝在哪裡、專案裡會多什麼

archkit 安裝在專案資料夾外面，一份 plugin 供所有案子共用。專案資料夾裡只會多出三樣東西：

- `archkit.json`：這個專案的設定檔。所有因案而異、會隨時間變動的事都集中寫在這裡，skill 與指令統一從這裡讀取（見下方「archkit.json 管什麼」）。
- 登記表：預設放在 `tracking/`，既有專案可以直接指到原本的檔案，不必搬動。
- `CLAUDE.md` 或 `AGENTS.md` 裡一小段 `## archkit` 指引。

沒有 `archkit.json` 的資料夾，archkit 的 hook 完全不會動作。

資料夾結構由你決定。`/archkit:setup` 會先看過資料夾，再提供三種做法：空資料夾就建一套建議結構；已經有結構就不搬檔案，讓設定去配合現況；想重新整理的話，它會先列出「舊路徑 → 新路徑」對照，你同意才動手。

## archkit.json 管什麼

| 類別 | 欄位 |
| --- | --- |
| 這個案子 | `language`、`stage`（與可自訂的 `stages`）、`next`（下一個時間點）、`parties`（參與各方、各自角色與不能看到的字眼）、`vendors`、`history`（變更歷史靠資料夾版本或 git）、`state_file`、`meetings_dir` |
| 寫給誰、怎麼寫 | `readers`（每種讀者是誰、屬於哪一方、懂什麼、要什麼、用詞偏好）、`writing`（提到人用角色或名字、專案寫作規則）、`terminology` |
| 文件與 playbook | `documents`（每份文件的對外/內部屬性、收件方、讀者、範本、原始檔、產出、建置指令、版本、狀態）、`templates_dir`、`playbooks` |
| 保密與外寄 | `confidential_terms`、`external_tools`、`readonly`、`outbound` |
| 查證 | `facts`（查證效期天數、筆記目錄） |
| 工具與畫圖 | `tools`（正式圖、草圖、各廠商官方文件查詢工具）、`diagrams`（圖檔目錄、留底目錄、樣式要求） |
| 登記表 | `registers`、`links`、`scan`、`ignore`、`ignore_refs` |

沒寫的欄位會沿用預設值。`archkit config` 會印出實際生效的設定，`archkit config facts.max_age_days` 可單獨查一項。`archkit lint` 則檢查設定的形狀與內容：型別錯誤、打錯的欄位名、文件指到未定義的讀者或收件方、以及已過期的時間點。

專案狀態有變動（階段推進、文件出新版、換工具）時只改 `archkit.json`，其他地方不必跟著改。

**用講的就好，但不是每句話都該進設定。** 直接開口說需求，`/archkit:remember` 會先判斷這件事會維持多久、有沒有指令要照著執行，再決定落點：

| 你說的 | 放哪裡 |
| --- | --- |
| 「這份先用條列寫」 | 不記，這次照做就好 |
| 「這週先不要寄東西給客戶」 | 備忘，帶到期日 |
| 「報價定案前，給客戶的文件不能出現金額」 | 設定，外加一則備忘註明定案後拿掉 |
| 「這個案子多了一家代理商」 | 設定 |
| 「決定走單一專線」 | 決策登記表 |

拿不準是暫時還是長期，一律先進備忘。

判定要進設定的事，會照三步處理：

- 先問指令能不能設、改了會怎樣（`archkit config --explain`），不憑記憶猜。
- 能改的：先 `--dry-run` 給你看改前改後與副作用，確認再寫入。會讓其他地方報錯的變更，指令會拒絕寫入並列出需要一起改的項目。
- 現有設定欄位表達不了的：先判斷有沒有必要（有沒有指令或檢查要讀它）。沒必要就當紀錄放別處；有必要就先給替代做法，並把需要 plugin 擴充的部分列成一條需求。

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
| `N` | 備忘：一段時間內有效的約束或提醒，帶到期日 | `tracking/notes.tsv` |

資訊流動的順序是 Q（未知事項）→ KD（選項與取捨）→ D（定案）→ 文件與圖。文件引用產品事實時標註 F 編號；超過 `facts.max_age_days` 天未重查的項目，`lint` 會列出來提醒。F 與 N 為選用，沒有檔案不算錯。

### 流程會回頭

案子不會照順序走完：答案晚到、跟原本想的不一樣，決策被推翻。這三件事登記表都記得下來，下游是誰由指令算。

| 發生什麼 | 怎麼記 | 之後 |
| --- | --- | --- |
| 等不到答案，先照假設走 | `archkit set Q012 status=assumed answer="假設的內容"` | 還算沒結，`status` 會另外數出來；文件引用它時歸在「照假設寫的」，要列進前提假設 |
| 假設有了答案 | `archkit set Q012 status=answered answer="…"` | 指令接著印出照這個假設寫的文件與圖 |
| 推翻之前的決定 | `archkit add D decision="…" replaces=D005`；關鍵決策是 `archkit set KD-07 取代=KD-02` | 舊的那一筆不改（`archkit set` 會擋），顯示成「被 D012 取代」；還引用它的文件與圖，指令當場列出來，`lint` 之後每次提醒 |
| 一題不問了、一項關鍵決策取消了 | 狀態改成 `dropped`、`取消` | 同上 |

`archkit docs <代號>` 把一份文件引用的編號分成六堆：要改、放錯地方、可以補了、照假設寫的、還在等、要重查，再列出它引用到哪一筆決策為止。文件是一輪一輪寫的，這張單子就是下一輪的起點。

「放錯地方」是「定了才進文件」這條規則的檢查：還沒定的項目被引用在待定事項與前提假設以外的章節，或照假設寫的沒列進前提假設。引用到查證結果是不成立或查不到的事實，歸在「要改」。

要讓指令找得到，文件與圖裡要寫編號。不該出現在產出裡的編號寫成註解（`<!-- D003 -->`）。算下游的只有還會再改的檔案：登記的文件（有原始檔看原始檔，沒有才看產出）、`diagrams.dir` 裡的工作檔、現況檔。唯讀範圍、留底、會議紀錄是當時的紀錄，不算。

仍有效的備忘，每次開啟 session 都會自動列出來；已過到期日卻還標成有效的，`lint` 會提醒重新確認。

## 指令

| 指令 | 做什麼 |
| --- | --- |
| `archkit init [--layout]` | 建立起手設定與空的登記表；加上 `--layout` 會連建議資料夾一起建。既有檔案不會被動到 |
| `archkit lint` | 檢查設定與登記表：欄數、重複編號、指到不存在的編號、兩邊對不上的關聯、不該出現的用語、放錯資料夾的文件、還引用著已經不算數的項目的文件與圖 |
| `archkit status` | 顯示目前階段、各登記表統計、被卡最多的關鍵決策、逾期事項與有效備忘 |
| `archkit open Q [--to 對象]` | 列出還沒結案的項目，可依對象篩選 |
| `archkit add Q 欄=值 ...` | 新增一筆紀錄，自動處理編號、欄數、預設狀態；日期寫錯會擋下（還沒定可以寫「待定」）；`links` 設定的關聯會同步到另一份登記表；`replaces=` 寫了不存在的編號會擋下 |
| `archkit set Q012 欄=值 ...` | 修改指定編號的欄位（TSV 的列或 Markdown 登記表既有的小節），日期寫錯會擋下、沒看過的狀態會提醒，`links` 設定的關聯兩個方向都會同步。這次的修改讓某一項不算數、或讓某個假設有了答案時，接著印出還引用它的文件、圖與登記表列（`add` 也是） |
| `archkit refs D005 ...` | 這幾個編號現在的狀況，以及還被哪些文件、圖、還沒結的登記表列引用。動手改之前先看影響範圍 |
| `archkit next-id Q` | 取得下一個可用編號 |
| `archkit docs [代號]` | 列出這個專案要寫的文件，範本、原始檔、產出檔各自在不在，以及每一份有幾項要跟；給代號就列那一份引用的編號現在各是什麼狀況 |
| `archkit outbound [--to 代號] [路徑 ...]` | 外寄前掃描：檢查內部用語、收件方保密字眼，以及 Office 追蹤修訂、註解與檔案屬性；支援 docx、xlsx、pptx、drawio 與文字檔 |
| `archkit extract <檔案>` | 把 docx、xlsx、pptx、ODF 或 `.drawio` 抽成可讀純文字，方便審閱、冷讀與整理材料（專案外也可用）。順序、工作表名稱、備忘照檔案自己的記錄；抽不到或沒把握的事另外印提醒 |
| `archkit playbooks [名稱]` | 列出所有可用 playbook，或印出指定那一份的內容 |
| `archkit config [key]` | 印出實際生效的設定（含預設值） |
| `archkit config --explain [key]` | 說明該欄位的型別、能不能自訂 key、合併規則與修改後的影響 |
| `archkit config --set key=值` | 修改設定：先在副本驗證，會弄壞設定或新增 `lint` 錯誤就不寫入。`key+=值` 加進陣列、`key-=值` 從陣列移除、`--unset key` 恢復預設、`--dry-run` 只試跑不寫入 |

設定檔的完整欄位說明見 [docs/config.md](docs/config.md)，完整範例見 [examples/archkit.example.json](examples/archkit.example.json)。

## playbook

核心不綁任何雲端或產業；特定類型案子的實戰經驗抽出來寫成 playbook。一份 playbook 就是一張檢查清單：該先問的事、常見的設計取捨、容易踩的坑。裡面只放問題與判斷，不放會過期的產品事實。

plugin 內建八份：

| 名稱 | 適用什麼案子 |
| --- | --- |
| `multi-party` | 除了客戶與我方，還有原廠、代理商或其他廠商一起參與的多方案 |
| `regulated-industry` | 金融、醫療、公部門這類受監管的客戶 |
| `data-platform` | 資料平台、數據分析與報表 |
| `hybrid-network` | 地端與雲端互通、私有連線 |
| `genai-app` | 生成式 AI 應用：問答、RAG、agent |
| `cdn-delivery` | 網站、API 或檔案下載要掛上 CDN：網域與 DNS、憑證、回源、快取、切換 |
| `edge-security` | 對外服務前面加 WAF、DDoS、bot 或 API 防護 |
| `cdn-incident` | CDN 後面的服務出狀況，要排查或報修 |

這八份是從實戰整理出來的起點，會隨後續案子持續修訂。

playbook 可以疊著掛：金融業的網站要上 CDN 與 WAF，就是 `regulated-industry`、`cdn-delivery`、`edge-security` 三份；經銷別家的 CDN 再加 `multi-party`。`cdn-incident` 是維運用的，不在專案資料夾裡也能直接 `archkit playbooks cdn-incident` 拿來當檢查清單。

自己的 playbook 可以放在專案的 `playbooks/` 或公司內部位置，再於 `archkit.json` 的 `playbooks` 欄位用路徑掛上，格式比照內建的任何一份即可。

## 搭配的工具

archkit 不內建外部工具；`/archkit:setup` 會偵測當前 session 已接上的工具，記錄進 `archkit.json` 的 `tools`。

| 用途 | 工具 | 備註 |
| --- | --- | --- |
| 查 Azure 與 Microsoft 官方文件 | Microsoft Learn MCP Server | 端點 `https://learn.microsoft.com/api/mcp` |
| 查 AWS 官方文件與區域可用性 | AWS MCP Server | |
| 查 Google Cloud 官方文件 | Developer Knowledge MCP Server | 需要 API key 或登入；沒接就直接開文件網頁 |
| 查通訊協定與標準（HTTP、快取、TLS、DNS） | RFC Editor、IANA 登記表 | 沒有查詢工具，直接開網頁 |
| 臨時的簡單圖或關係，看完就不用了 | Mermaid | 直接畫在對話裡，不用另外接工具 |
| 要留存當筆記的草圖 | Excalidraw | |
| 完整的架構圖，要匯出或附進文件 | next-ai-drawio MCP（draw.io） | |

各家官方文件來源與標準文件的入口見 [skills/look-it-up/sources.md](skills/look-it-up/sources.md)。

## 幾個原則

- **plugin 放方法與工具，專案資料夾放資料。** 這個 repo 裡不放任何客戶名字、專案內容或設定，也不附公司範本。
- **核心不分雲、不分產業。** 特定領域的經驗放進 playbook 或專案設定。
- **用過兩次才收進來。** 只遇過一次的做法先留在專案裡，不急著抽成 skill。
- **能用程式擋的，不只靠文字規則。** 保密與唯讀靠 hook，登記表一致性、用語、設定形狀與過期事實靠 `lint`，內部資訊外流靠 `outbound`，TSV 格式靠 `add` 與 `set`。
- **對外講的產品事實要有出處。** 讀過官方文件不等於實測過，兩者分開標示。
- **正確是前提，讀得懂排第一。** 每份文件先認清楚讀者；同一件事講給不同角色，用詞與重點都不同。
- **會變的事寫進設定。** skill 不寫死專案做法，一律從 `archkit.json` 讀。
- **定了才進文件。** 還沒拍板的事進待定事項，不當成定案寫進正文；等不到答案要先走，就把假設寫下來，列進前提假設。
- **流程走得回頭。** 推翻決策是加一筆新的去取代舊的；上游變了，哪些文件與圖要跟著改由指令列出來。
- **一輪一輪做。** 沒有哪個 skill 想一次做完：每一輪把定得下來的定下來，定不下來的留下編號，下一輪接得上。
- **AI 建議的變更，寫入登記表前先由人確認。** 會改登記表的 skill 一律先列出變更清單等同意；外寄動作永遠由人執行。

## hook 與檢查擋不到的地方

- 唯讀守門只攔截 `Write`、`Edit` 這類檔案工具，透過 shell 指令改檔不會被擋。
- `Bash` 保密詞守門只認站在指令位置的 `curl`、`wget`、`gh`、`glab`、`az`、`aws`、`gcloud`、`http`，包含寫在迴圈或條件裡、接在 `sudo`、`env`、`xargs`、`sh -c` 後面、或帶路徑的寫法。其他會連外的程式（`ssh`、`git push`、自己寫的腳本）不在名單內。一旦判定是連外，整段指令裡有保密詞就擋，所以同一行裡的本機指令帶到保密詞也會一起被擋。
- 保密詞與內部用語都是字串比對，換成縮寫、別名或譯名就比不到，清單要自己列齊。
- 下游是靠編號找的。文件或圖沒寫編號，決策被取代時就找不到它；`archkit docs <代號>` 會直說這份文件沒有引用任何編號。圖片與 PDF 裡的編號讀不到。
- 哪些工具算「對外」取決於 `external_tools` 設定，新接的搜尋或查詢工具要自己加進去；若本機工具剛好撞名，可加進 `internal_tools` 放行。
- `extract` 抽的是文字：圖片裡的字抽不到（會提醒有幾張），Word 自動編號產生的章節號與項目符號不會出現，Excel 的數字只把日期與百分比轉成看得懂的樣子，其餘照存的值印。追蹤修訂一律當成已接受。
- `outbound` 無法讀取 PDF 與圖片，執行時會把這些檔案列出來，請你人工逐一檢視。

## 開發

```bash
python3 -m unittest discover -s tests
```

```bash
claude plugin validate .
```

第一次 clone 之後執行一次，讓每次 commit 前自動跑完測試：

```bash
git config core.hooksPath .githooks
```

測試會驗證 repo 結構，並以 `private/denylist.txt`（不進版控，一行一個詞）掃描所有追蹤中的檔案；把不能出現在公開 repo 的名字寫在那裡。

程式位於 `scripts/archkit_lib/`，單一模組只管一件事（`scripts/archkit.py` 為入口），測試也依功能範圍分檔。檔案皆有行數上限，超過時測試會攔下，該拆就拆。

在這個 repo 開發的規範見 [CLAUDE.md](CLAUDE.md)，版本異動紀錄見 [CHANGELOG.md](CHANGELOG.md)。

## 之後可能加的

等第二次實際用到再做：架構版本快照、Markdown 轉 docx、WBS 與人天估算、架構圖元件庫、變更申請單；進入建置期之後則是測試證據、驗收與交接。網路這一塊只遇過一次、還沒收成 playbook 的：長連線與串流回應過 CDN 或代理（逾時種類、緩衝、重試）、DNS 代管搬遷、多家 CDN 之間的切換演練；事故排查若要有自己的時間軸與證據登記，也等第二次用到再做。公司專屬的範本與文件慣例不放進這個 repo。
