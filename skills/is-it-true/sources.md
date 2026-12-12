# 原廠的官方來源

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

**查詢工具：** AWS MCP Server。這次用到的工具有 `search_documentation`（找，回傳的是頁面原文片段）、`read_documentation`（讀整頁）、`get_regional_availability`（查某個產品、API 或 CloudFormation 資源在某個區域有沒有）、`list_regions`。產品頁：https://aws.amazon.com/products/developer-tools/agent-toolkit-for-aws/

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

## 區域可用性怎麼查

「這個服務在這個區域有沒有」要查兩層：服務本身有沒有，以及要用的那個功能、那個規格在那個區域有沒有。第二層通常只寫在該服務自己的文件裡。配額也分區域，新帳號或新訂閱的預設值常常不夠用，要提早申請。
