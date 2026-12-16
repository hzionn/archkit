"""設定的資料表：預設值、形狀、每一項改了會怎樣、起手設定與登記表的表頭。只有資料，沒有邏輯。

新增設定欄位時，DEFAULT_CONFIG、SCHEMA、EFFECTS 三處一起改。"""

CONFIG_NAME = "archkit.json"

SHARING = {"external": "對外", "internal": "內部"}

HISTORY = ("folders", "git")

PEOPLE = ("roles", "names")

DEFAULT_CONFIG = {
    "language": "zh-TW",
    "stages": ["售前", "簽約", "啟動", "設計", "建置", "驗收", "交接"],
    "stage": "",
    "next": {"date": "", "what": ""},
    "parties": {},
    "vendors": [],
    "history": "folders",
    "readers": {},
    "writing": {
        "people": "roles",
        "rules": [],
        "assumption_headings": ["前提", "假設"],
        "pending_headings": ["待定", "待確認", "未定"],
    },
    "facts": {"dir": "research", "max_age_days": 30},
    "tools": {"diagram": "", "sketch": "", "docs": {}},
    "diagrams": {"dir": "diagrams", "snapshots": "diagrams/baselines", "style": ""},
    "state_file": "README.md",
    "meetings_dir": "meetings",
    "templates_dir": "templates",
    "registers": {
        "D": {
            "path": "tracking/decisions.tsv",
            "id": "D\\d{3}",
            "title": "decision",
            "date": "date",
            "replaces": "replaces",
        },
        "Q": {
            "path": "tracking/questions.tsv",
            "id": "Q\\d{3}",
            "title": "question",
            "to": "to",
            "owner": "owner",
            "due": "need_by",
            "status": "status",
            "answer": "answer",
            "unasked": ["new"],
            "assumed": ["assumed"],
            "closed": ["answered", "dropped"],
            "void": ["dropped"],
        },
        "AI": {
            "path": "tracking/actions.tsv",
            "id": "AI-\\d{3}",
            "title": "action",
            "owner": "owner",
            "due": "due",
            "status": "status",
            "default_status": "open",
            "closed": ["done", "dropped"],
            "void": ["dropped"],
        },
        "KD": {
            "path": "tracking/key-decisions.md",
            "id": "KD-\\d{2}",
            "heading": "### ",
            "status": "狀態",
            "closed": ["已定案", "取消"],
            "void": ["取消"],
            "replaces": "取代",
        },
        "F": {
            "path": "tracking/facts.tsv",
            "id": "F\\d{3}",
            "title": "claim",
            "date": "checked",
            "recheck": "checked",
            "status": "verdict",
            "closed": ["成立", "有條件成立", "不成立", "文件互相矛盾", "查不到"],
            "void": ["不成立", "文件互相矛盾", "查不到"],
            "optional": True,
        },
        "N": {
            "path": "tracking/notes.tsv",
            "id": "N\\d{3}",
            "title": "note",
            "status": "status",
            "closed": ["失效"],
            "default_status": "有效",
            "due": "until",
            "date": "since",
            "optional": True,
            "remind": True,
        },
    },
    "links": [{"from": "Q", "col": "blocks", "to": "KD", "field": "關聯"}],
    "scan": ["**/*.md", "**/*.tsv"],
    "ignore": ["archived/*", "templates/*", ".git/*"],
    "ignore_refs": [],
    "terminology": {},
    "documents": [],
    "playbooks": [],
    "outbound": {"paths": ["deliverables/*"], "internal_terms": []},
    "confidential_terms": [],
    "external_tools": [
        "WebSearch",
        "WebFetch",
        "web_search",
        "tavily",
        "perplexity",
        "query-docs",
        "docs_search",
        "docs_fetch",
        "code_sample_search",
        "search_documentation",
        "read_documentation",
        "regional_availability",
        "search_documents",
        "get_documents",
        "answer_query",
    ],
    "internal_tools": [],
    "readonly": [],
}


# 以登記表的代號為 key。只有設定跟預設一模一樣的登記表，init 才會用這裡的表頭建檔。
TEMPLATES = {
    "D": "id\tdate\tphase\tdecision\twhy\tevidence\taffects\treplaces\n",
    "Q": "id\tto\ttopic\tquestion\twhy\tblocks\towner\tneed_by\task_at\tasked\tanswer\tstatus\n",
    "AI": "id\taction\towner\tdue\tsource\tstatus\tnote\n",
    "F": "id\tclaim\tverdict\tsource\tmaturity\tchecked\ttested\tused_in\tnote\n",
    "N": "id\tnote\twhy\tsince\tuntil\tstatus\n",
    "KD": (
        "# 關鍵決策\n\n"
        "一個小節是一個「有兩種以上走法、選了就有後果」的選擇。還沒有答案的事放 questions.tsv，不放這裡。\n\n"
        "<!-- 範例，照這個格式往下加：\n"
        "### KD-NN 一句話講選了什麼\n\n"
        "- **決策**：\n- **替代方案**：\n- **限制**：\n- **客戶要配合**：\n- **我方承諾**：\n"
        "- **狀態**：提案\n- **關聯**：（卡住它的 Q 編號）\n- **依據**：\n"
        "- **取代**：（這一項推翻了哪一項 KD；沒有就不寫這一行）\n-->\n"
    ),
}


# init 寫進專案的起手設定：只放「這個專案自己的事」，其餘沿用預設值，
# plugin 之後調整預設值時專案才跟得上。
STARTER_CONFIG = {
    "language": "zh-TW",
    "stage": "售前",
    "next": {"date": "", "what": ""},
    "parties": {"us": {"name": "", "role": ""}, "customer": {"name": "", "role": ""}},
    "vendors": [],
    "history": "folders",
    "readers": {},
    "tools": {"diagram": "", "sketch": "", "docs": {}},
    "confidential_terms": [],
    "terminology": {},
    "readonly": ["inbound/*", "archived/*", "templates/*", "diagrams/baselines/*"],
    "outbound": {
        "paths": ["deliverables/*"],
        "internal_terms": ["人天", "毛利", "底價", "僅限內部", "內部備註"],
    },
    "documents": [],
    "playbooks": [],
}

LAYOUT = [
    ("inbound", "別人給的檔案。收到什麼樣就存什麼樣，不編輯"),
    ("meetings", "一場會一個子資料夾：YYYY-MM-DD_<名稱>"),
    ("tracking", "登記表"),
    ("research", "查證筆記，每條事實附官方 URL 與查證日期"),
    ("src", "文件的原始檔。在這裡改，再產出到 deliverables"),
    ("templates", "公司的文件範本。archkit 不附範本，自己放進來"),
    ("diagrams", "架構圖的工作檔；給外部看過的版本存到 diagrams/baselines，之後不改"),
    ("deliverables", "唯一可以外寄的資料夾"),
    ("internal", "不外流的東西：估算、成本、內部備忘"),
    ("archived", "被取代的檔案與變更前備份"),
]

STATE_STUB = (
    "# {name}\n\n"
    "## 目前狀態\n\n"
    "- 階段：\n- 下一個時間點：\n- 現行版本：\n- 下一步：\n\n"
    "現況只寫在這一節。其他檔案要提到現況，就指回這裡。\n"
)


# 設定檔的形狀。"str"、"bool"、"int" 是型別；[T] 是陣列；{"*": T} 是任意 key 的物件；
# 其他物件只認列出來的 key；(A, B) 是 A 或 B 都可以；None 不檢查。新增設定欄位時這裡與 DEFAULT_CONFIG 一起改。
SCHEMA = {
    "language": "str",
    "stages": ["str"],
    "stage": "str",
    "next": {"date": "str", "what": "str"},
    "parties": {
        "others": ["str"],
        "*": ("str", {"name": "str", "role": "str", "withhold": ["str"]}),
    },
    "vendors": ["str"],
    "history": "str",
    "readers": {
        "*": {
            "who": "str",
            "party": "str",
            "knows": "str",
            "wants": "str",
            "voice": "str",
        }
    },
    "writing": {
        "people": "str",
        "rules": ["str"],
        "assumption_headings": ["str"],
        "pending_headings": ["str"],
    },
    "facts": {"dir": "str", "max_age_days": "int"},
    "tools": {"diagram": "str", "sketch": "str", "docs": {"*": "str"}},
    "diagrams": {"dir": "str", "snapshots": "str", "style": "str"},
    "state_file": "str",
    "meetings_dir": "str",
    "templates_dir": "str",
    "registers": {"*": {"*": None}},
    "links": [{"from": "str", "col": "str", "to": "str", "field": "str"}],
    "scan": ["str"],
    "ignore": ["str"],
    "ignore_refs": ["str"],
    "terminology": {"*": "str"},
    "documents": [
        {
            "id": "str",
            "name": "str",
            "sharing": "str",
            "to": ["str"],
            "stage": "str",
            "readers": ["str"],
            "template": "str",
            "source": "str",
            "output": "str",
            "build": "str",
            "version": "str",
            "status": "str",
        }
    ],
    "playbooks": ["str"],
    "outbound": {"paths": ["str"], "internal_terms": ["str"]},
    "confidential_terms": ["str"],
    "external_tools": ["str"],
    "internal_tools": ["str"],
    "readonly": ["str"],
}


# 這幾組設定只寫其中幾個 key 時，其餘的 key 沿用預設值。
MERGE_KEYS = ("next", "writing", "facts", "tools", "diagrams", "outbound")

TYPE_NAMES = {"str": "字串", "bool": "true 或 false", "int": "整數"}


# 每個設定改了會影響什麼。archkit config --explain 印這個；新增欄位時這裡也要加（測試會查）。
EFFECTS = {
    "language": "skill 之後寫的文件與登記表用這個語言。既有的檔案不會跟著改。",
    "stages": "階段的名稱與順序。stage 與每份文件的 stage 都要是這裡面的一個，改名要一起改；write-doc 的「各階段該寫哪些文件」是照預設七個階段寫的，改名後要自己對照。",
    "stage": "status、開 session 的那一行、archkit docs 標成目前階段的文件都跟著變。階段往前另外記一筆決策。",
    "next": "status 與開 session 的那一行顯示還有幾天；日期過了 lint 會提醒。",
    "parties": "status 顯示的各方。文件的 to 與讀者的 party 要對得到這裡的代號，刪掉或改代號會讓 lint 報錯。us 與 customer 兩個代號固定。",
    "parties.*.withhold": "archkit outbound 檢查給這一方的檔案時加查這些字眼，存檔後下一次檢查就生效。",
    "vendors": "只是名單：status 會顯示，查證時用來決定找哪一家的官方來源。沒有指令會因為它擋下任何事。",
    "history": "folders 時 skill 用版本資料夾留底、不提議 git；git 時用標籤。不會搬動既有的檔案。",
    "readers": "write-doc 與 cold-reader 照這裡的描述寫與讀。文件的 readers 要對得到這裡的代號，刪掉或改代號會讓 lint 報錯。",
    "writing": "write-doc 之後寫的內容照這裡的規則。既有的文件不會跟著改。assumption_headings、pending_headings 是文件裡「前提假設」「待定事項」那兩節的標題會出現的字：archkit docs <代號> 用它判斷還沒定的事有沒有寫進正文，改了會改變哪些引用被列為放錯地方。",
    "facts": "max_age_days 調小，事實登記表裡會有更多列被 lint 列為該重查。",
    "tools": "只記用哪個工具，skill 照著選。工具本身要另外接上；寫了沒接的工具不會有作用。mermaid 例外，不用接。",
    "diagrams": "draw-it 把圖與留底放到這些路徑。改路徑不會搬既有的檔案；留底的路徑建議同時加進 readonly。",
    "state_file": "status 與 where-are-we 讀這個檔案當現況。舊檔案的內容不會被搬過去。",
    "meetings_dir": "before-meeting、after-meeting 在這裡建會議資料夾。既有的會議資料夾不會被搬。",
    "templates_dir": "write-doc 到這裡找公司範本。",
    "registers": "沒列進來的登記表，指令就看不到。remind 是 true 的登記表（預設的備忘 N）每次開 session 都會把還有效的列印出來。改 path 或欄名是讓設定配合既有的檔案；改 id 的樣式會改變 lint 把哪些字當成編號。assumed、void、replaces 決定哪些項目算「照假設先走」與「已經不算數」：archkit docs <id>、archkit refs 與 lint 照這個判斷哪份文件要跟著改。",
    "links": "lint 檢查這兩份登記表互相對不對得上；status 用它算哪個決策被最多問題卡住。",
    "scan": "lint 只在這些檔案裡找不存在的編號與不該出現的用語。",
    "ignore": "預設不掃 archived、templates、.git；自己寫的話，這三個要再列一次。",
    "ignore_refs": "列在這裡的字不會被 lint 當成編號。",
    "terminology": "加一條就掃整個專案（唯讀範圍除外），既有檔案裡出現的每一處都會變成 lint 的提醒。",
    "documents": "archkit docs、lint、outbound 都讀這份清單。改 output 會影響「內部文件放進外寄範圍」的檢查；改 to 會改變 outbound 加查哪一方的字眼。",
    "playbooks": "playbook skill 讀這裡列的幾份。列了找不到的名稱 lint 會報錯。",
    "outbound": "paths 決定 archkit outbound 預設掃哪裡，也決定文件的產出算不算放對地方；internal_terms 對所有收件方都查，清空的話 outbound 會拒絕判定通過。",
    "confidential_terms": "存檔後下一次工具呼叫就生效：對外查詢帶到任何一個就被擋。太短或太常見的詞會擋到正常的查詢。",
    "external_tools": "工具名稱含這些字串的都算對外查詢，會被保密詞檢查。預設的幾個拿不掉；若是本機工具被誤攔，請加進 internal_tools。",
    "internal_tools": "工具名稱含這些字串的視為本機或內部工具，即使符合 external_tools 也不攔保密詞。不要把會連外網的工具寫在這裡。",
    "readonly": "存檔後下一次工具呼叫就生效：符合的既有檔案不能改，新增檔案可以。把還在編輯的路徑放進來會擋到自己。",
}
