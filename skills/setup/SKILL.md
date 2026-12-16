---
name: setup
description: 初次把一個專案資料夾接上 archkit，或重新整理既有專案結構與完整補齊設定。使用者說「開一個新案子」「把這個專案接上 archkit」「setup archkit」「幫我整理資料夾結構」，或其他 archkit skill 發現專案沒有 archkit.json 時用。已接軌專案的日常單項設定調整改用 remember skill。
---

# 把專案接上 archkit

archkit 裝在專案資料夾外面。專案裡只會多三樣：`archkit.json`、登記表、agent 指引檔裡的一小段。其餘檔案怎麼放由使用者決定。

**預設走輕量接軌，不要在還沒成案時把全部東西都問完。** 先請使用者丟手邊已經有的片段材料，1～2 輪把安全網與起手設定建好就能開工；讀者、文件清單、畫圖工具、playbook 等真的用到時，各個 skill 會現場補上。只有使用者明確要一次設完整（例如已成案進入交付期），才照 [full-setup.md](full-setup.md) 逐項補齊。

`archkit` 找不到指令時，改跑 `python3 <這個 skill 的資料夾>/../../scripts/archkit.py`，參數一樣。

## 1. 看（並收手邊材料）

先掃資料夾，再開口。找這些：

- `archkit.json`：有的話這次是調整，跑 `archkit lint` 與 `archkit config` 看現狀。
- 現況檔、長得像登記表的檔案（路徑、表頭、實際狀態值）、會議資料夾、範本資料夾、`CLAUDE.md`／`AGENTS.md`。
- 從既有檔案裡已經看得出的線索：客戶與參與各方、案名、階段、語言、廠商、是不是 git repo 或雲端硬碟同步。
- 這個 session 已接上的查詢與畫圖工具。

**資料夾幾乎是空的（新案子、還沒成案）時：** 不要直接丟一長串設定問卷。先請使用者隨手貼一點已經有的東西進來——幾行筆記、隨筆、往來信件、聊天紀錄、或一句話講這個案子在談什麼。從這些材料裡抽線索來草擬設定；使用者什麼都還沒有也沒關係，直接用最簡起手版開。

做完的樣子：能用五到八行講清楚資料夾現況，以及從現有檔案或使用者材料裡已經抓到哪些資訊。

## 2. 確認起手設定（1～2 輪內完成）

一次把下面四件事合成一則簡短確認單丟給使用者，每一項先填好建議值，讓使用者說「好」或只改不對的幾項就能過：

1. **資料夾怎麼處理**：
   - 空資料夾：用建議結構（`archkit init --layout`）。
   - 已有結構（既有專案預設）：不搬檔，讓 `archkit.json` 對應既有路徑與欄名。
   - 想重新整理：照 [moving.md](moving.md) 列出對照表、同意再搬。
2. **基本案情**：階段（`stage`，預設「售前」）、語言（`language`）、參與各方簡稱（`parties`，至少 `us` 與 `customer`，有看到原廠或代理商就順手帶上）、用到的廠商（`vendors`，還不確定就留空）。
3. **今天就生效的安全網**：
   - 保密詞（`confidential_terms`）：從材料裡抽出的客戶名（含中英文／簡稱）、案名、案號。對外查詢帶到就會被擋。
   - 唯讀路徑（`readonly`）：預設 `inbound/*`、`archived/*`、`templates/*`、`diagrams/baselines/*`（既有專案對到實際路徑）。
4. **要不要順手補其他設定**：明講「讀者、文件清單、畫圖工具、playbook 先留空，之後用到 write-doc、draw-it、before-sending 時再補就好；如果這個案子已經成案想一次配齊，跟我說一聲」。要配齊就走 [full-setup.md](full-setup.md)。

做完的樣子：上述四項都有使用者的確認，沒有硬問還沒發生的事。

## 3. 寫

先把 `archkit.json` 草稿與要新增／搬動的檔案清單給使用者看，同意才動手：

- `archkit.json` 只寫這個專案自己的事，跟預設值相同的不寫。
- 既有的登記表不改欄名、不改狀態值，讓設定配合檔案；缺的跑 `archkit init` 補（不動既有檔案）。
- 沒有現況檔就建一份，只放「目前狀態」一節；若使用者在第 1 步給了筆記或信件，順手把整理出的背景寫進現況檔，並提議把明顯缺的資訊記成最初幾筆 `Q`（確認後再 `archkit add Q`）。
- 專案的 `CLAUDE.md` 若已經寫了 `archkit.json` 管得到的規則（稱呼、保密詞、唯讀、外寄），提議改成指向設定，同意才改。
- 在 `CLAUDE.md` 或 `AGENTS.md` 加上（或更新）下面這一段；兩個都沒有就問要建哪一個：

```markdown
## archkit

這個專案用 archkit 管登記表，設定在 `archkit.json`（`archkit config` 看實際生效的值）。

- 現況只寫在 `<state_file>`；階段與下一個時間點在 `archkit.json` 的 `stage` 與 `next`。
- 會議決議、新問題、會後事項先進登記表（`archkit add`、`archkit set`），再改文件和圖。改完跑 `archkit lint`。
- 等不到答案就把假設寫下來先走：`archkit set Q012 status=assumed answer="…"`。推翻之前的決定是加一筆新的（`replaces=D005`），舊的不改。
- 文件與圖裡寫依據的編號。上游變了要改哪裡：`archkit docs <文件代號>`、`archkit refs <編號>`。
- 只有 `<outbound.paths>` 裡的東西可以外寄，寄之前跑 `archkit outbound --to <收件方的代號>`。
- 公司範本在 `<templates_dir>/`，範本本身不改。
- 一段時間內有效的事（這週先不要…、到月底前先…）記成備忘：`archkit add N note="…" until=YYYY-MM-DD`，不寫進 `archkit.json`。過了到期日的備忘，照做之前先確認還算不算數。
```

## 4. 驗

跑 `archkit lint` 與 `archkit status`。`lint` 要零錯誤；有提醒就挑現在該處理的講，其餘說明可以放著。

## 之後變動

日常階段推進、多了一方、補設定或記暫時約束，直接用 remember skill。

## 回報

- 專案裡多了什麼、改了什麼（若有從隨筆／信件整理出現況或初始問題，一併列出）。
- 守門從現在起會擋什麼：哪些保密詞、哪些唯讀路徑。
- 哪些欄位刻意先留空、之後會在哪個時機自動補上。
- 下一步：要開會就用 before-meeting skill；想看這類案子容易漏問什麼，用 playbook skill。
