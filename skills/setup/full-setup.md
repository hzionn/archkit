# 完整設定清單（成案或需要一次補齊時用）

專案已成案進入交付期、既有大專案要完整對齊，或使用者明確要求一次把全部設定配好時，照這份清單逐項補齊。每題一樣先給建議值，已經從資料夾或既有檔案看出答案的直接帶過。

- **C. 稱呼與保密細節**
  - 多方角色與隔離詞（`parties.<代號>.withhold`）：例如給原廠的不帶報價，給代理商的不帶客戶預算。
  - 不要出現的寫法（`terminology`），例如 `{"甲方": "範例銀行"}`。
  - 提到人用角色還是名字（`writing.people`）、專案寫作規則（`writing.rules`）。
  - 變更歷史靠資料夾版本還是 git（`history`）、下一個時間點（`next`）。
- **D. 讀者（`readers`）**
  - 這個案子的文件會給哪幾種人看：是誰、屬於哪一方（`party`）、懂什麼不懂什麼、讀文件是為了決定或做什麼、用詞偏好。先從 write-doc skill 的 `readers.md` 挑接近的當草稿讓使用者改。
- **E. 文件與範本（`documents`、`templates_dir`）**
  - 有合約或 SOW 就以交付項目為準；還沒有的話，從 write-doc skill 的 `documents.md` 挑目前階段用得到的幾份給使用者刪減。
  - archkit 不附範本。問：「公司有這些文件的範本嗎？」有的話請使用者放進 `templates/`，記進 `template`。
  - 每份文件記下：`sharing`、`to`、`readers`、`source`、`output`、`build`。
- **F. 外寄範圍與內部用語（`outbound`）**
  - 哪些資料夾會寄出去（`outbound.paths`）、哪些共通字眼代表內部資訊外流（`outbound.internal_terms`）。
- **G. 工具與查證（`tools`、`diagrams`、`facts`）**
  - 正式圖與草圖工具（`tools.diagram`、`tools.sketch`，沒接工具填 `mermaid`）、圖檔與留底位置與樣式（`diagrams`）。
  - 各廠商官方文件查詢工具（`tools.docs`）；新接的查詢工具補進 `external_tools`，被誤攔的本機工具加進 `internal_tools`。
  - 查證效期天數（`facts.max_age_days`）、查證筆記目錄（`facts.dir`）。
- **H. playbook（`playbooks`）**
  - 跑 `archkit playbooks`，依案型建議幾份讓使用者挑，先記進設定。
