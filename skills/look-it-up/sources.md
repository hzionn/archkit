# 原廠與標準的官方來源

下列內容於 2026-12-12 逐一開啟確認過。網址與工具會變；對不上時到同一個網域找新的位置，並更新這張表。

查的順序：專案的 `tools.docs` 有指定就用它；沒有的話，先用該廠商的官方文件查詢工具（MCP），沒有工具才開網頁。沒列在這裡的廠商：用它自己的文件網域，同樣只認官方文件站。

## Microsoft Azure

**查詢工具：** Microsoft Learn MCP Server。端點 `https://learn.microsoft.com/api/mcp`，官方說明寫的是公開端點。工具有 `microsoft_docs_search`（找）、`microsoft_docs_fetch`（讀整頁）、`microsoft_code_sample_search`。出處：https://learn.microsoft.com/training/support/mcp-developer-reference

| 用途 | 網址 |
| --- | --- |
| 產品文件 | https://learn.microsoft.com/ |
| 參考架構 | https://learn.microsoft.com/azure/architecture/ |
| Well-Architected Framework | https://learn.microsoft.com/azure/well-architected/ |
| 哪個區域有哪些產品 | https://azure.microsoft.com/explore/global-infrastructure/products-by-region/ |
| 訂閱與服務的限制、配額 | https://learn.microsoft.com/azure/azure-resource-manager/management/azure-subscription-service-limits |
| Preview 適用的條款 | https://azure.microsoft.com/support/legal/preview-supplemental-terms/ |
| 生命週期各階段的定義 | https://learn.microsoft.com/lifecycle/faq/azure-infrastructure |

**推出階段：** Private preview、Public preview、General Availability (GA)、Deprecation & Previous-gen、Retirement。同一頁寫明 Public preview 通常沒有 SLA，預設不是給正式環境用的。個別產品可能有自己的分法，以該產品的頁面為準。

## Amazon Web Services

**查詢工具：** AWS MCP Server。常用工具有 `search_documentation`（找，回傳頁面原文片段）、`read_documentation`（讀整頁）、`get_regional_availability`（查某個產品、API 或 CloudFormation 資源在指定區域有沒有）、`list_regions`。產品頁：https://aws.amazon.com/products/developer-tools/agent-toolkit-for-aws/

| 用途 | 網址 |
| --- | --- |
| 產品文件 | https://docs.aws.amazon.com/ |
| 參考架構 | https://aws.amazon.com/architecture/ |
| Well-Architected Framework | https://docs.aws.amazon.com/wellarchitected/latest/framework/welcome.html |
| 哪個區域有哪些服務 | https://aws.amazon.com/about-aws/global-infrastructure/regional-product-services/ |
| 各服務的端點與配額 | https://docs.aws.amazon.com/general/latest/gr/aws-service-information.html |
| Beta 與 Preview 適用的條款 | https://aws.amazon.com/service-terms/ （第 2 節） |

**推出階段：** 服務條款第 2 節把還沒正式推出的功能統稱 Beta Service，標籤有 beta、preview、pre-release、experimental；同一節寫明 SLA 不適用。

## Google Cloud

**查詢工具：** Developer Knowledge MCP server。端點 `https://developerknowledge.googleapis.com/mcp`，需要 API key 或 Google 帳號登入。工具有 `search_documents`、`get_documents`、`answer_query`。出處：https://developers.google.com/knowledge/mcp 。這個工具這次沒有實際用過。沒接這個工具時，直接開下面的網頁。

| 用途 | 網址 |
| --- | --- |
| 產品文件 | https://docs.cloud.google.com/docs |
| 參考架構 | https://docs.cloud.google.com/architecture |
| Well-Architected Framework | https://docs.cloud.google.com/architecture/framework |
| 哪個地點有哪些產品 | https://cloud.google.com/about/locations |
| 配額 | https://docs.cloud.google.com/docs/quotas |
| 推出階段的定義 | https://cloud.google.com/products#product-launch-stages |

`cloud.google.com/docs` 與 `cloud.google.com/architecture` 會轉到 `docs.cloud.google.com`，兩個都是 Google 自己的網域。

**推出階段：** Preview、General Availability、Deprecated；另有舊制的 Early access、alpha、beta。定義頁的內容要用瀏覽器開才看得到，一般的網頁擷取工具讀不到；這次只確認了階段名稱，各階段的定義沒有逐條讀。

## 不屬於任何廠商的：通訊協定與標準

HTTP、快取、TLS、DNS 這類主張的依據是標準文件。CDN、WAF、負載平衡的案子最常用到。沒有查詢工具，直接開網頁。

| 用途 | 網址 |
| --- | --- |
| RFC 本文 | https://www.rfc-editor.org/ |
| 某一份 RFC 的狀態、被哪一份取代、勘誤 | `https://www.rfc-editor.org/info/rfc<編號>` |
| RFC 各種狀態的定義 | https://www.ietf.org/process/rfcs/ |
| HTTP 現行的規格有哪幾份 | https://httpwg.org/specs/ |
| 協定參數登記表：HTTP 表頭與狀態碼、快取指示、TLS 參數、DNS 紀錄類型 | https://www.iana.org/protocols |
| 瀏覽器端的行為：Server-Sent Events、WebSocket API、fetch | https://html.spec.whatwg.org/ |
| 公開信任的 TLS 憑證怎麼簽發與驗證 | https://cabforum.org/working-groups/server/baseline-requirements/documents/ |
| 網站常見弱點的分類 | https://owasp.org/projects/top-ten |
| API 常見弱點的分類 | https://owasp.org/projects/api-security-project |

**狀態：** 標準軌的 RFC 是 Proposed Standard 或 Internet Standard（Draft Standard 是舊制，新的不再用）；另有 Best Current Practice、Informational、Experimental、Historic。狀態會變，RFC 也會被新的一份取代，引用前開它的 info 頁看一次。事實登記表的 `maturity` 欄填這個狀態。Internet-Draft 沒有正式地位，IETF 自己的說明寫明不該在正式文件裡引用。

**標準只回答協定怎麼規定。** 「這家產品有沒有照做」是另一句主張，依據是那家的文件；行為類的（快取、逾時、緩衝、重試）還要實測。規格裡寫 MAY、SHOULD 的地方，各家做法本來就可以不同。

OWASP 的兩份清單是弱點的分類法，拿來對齊用詞與範圍，不能當成某個產品擋得住什麼的依據。

## 區域可用性怎麼查

「這個服務在這個區域有沒有」要查兩層：服務本身有沒有，以及要用的那個功能、那個規格在那個區域有沒有。第二層通常只寫在該服務自己的文件裡。配額也分區域，新帳號或新訂閱的預設值常常不夠用，要提早申請。
