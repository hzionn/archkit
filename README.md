# archkit

給解決方案架構師用的 Claude Code plugin。管的是每個案子、每一週都在重複的幾件事：開會前要問什麼、開完會要記什麼、現在卡在哪、這句產品事實到底是不是真的。

目前是 0.1.0，只有骨架。

## 裡面有什麼

| 東西 | 怎麼叫 | 做什麼 |
| --- | --- | --- |
| 現在到哪了 | `/archkit:where-are-we` | 讀登記表與 state file，講出卡點與該先做的三件事 |
| 開會前 | `/archkit:before-meeting` | 依對象挑題、改寫成對方答得出來的問法，出對外版議程與內部版準備 |
| 開完會 | `/archkit:after-meeting` | 把筆記或逐字稿分成決議、答案、新問題、會後事項，給你看過再寫進登記表 |
| 這是真的嗎 | `/archkit:is-it-true` | 一句主張對到原廠官方文件：URL、日期、GA 或 Preview |
| `fact-checker` | 由上面那個 skill 派出 | 一次查一句，不知道你希望的答案 |
| `archkit` 指令 | `archkit lint`、`status`、`open`、`next-id`、`init` | 登記表的檢查與摘要，純 Python 標準函式庫 |
| 守門 hook | 自動 | 對外查詢帶到保密詞就擋；唯讀範圍裡已存在的檔案不給改 |

不用 skill 名稱也可以，直接講「幫我準備禮拜一的會」「剛開完會，這是逐字稿」就會觸發。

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

## 在專案裡啟用

專案根目錄要有一份 `archkit.json`。沒有這個檔案的專案，archkit 的 hook 完全不會動作。

新專案：

```bash
archkit init
```

會放一份預設的 `archkit.json` 和 `tracking/` 底下四份空的登記表。已經存在的檔案不會被覆蓋。

既有專案：自己寫一份 `archkit.json`，把登記表的路徑和欄位名稱對過去就好，不用改既有檔案。欄位說明在 [docs/config.md](docs/config.md)，範例在 [examples/archkit.example.json](examples/archkit.example.json)。

## 登記表

archkit 假設一個專案有四份登記表。名稱、路徑、欄位都可以在設定裡改。

| 代號 | 記什麼 | 預設檔案 |
| --- | --- | --- |
| D | 已經做的決定與原因 | `tracking/decisions.tsv` |
| Q | 還沒有答案的事：要問誰、不問會卡住什麼 | `tracking/questions.tsv` |
| AI | 會後事項：誰、做什麼、哪天前 | `tracking/actions.tsv` |
| KD | 要對方點頭的關鍵決策，以及各自帶來的限制與義務 | `tracking/key-decisions.md` |

先後順序是 Q（不知道的事）→ KD（選項與後果）→ D（定了）。文件和圖在這之後才動。

## 幾個原則

- **plugin 放做法與工具，專案資料夾放資料。** 這個 repo 裡不放任何客戶的名字、文件或設定。專案的保密詞寫在專案自己的 `archkit.json`。
- **用過兩次才收進來。** 只做過一次的事先不要抽成 skill；第二次遇到、確定做法一樣，再收。
- **能用程式擋的就不要只寫成規則。** 保密和唯讀是 hook，登記表一致性是 `archkit lint`。
- **對客戶講的事實要有出處。** 讀過文件不等於測過，兩種分開標。
- **AI 寫的東西，寫進登記表之前人要看過。** 所有會改登記表的 skill 都先列出變更、等確認。

## 守門 hook 擋不到的地方

- 只看 `Write`、`Edit` 這類檔案工具，用 shell 指令改檔不會被擋。
- 保密詞是字串比對。換個寫法、縮寫或譯名就比不到，所以清單要自己列齊。
- 哪些工具算「對外」看 `external_tools` 的設定，新接的搜尋工具要自己加進去。

## 開發

```bash
python3 -m unittest discover -s tests -v
```

```bash
claude plugin validate .
```

## 之後可能加的

等第二次用到再做：獨立複核 agent、架構版本快照、Markdown 轉 docx、WBS 與人天估算、架構圖函式庫；進入建置期之後是測試證據、驗收、交接。公司自己的範本與文件慣例不放這個 repo，會另外做成私有的 profile。
