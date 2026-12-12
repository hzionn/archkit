#!/usr/bin/env python3
"""archkit：專案登記表的檢查與摘要、文件清單、外寄前檢查，外加給 hook 用的守門。

只用標準函式庫，Python 3.9 以上。設定檔是專案根目錄的 archkit.json，
欄位說明在 docs/config.md。

    archkit init [--layout]      放一份起手設定檔與空的登記表；--layout 連建議的資料夾一起建
    archkit lint                 檢查設定與登記表：欄數、重複編號、指到不存在的編號、兩邊對不上的關聯、用語
    archkit status               階段、各登記表的數字、最卡的決策、逾期的事
    archkit open Q [--to 對象]    列出還沒結的列
    archkit next-id Q            下一個可用編號
    archkit add Q 欄=值 ...       加一列，編號自動給
    archkit set Q012 欄=值 ...    改某一列的欄位
    archkit docs                 這個專案要寫的文件：範本、原始檔、產出各在不在
    archkit outbound [--to 代號] [路徑 ...]  外寄前檢查：有沒有內部用語、有沒有不能給收件方看的字眼
    archkit playbooks [名稱]      列出 playbook；給名稱就印出內容
    archkit config [key]         印出實際生效的設定（含預設值），例如 archkit config facts.max_age_days
    archkit config --explain [key]   這個設定是什麼形狀、能不能加 key、改了會怎樣
    archkit config --set key=值 [--dry-run]   改設定：先驗過再寫入；key+=值 是加進陣列；--unset key 是拿掉
    archkit brief                SessionStart hook 的入口：一行現況
    archkit guard                PreToolUse hook 的入口（從 stdin 讀 hook 的 JSON）
"""
import argparse
import copy
import difflib
import codecs
import datetime
import fnmatch
import html
import json
import os
import re
import sys
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

CONFIG_NAME = "archkit.json"

PLUGIN_ROOT = Path(__file__).resolve().parent.parent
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
    "writing": {"people": "roles", "rules": []},
    "facts": {"dir": "research", "max_age_days": 30},
    "tools": {"diagram": "", "sketch": "", "docs": {}},
    "diagrams": {"dir": "diagrams", "snapshots": "diagrams/baselines", "style": ""},
    "state_file": "README.md",
    "meetings_dir": "meetings",
    "templates_dir": "templates",
    "registers": {
        "D": {"path": "tracking/decisions.tsv", "id": "D\\d{3}", "title": "decision", "date": "date"},
        "Q": {
            "path": "tracking/questions.tsv", "id": "Q\\d{3}", "title": "question", "to": "to",
            "owner": "owner", "due": "need_by", "status": "status",
            "unasked": ["new"], "closed": ["answered", "dropped"],
        },
        "AI": {
            "path": "tracking/actions.tsv", "id": "AI-\\d{3}", "title": "action",
            "owner": "owner", "due": "due", "status": "status", "closed": ["done", "dropped"],
        },
        "KD": {
            "path": "tracking/key-decisions.md", "id": "KD-\\d{2}", "heading": "### ",
            "status": "狀態", "closed": ["已定案", "取消"],
        },
        "F": {
            "path": "tracking/facts.tsv", "id": "F\\d{3}", "title": "claim",
            "date": "checked", "recheck": "checked", "optional": True,
        },
        "N": {
            "path": "tracking/notes.tsv", "id": "N\\d{3}", "title": "note",
            "status": "status", "closed": ["失效"], "default_status": "有效",
            "due": "until", "date": "since", "optional": True, "remind": True,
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
        "WebSearch", "WebFetch", "docs_search", "docs_fetch", "code_sample_search",
        "search_documentation", "read_documentation", "regional_availability",
        "search_documents", "get_documents", "answer_query",
    ],
    "readonly": [],
}

# 以登記表的代號為 key。只有設定跟預設一模一樣的登記表，init 才會用這裡的表頭建檔。
TEMPLATES = {
    "D": "id\tdate\tphase\tdecision\twhy\tevidence\taffects\n",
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
        "- **狀態**：提案\n- **關聯**：（卡住它的 Q 編號）\n- **依據**：\n-->\n"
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

TEXT_EXT = {".md", ".txt", ".tsv", ".csv", ".json", ".html", ".htm", ".xml", ".svg", ".drawio", ".yaml", ".yml"}
ZIP_EXT = {".docx", ".docm", ".xlsx", ".xlsm", ".pptx", ".pptm", ".odt", ".ods", ".odp"}

WRITE_TOOLS = {"Write", "Edit", "MultiEdit", "NotebookEdit"}

# 設定檔的形狀。"str"、"bool"、"int" 是型別；[T] 是陣列；{"*": T} 是任意 key 的物件；
# 其他物件只認列出來的 key；(A, B) 是 A 或 B 都可以；None 不檢查。新增設定欄位時這裡與 DEFAULT_CONFIG 一起改。
SCHEMA = {
    "language": "str", "stages": ["str"], "stage": "str",
    "next": {"date": "str", "what": "str"},
    "parties": {"others": ["str"], "*": ("str", {"name": "str", "role": "str", "withhold": ["str"]})},
    "vendors": ["str"], "history": "str",
    "readers": {"*": {"who": "str", "party": "str", "knows": "str", "wants": "str", "voice": "str"}},
    "writing": {"people": "str", "rules": ["str"]},
    "facts": {"dir": "str", "max_age_days": "int"},
    "tools": {"diagram": "str", "sketch": "str", "docs": {"*": "str"}},
    "diagrams": {"dir": "str", "snapshots": "str", "style": "str"},
    "state_file": "str", "meetings_dir": "str", "templates_dir": "str",
    "registers": {"*": {"*": None}},
    "links": [{"from": "str", "col": "str", "to": "str", "field": "str"}],
    "scan": ["str"], "ignore": ["str"], "ignore_refs": ["str"],
    "terminology": {"*": "str"},
    "documents": [{
        "id": "str", "name": "str", "sharing": "str", "to": ["str"], "stage": "str", "readers": ["str"],
        "template": "str", "source": "str", "output": "str", "build": "str",
        "version": "str", "status": "str",
    }],
    "playbooks": ["str"],
    "outbound": {"paths": ["str"], "internal_terms": ["str"]},
    "confidential_terms": ["str"], "external_tools": ["str"], "readonly": ["str"],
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
    "writing": "write-doc 之後寫的內容照這裡的規則。既有的文件不會跟著改。",
    "facts": "max_age_days 調小，事實登記表裡會有更多列被 lint 列為該重查。",
    "tools": "只記用哪個工具，skill 照著選。工具本身要另外接上；寫了沒接的工具不會有作用。",
    "diagrams": "draw-it 把圖與留底放到這些路徑。改路徑不會搬既有的檔案；留底的路徑建議同時加進 readonly。",
    "state_file": "status 與 where-are-we 讀這個檔案當現況。舊檔案的內容不會被搬過去。",
    "meetings_dir": "before-meeting、after-meeting 在這裡建會議資料夾。既有的會議資料夾不會被搬。",
    "templates_dir": "write-doc 到這裡找公司範本。",
    "registers": "沒列進來的登記表，指令就看不到。remind 是 true 的登記表（預設的備忘 N）每次開 session 都會把還有效的列印出來。改 path 或欄名是讓設定配合既有的檔案；改 id 的樣式會改變 lint 把哪些字當成編號。",
    "links": "lint 檢查這兩份登記表互相對不對得上；status 用它算哪個決策被最多問題卡住。",
    "scan": "lint 只在這些檔案裡找不存在的編號與不該出現的用語。",
    "ignore": "預設不掃 archived、templates、.git；自己寫的話，這三個要再列一次。",
    "ignore_refs": "列在這裡的字不會被 lint 當成編號。",
    "terminology": "加一條就掃整個專案（唯讀範圍除外），既有檔案裡出現的每一處都會變成 lint 的提醒。",
    "documents": "archkit docs、lint、outbound 都讀這份清單。改 output 會影響「內部文件放進外寄範圍」的檢查；改 to 會改變 outbound 加查哪一方的字眼。",
    "playbooks": "playbook skill 讀這裡列的幾份。列了找不到的名稱 lint 會報錯。",
    "outbound": "paths 決定 archkit outbound 預設掃哪裡，也決定文件的產出算不算放對地方；internal_terms 對所有收件方都查，清空的話 outbound 會拒絕判定通過。",
    "confidential_terms": "存檔後下一次工具呼叫就生效：對外查詢帶到任何一個就被擋。太短或太常見的詞會擋到正常的查詢。",
    "external_tools": "工具名稱含這些字串的都算對外查詢，會被保密詞檢查。預設的幾個拿不掉。",
    "readonly": "存檔後下一次工具呼叫就生效：符合的既有檔案不能改，新增檔案可以。把還在編輯的路徑放進來會擋到自己。",
}


# ---------- 設定 ----------

def find_root(start):
    p = Path(start).resolve()
    for d in [p, *p.parents]:
        if (d / CONFIG_NAME).is_file():
            return d
    return None


def load_config(root, config_path=None):
    path = Path(config_path) if config_path else root / CONFIG_NAME
    return build_config(json.loads(path.read_text(encoding="utf-8-sig")))


def build_config(user):
    """使用者寫的設定 → 實際生效的設定（補上預設值），形狀檢查的結果放在 _shape。"""
    if not isinstance(user, dict):
        raise ValueError("最外層要是一個物件")
    errs, warns = [], []
    check_shape(user, SCHEMA, CONFIG_NAME, errs, warns)
    cfg = dict(DEFAULT_CONFIG)
    cfg.update(user)  # 最上層的 key 整個換掉；只有 MERGE_KEYS 那幾組會跟預設值合併一層
    if not errs:
        for key in MERGE_KEYS:
            cfg[key] = {**DEFAULT_CONFIG[key], **user.get(key, {})}
        # 對外工具只能加不能減：少列一個，保密詞就漏擋一個
        base = DEFAULT_CONFIG["external_tools"]
        cfg["external_tools"] = base + [t for t in user.get("external_tools", []) if t not in base]
    cfg["_shape"] = (errs, warns)
    return cfg


def check_shape(value, spec, where, errs, warns):
    if spec is None:
        return
    if isinstance(spec, tuple):
        tries = []
        for alt in spec:
            e, w = [], []
            check_shape(value, alt, where, e, w)
            if not e:
                warns.extend(w)
                return
            tries.append(e)
        same_kind = [e for alt, e in zip(spec, tries) if isinstance(alt, dict) and isinstance(value, dict)]
        errs.extend(same_kind[0] if same_kind else [f"{where} 要是字串，或是寫了 name 的物件"])
        return
    if isinstance(spec, str):
        ok = {
            "str": isinstance(value, str),
            "bool": isinstance(value, bool),
            "int": isinstance(value, int) and not isinstance(value, bool),
        }[spec]
        if not ok:
            errs.append(f"{where} 要是{TYPE_NAMES[spec]}")
    elif isinstance(spec, list):
        if not isinstance(value, list):
            errs.append(f"{where} 要是陣列")
            return
        for i, v in enumerate(value):
            check_shape(v, spec[0], f"{where}[{i}]", errs, warns)
    else:
        if not isinstance(value, dict):
            errs.append(f"{where} 要是物件")
            return
        for k, v in value.items():
            if k in spec:
                check_shape(v, spec[k], f"{where}.{k}", errs, warns)
            elif "*" in spec:
                check_shape(v, spec["*"], f"{where}.{k}", errs, warns)
            else:
                warns.append(f"{where} 有不認得的欄位「{k}」，是不是打錯字")


def plugin_version():
    try:
        return json.loads((PLUGIN_ROOT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))["version"]
    except (OSError, ValueError, KeyError):
        return "unknown"


def matches(rel, globs):
    return next((g for g in globs if fnmatch.fnmatch(rel, g)), None)


# ---------- 登記表 ----------

class Register:
    def __init__(self, key, spec, root):
        self.key, self.spec = key, spec
        self.path = root / spec["path"]
        self.id_re = re.compile(r"(?<![A-Za-z0-9])(?:%s)(?![0-9])" % spec["id"])
        self.is_md = self.path.suffix.lower() == ".md"
        self.rows, self.problems = [], []
        if not self.path.is_file():
            if not spec.get("optional"):  # optional 的登記表還沒建檔不算錯
                self.problems.append(f"{spec['path']}：找不到檔案")
            return
        lines = self.path.read_text(encoding="utf-8-sig").replace("\r\n", "\n").split("\n")
        (self._load_md if self.is_md else self._load_tsv)(lines)

    def _load_tsv(self, lines):
        header = lines[0].split("\t")
        id_col = self.spec.get("id_col", "id")
        if id_col not in header:
            self.problems.append(f"{self.spec['path']}：表頭沒有 {id_col} 欄")
            return
        for role in ("title", "to", "owner", "due", "status", "date", "recheck"):
            col = self.spec.get(role)
            if col and col not in header:
                self.problems.append(f"{self.spec['path']}：設定的 {role} 欄「{col}」不在表頭裡")
        for n, line in enumerate(lines[1:], 2):
            if not line.strip():
                continue
            cells = line.split("\t")
            if len(cells) != len(header):
                self.problems.append(f"{self.spec['path']}:{n}：有 {len(cells)} 欄，表頭是 {len(header)} 欄")
            row = dict(zip(header, cells))
            row["_id"], row["_line"] = row.get(id_col, "").strip(), n
            self.rows.append(row)

    def _load_md(self, lines):
        head = self.spec.get("heading", "### ")
        level = len(head.strip())
        start = re.compile(r"^%s(%s)\s*(.*)$" % (re.escape(head), self.spec["id"]))
        other_heading = re.compile(r"^#{1,%d}\s" % level)
        field = re.compile(r"^- \*\*(.+?)\*\*\s*[：:]\s*(.*)$")
        cur = None
        for n, line in enumerate(lines, 1):
            m = start.match(line)
            if m:
                cur = {"_id": m.group(1), "_title": m.group(2).strip(), "_line": n}
                self.rows.append(cur)
            elif other_heading.match(line):
                cur = None
            elif cur is not None:
                f = field.match(line)
                if f:
                    cur[f.group(1)] = f.group(2).strip()

    def val(self, row, role):
        col = self.spec.get(role)
        if role == "title" and not col:
            return row.get("_title", "")
        return (row.get(col) or "").strip() if col else ""

    def tracks_status(self):
        return bool(self.spec.get("status"))

    def is_closed(self, row):
        status = self.val(row, "status")
        closed = self.spec.get("closed", [])
        if self.is_md:  # md 的狀態是一句話，看開頭
            return any(status.startswith(c) for c in closed)
        return status in closed

    def open_rows(self):
        if not self.tracks_status():
            return []
        return [r for r in self.rows if not self.is_closed(r)]

    def ids_in(self, text):
        return [m.group(0) for m in self.id_re.finditer(text or "")]


def load_registers(cfg, root):
    return {k: Register(k, spec, root) for k, spec in cfg["registers"].items()}


def parse_date(s):
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", s or "")
    if not m:
        return None
    try:
        return datetime.date(*map(int, m.groups()))
    except ValueError:
        return None


def overdue_rows(reg, today):
    out = []
    for r in reg.open_rows():
        d = parse_date(reg.val(r, "due"))
        if d and d < today:
            out.append((d, r))
    return sorted(out, key=lambda x: x[0])


def scan_files(cfg, root):
    seen = set()
    for pattern in cfg["scan"]:
        for p in root.glob(pattern):
            rel = p.relative_to(root).as_posix()
            if p in seen or not p.is_file() or p.stat().st_size > 2_000_000:
                continue
            if any(fnmatch.fnmatch(rel, ig) for ig in cfg["ignore"]):
                continue
            seen.add(p)
            yield p, rel


def link_counts(cfg, regs):
    """每個 link 的「to 那邊每一項，被幾個還沒結的 from 列指到」。"""
    out = []
    for link in cfg.get("links", []):
        a, b = regs.get(link["from"]), regs.get(link["to"])
        if not a or not b:
            continue
        blocked = defaultdict(list)
        for r in a.open_rows():
            for bid in b.ids_in(r.get(link["col"], "")):
                blocked[bid].append(r["_id"])
        out.append((link, a, b, blocked))
    return out


# ---------- 檢查 ----------

def lint_registers(cfg, root, today, regs):
    errs, warns = [], []
    defined = {}
    for key, reg in regs.items():
        errs += reg.problems
        ids = [r["_id"] for r in reg.rows]
        defined[key] = set(ids)
        for i, c in Counter(ids).items():
            if c > 1:
                errs.append(f"{reg.spec['path']}：{i} 出現 {c} 次")
        for r in reg.rows:
            if not re.fullmatch(reg.spec["id"], r["_id"]):
                errs.append(f"{reg.spec['path']}:{r['_line']}：編號「{r['_id']}」不符合 {reg.spec['id']}")
        nums = sorted(int(m.group(1)) for m in (re.search(r"(\d+)$", i) for i in ids) if m)
        if nums:
            missing = sorted(set(range(nums[0], nums[-1] + 1)) - set(nums))
            if missing:
                warns.append(f"{key}：編號跳號，缺 {missing[:8]}{'…' if len(missing) > 8 else ''}")
        open_rows = reg.open_rows()
        for role, label in (("owner", "負責人"), ("due", "期限")):
            if reg.spec.get(role) and open_rows and not reg.spec.get("remind"):
                empty = [r["_id"] for r in open_rows if not reg.val(r, role)]
                if empty:
                    warns.append(f"{key}：{len(empty)}/{len(open_rows)} 列還沒結、也沒填{label}")
        late = overdue_rows(reg, today)
        if late and reg.spec.get("remind"):
            ids = "、".join(r["_id"] for _, r in late[:5])
            warns.append(f"{key}：{len(late)} 則過了到期日還標成有效（{ids}）。確認還算不算數：不算就標失效，還算就改到期日")
        elif late:
            warns.append(f"{key}：{len(late)} 列逾期（最早 {late[0][0]} 的 {late[0][1]['_id']}）")
        if reg.spec.get("recheck") and reg.rows:
            max_age = cfg["facts"]["max_age_days"]
            dated = [(parse_date(reg.val(r, "recheck")), r) for r in reg.rows]
            undated = [r["_id"] for d, r in dated if not d]
            stale = sorted((d, r["_id"]) for d, r in dated if d and (today - d).days > max_age)
            if undated:
                warns.append(f"{key}：{len(undated)} 列沒有查證日期（{'、'.join(undated[:5])}）")
            if stale:
                warns.append(f"{key}：{len(stale)} 列超過 {max_age} 天沒重查（最舊 {stale[0][1]}，{stale[0][0]}）")

    ignore_refs = set(cfg.get("ignore_refs", []))
    terminology = {k: v for k, v in (cfg.get("terminology") or {}).items() if k}
    readonly = cfg.get("readonly", [])
    dangling, banned = defaultdict(list), defaultdict(list)
    for path, rel in scan_files(cfg, root):
        try:
            text = path.read_text(encoding="utf-8-sig")
        except (UnicodeDecodeError, OSError):
            continue
        fixable = not matches(rel, readonly)  # 唯讀的檔案改不了，用語就不檢查
        for n, line in enumerate(text.split("\n"), 1):
            for key, reg in regs.items():
                for rid in reg.ids_in(line):
                    if rid not in defined[key] and rid not in ignore_refs:
                        dangling[rid].append(f"{rel}:{n}")
            if fixable:
                for term in terminology:
                    if term in line:
                        banned[term].append(f"{rel}:{n}")
    for rid in sorted(dangling):
        where = dangling[rid]
        more = f" 等 {len(where)} 處" if len(where) > 3 else ""
        errs.append(f"{rid} 不存在，但被引用：{'、'.join(where[:3])}{more}")
    for term in sorted(banned):
        where = banned[term]
        more = f" 等 {len(where)} 處" if len(where) > 3 else ""
        warns.append(f"用語：「{term}」要寫成「{terminology[term]}」：{'、'.join(where[:3])}{more}")

    for link in cfg.get("links", []):
        a, b = regs.get(link["from"]), regs.get(link["to"])
        if not a or not b:
            errs.append(f"links 設定指到不存在的登記表：{link}")
            continue
        a2b = {r["_id"]: set(b.ids_in(r.get(link["col"], ""))) for r in a.rows}
        b2a = defaultdict(set)
        for r in b.rows:
            for aid in a.ids_in(r.get(link["field"], "")):
                b2a[aid].add(r["_id"])
        for aid in sorted(set(a2b) | set(b2a)):
            left, right = a2b.get(aid, set()), b2a.get(aid, set())
            if left != right:
                errs.append(
                    f"{aid} 兩邊對不上：{a.spec['path']} 的「{link['col']}」寫 {sorted(left) or '空'}，"
                    f"{b.spec['path']} 的「{link['field']}」提到它的是 {sorted(right) or '沒有'}"
                )
    return errs, warns


def lint_config(cfg, root, today):
    errs, warns = list(cfg["_shape"][0]), list(cfg["_shape"][1])
    if errs:  # 形狀不對就先不看內容
        return errs, warns
    stages = cfg["stages"]
    stage = cfg["stage"]
    if stage and stage not in stages:
        errs.append(f"{CONFIG_NAME}：stage「{stage}」不在 {'、'.join(stages)} 裡")
    if cfg["history"] not in HISTORY:
        errs.append(f"{CONFIG_NAME}：history 要寫 {' 或 '.join(HISTORY)}")
    if cfg["writing"]["people"] not in PEOPLE:
        errs.append(f"{CONFIG_NAME}：writing.people 要寫 {' 或 '.join(PEOPLE)}")
    nxt = cfg["next"]
    if nxt["date"]:
        d = parse_date(nxt["date"])
        if not d:
            errs.append(f"{CONFIG_NAME}：next.date「{nxt['date']}」要寫成 YYYY-MM-DD")
        elif d < today:
            warns.append(f"{CONFIG_NAME}：next 寫的 {nxt['date']}（{nxt['what'] or '沒寫是什麼'}）已經過了，該更新了")

    readers = cfg["readers"]
    outbound = cfg["outbound"]["paths"]
    pm = party_map(cfg)
    outsiders = [pid for pid in pm if pid != "us"]
    seen = set()
    for i, doc in enumerate(cfg["documents"]):
        did = doc.get("id") or f"第 {i + 1} 份"
        if not doc.get("id") or not doc.get("name"):
            errs.append(f"documents：{did} 少了 id 或 name")
        if doc.get("id") in seen:
            errs.append(f"documents：id「{doc['id']}」重複")
        seen.add(doc.get("id"))
        sharing = doc.get("sharing")
        if sharing not in SHARING:
            errs.append(f"documents：{did} 的 sharing 要寫 external 或 internal")
        if doc.get("stage") and doc["stage"] not in stages:
            errs.append(f"documents：{did} 的 stage「{doc['stage']}」不在 {'、'.join(stages)} 裡")
        for rid in doc.get("readers", []):
            if rid not in readers:
                errs.append(f"documents：{did} 的讀者「{rid}」沒有定義在 readers 裡")
        if sharing == "external" and not doc.get("readers"):
            warns.append(f"documents：{did} 是對外文件，還沒寫給誰看（readers）")
        to = doc.get("to", [])
        for pid in to:
            if pid not in pm:
                errs.append(f"documents：{did} 的收件方「{pid}」沒有定義在 parties 裡")
        if sharing == "internal" and [pid for pid in to if pid != "us"]:
            errs.append(f"documents：{did} 是內部文件，卻寫了要給 {'、'.join(pid for pid in to if pid != 'us')}")
        if sharing == "external" and not to and len(outsiders) > 1:
            warns.append(f"documents：{did} 是對外文件，外部有 {len(outsiders)} 方，還沒寫給哪幾方（to）")
        for rid in doc.get("readers", []):
            rp = (readers.get(rid) or {}).get("party")
            if to and rp and rp in pm and rp not in to:
                warns.append(f"documents：{did} 的讀者「{rid}」是 {party_name(pm, rp)} 的人，但收件方（to）沒有這一方")
        out = (doc.get("output") or "").rstrip("/")
        if out and outbound:
            in_outbound = bool(matches(out + "/x", outbound) or matches(out, outbound))
            if sharing == "internal" and in_outbound:
                errs.append(f"documents：{did} 是內部文件，產出卻放在外寄範圍 {out}")
            if sharing == "external" and not in_outbound:
                warns.append(f"documents：{did} 是對外文件，產出 {out} 不在外寄範圍 {outbound}，外寄前檢查掃不到它")
        tpl = doc.get("template")  # 原始檔還沒有是正常的（還沒開始寫），archkit docs 看得到
        if tpl and not (root / tpl).exists():
            warns.append(f"documents：{did} 的範本 {tpl} 還不存在")
    for rid, r in readers.items():
        if not r.get("who"):
            warns.append(f"readers：{rid} 沒寫是誰（who）")
        if r.get("party") and r["party"] not in pm:
            errs.append(f"readers：{rid} 的 party「{r['party']}」沒有定義在 parties 裡")

    for name in cfg["playbooks"]:
        if not find_playbook(name, root):
            errs.append(f"playbooks：找不到「{name}」。跑 archkit playbooks 看有哪些")
    return errs, warns


def cmd_lint(cfg, root, args):
    regs = load_registers(cfg, root)
    errs, warns = lint_config(cfg, root, args.today)
    e2, w2 = lint_registers(cfg, root, args.today, regs)
    errs, warns = errs + e2, warns + w2
    for w in warns:
        print("提醒  " + w)
    for e in errs:
        print("錯誤  " + e)
    total = sum(len(r.rows) for r in regs.values())
    print(f"\n檢查了 {len(regs)} 份登記表、{total} 列：{len(errs)} 個錯誤、{len(warns)} 個提醒")
    return 1 if errs else 0


# ---------- 現況 ----------

def party_map(cfg):
    """各方：代號 → {name, role, withhold}。舊寫法（值是字串、others 是名稱陣列）也認，others 的代號就是名稱。"""
    out = {}
    for pid, v in (cfg.get("parties") or {}).items():
        if pid == "others" and isinstance(v, list):
            for name in v:
                out[name] = {"name": name, "role": "", "withhold": []}
        elif isinstance(v, str):
            out[pid] = {"name": v, "role": "", "withhold": []}
        elif isinstance(v, dict):
            out[pid] = {"name": v.get("name", ""), "role": v.get("role", ""), "withhold": v.get("withhold", [])}
    return out


def party_name(pm, pid):
    return (pm.get(pid) or {}).get("name") or pid


def party_line(cfg):
    labels = {"us": "我方", "customer": "客戶"}
    bits, plain = [], []
    for pid, p in party_map(cfg).items():
        if not p["name"]:
            continue
        if pid in labels:
            bits.append(f"{labels[pid]} {p['name']}" + (f"（{p['role']}）" if p["role"] else ""))
        elif p["role"]:
            bits.append(f"{p['role']} {p['name']}")
        else:
            plain.append(p["name"])
    if plain:
        bits.append("其他 " + "、".join(plain))
    return "｜".join(bits)


def next_line(cfg, today):
    nxt = cfg["next"]
    d = parse_date(nxt["date"])
    if not d:
        return nxt["what"]
    days = (d - today).days
    when = "今天" if days == 0 else f"還有 {days} 天" if days > 0 else f"已經過了 {-days} 天"
    return f"{nxt['date']} {nxt['what']}（{when}）".replace(" （", "（")


def cmd_status(cfg, root, args):
    regs = load_registers(cfg, root)
    print(f"# archkit status（{args.today}）\n")
    print(f"- 階段：{cfg.get('stage') or '（沒填）'}")
    if next_line(cfg, args.today):
        print(f"- 下一個時間點：{next_line(cfg, args.today)}")
    if party_line(cfg):
        print(f"- {party_line(cfg)}")
    if cfg["vendors"]:
        print("- 廠商：" + "、".join(cfg["vendors"]))
    docs = cfg.get("documents", [])
    if docs:
        now = [d for d in docs if d.get("stage") == cfg.get("stage")]
        print(f"- 文件：登記了 {len(docs)} 份，這個階段的 {len(now)} 份（細節跑 archkit docs）")
    if cfg.get("playbooks"):
        print("- playbook：" + "、".join(cfg["playbooks"]))
    print()
    for key, reg in regs.items():
        print(f"## {key}　{reg.spec['path']}　共 {len(reg.rows)} 列")
        for p in reg.problems:
            print(f"- 讀檔有問題：{p}")
        if reg.tracks_status():
            open_rows = reg.open_rows()
            print(f"- 還沒結：{len(open_rows)}")
            if not reg.is_md:
                by = Counter(reg.val(r, "status") or "（空）" for r in reg.rows)
                print("- 狀態：" + "、".join(f"{s} {c}" for s, c in by.most_common()))
            unasked = [r for r in reg.rows if reg.val(r, "status") in reg.spec.get("unasked", [])]
            if reg.spec.get("unasked"):
                print(f"- 還沒問出去：{len(unasked)}")
            if reg.spec.get("to"):
                by_to = Counter(reg.val(r, "to") or "（沒寫對象）" for r in open_rows)
                print("- 還沒結的，依對象：" + "、".join(f"{s} {c}" for s, c in by_to.most_common()))
            for role, label in (("owner", "負責人"), ("due", "期限")):
                if reg.spec.get(role):
                    n = sum(1 for r in open_rows if not reg.val(r, role))
                    print(f"- 還沒結又沒填{label}：{n}")
                elif not reg.is_md:
                    print(f"- 這份表沒有{label}欄")
            late = overdue_rows(reg, args.today)
            if late:
                print(f"- 逾期 {len(late)} 列：")
                for d, r in late[:10]:
                    print(f"  - {r['_id']}（{d}，{reg.val(r, 'owner') or '沒有負責人'}）{reg.val(r, 'title')[:60]}")
        if reg.is_md and reg.tracks_status():
            for r in reg.rows:
                mark = "✓" if reg.is_closed(r) else " "
                print(f"  - [{mark}] {r['_id']} {reg.val(r, 'title')[:40]}｜{reg.val(r, 'status')[:50]}")
        if reg.spec.get("date") and reg.rows:
            print("- 最近 5 列：")
            for r in reg.rows[-5:]:
                print(f"  - {r['_id']}（{reg.val(r, 'date')[:10]}）{reg.val(r, 'title')[:70]}")
        print()

    for link, a, b, blocked in link_counts(cfg, regs):
        if not blocked:
            continue
        print(f"## 被最多還沒結的 {a.key} 卡住的 {b.key}")
        titles = {r["_id"]: b.val(r, "title") for r in b.rows}
        for bid, aids in sorted(blocked.items(), key=lambda kv: -len(kv[1]))[:8]:
            print(f"- {bid} {titles.get(bid, '')[:36]}：{len(aids)} 題（{' '.join(aids)}）")
        print()
    return 0


def cmd_brief():
    """SessionStart hook：一行現況。不是 archkit 專案、或任何地方出錯，就什麼都不印。"""
    root = find_root(os.environ.get("CLAUDE_PROJECT_DIR") or ".")
    if not root:
        return 0
    cfg = load_config(root)
    if cfg["_shape"][0]:
        print(f"archkit｜{CONFIG_NAME} 有問題，修好之前對外查詢會被擋。跑 archkit lint 看。")
        return 0
    regs = load_registers(cfg, root)
    today = datetime.date.today()
    bits = [f"階段 {cfg.get('stage') or '沒填'}"]
    if next_line(cfg, today):
        bits.append(f"下一個時間點 {next_line(cfg, today)}")
    broken, notes = False, []
    for key, reg in regs.items():
        broken = broken or bool(reg.problems)
        if not reg.tracks_status():
            continue
        open_rows = reg.open_rows()
        if reg.spec.get("remind"):  # 備忘：還有效的每一則都印出來，這就是專案的記憶
            for r in open_rows:
                until = reg.val(r, "due")
                d = parse_date(until)
                tail = "（已過到期日，先確認還算不算數）" if d and d < today else f"（到 {until}）" if until else ""
                notes.append(f"- {r['_id']} {reg.val(r, 'title')[:120]}{tail}")
            continue
        extra = []
        unasked = [r for r in open_rows if reg.val(r, "status") in reg.spec.get("unasked", [])]
        if unasked:
            extra.append(f"{len(unasked)} 沒問出去")
        late = overdue_rows(reg, today)
        if late:
            extra.append(f"{len(late)} 逾期")
        bits.append(f"{key} 還沒結 {len(open_rows)}" + (f"（{'、'.join(extra)}）" if extra else ""))
    if broken:
        bits.append("登記表讀檔有問題，跑 archkit lint")
    print("archkit｜" + "｜".join(bits) + "。要看細節跑 archkit status。")
    if notes:
        print(f"這個專案目前有效的備忘（{len(notes)} 則）：")
        for line in notes[:12]:
            print(line)
        if len(notes) > 12:
            print(f"…還有 {len(notes) - 12} 則，跑 archkit open N")
    return 0


def cmd_open(cfg, root, args):
    regs = load_registers(cfg, root)
    reg = regs.get(args.register)
    if not reg:
        print(f"沒有叫 {args.register} 的登記表，有的是：{'、'.join(regs)}", file=sys.stderr)
        return 2
    rows = reg.open_rows() if reg.tracks_status() else reg.rows
    if args.to:
        rows = [r for r in rows if args.to in reg.val(r, "to")]
    links = [l for l in cfg.get("links", []) if l["from"] == args.register]
    for r in rows:
        parts = [r["_id"]]
        for role in ("to", "status", "owner", "due"):
            if reg.spec.get(role):
                parts.append(reg.val(r, role) or "-")
        for l in links:
            parts.append(r.get(l["col"], "") or "-")
        parts.append(reg.val(r, "title"))
        print("\t".join(parts))
    print(f"\n{len(rows)} 列", file=sys.stderr)
    return 0


# ---------- 編號與寫入 ----------

def next_ids(reg, count):
    best, sample = 0, None
    for r in reg.rows:
        m = re.search(r"^(.*?)(\d+)$", r["_id"])
        if m and int(m.group(2)) >= best:
            best, sample = int(m.group(2)), m
    if sample:
        prefix, width = sample.group(1), len(sample.group(2))
    else:  # 空表：從 id 樣式猜，例如 Q\d{3}
        m = re.match(r"^(.*?)\\d\{(\d+)\}$", reg.spec["id"])
        if not m:
            return None
        prefix, width = m.group(1), int(m.group(2))
    return [f"{prefix}{best + i:0{width}d}" for i in range(1, count + 1)]


def cmd_next_id(cfg, root, args):
    regs = load_registers(cfg, root)
    reg = regs.get(args.register)
    if not reg:
        print(f"沒有叫 {args.register} 的登記表", file=sys.stderr)
        return 2
    ids = next_ids(reg, args.count)
    if ids is None:
        print(f"表是空的，而且從 {reg.spec['id']} 猜不出編號格式，請手動給第一個", file=sys.stderr)
        return 2
    print("\n".join(ids))
    return 0


def read_tsv_raw(path):
    raw = path.read_bytes()
    bom = raw.startswith(codecs.BOM_UTF8)
    text = raw.decode("utf-8-sig")
    nl = "\r\n" if "\r\n" in text else "\n"
    lines = text.replace("\r\n", "\n").split("\n")
    while lines and lines[-1] == "":
        lines.pop()
    return lines, nl, bom


def write_tsv_raw(path, lines, nl, bom):
    path.write_bytes((codecs.BOM_UTF8 if bom else b"") + (nl.join(lines) + nl).encode("utf-8"))


def parse_assignments(pairs, header, id_col):
    out = {}
    for pair in pairs:
        if "=" not in pair:
            raise ValueError(f"「{pair}」要寫成 欄=值")
        k, v = pair.split("=", 1)
        if k == id_col:
            raise ValueError("編號不能改；加列時編號自動給")
        if k not in header:
            raise ValueError(f"沒有「{k}」這一欄，有的是：{'、'.join(header)}")
        out[k] = re.sub(r"\s*[\r\n]+\s*", " / ", v).replace("\t", " ").strip()
    return out


def tsv_register(regs, key):
    reg = regs.get(key)
    if not reg:
        raise ValueError(f"沒有叫 {key} 的登記表，有的是：{'、'.join(regs)}")
    if reg.is_md:
        raise ValueError(f"{reg.spec['path']} 是 Markdown 登記表，直接編輯檔案（一項一個小節）")
    if reg.problems:
        raise ValueError("這份表有問題，先修好再寫：" + "；".join(reg.problems[:3]))
    if not reg.path.is_file():
        raise ValueError(f"{reg.spec['path']} 還沒建立，先跑 archkit init")
    return reg


def cmd_add(cfg, root, args):
    regs = load_registers(cfg, root)
    try:
        reg = tsv_register(regs, args.register)
        lines, nl, bom = read_tsv_raw(reg.path)
        header = lines[0].split("\t")
        id_col = reg.spec.get("id_col", "id")
        values = parse_assignments(args.pairs, header, id_col)
    except ValueError as e:
        print(str(e), file=sys.stderr)
        return 2
    ids = next_ids(reg, 1)
    if ids is None:
        print(f"從 {reg.spec['id']} 猜不出編號格式，第一列請手動寫", file=sys.stderr)
        return 2
    values[id_col] = ids[0]
    status_col, date_col = reg.spec.get("status"), reg.spec.get("date")
    first = reg.spec.get("default_status") or (reg.spec.get("unasked") or [""])[0]
    if status_col and status_col not in values and first:
        values[status_col] = first
    if date_col and date_col in header and date_col not in values:
        values[date_col] = str(args.today)
    lines.append("\t".join(values.get(h, "") for h in header))
    write_tsv_raw(reg.path, lines, nl, bom)
    print(ids[0])
    return 0


def cmd_set(cfg, root, args):
    regs = load_registers(cfg, root)
    key = next((k for k, r in regs.items() if re.fullmatch(r.spec["id"], args.id)), None)
    try:
        if not key:
            raise ValueError(f"{args.id} 不像任何一份登記表的編號")
        reg = tsv_register(regs, key)
        lines, nl, bom = read_tsv_raw(reg.path)
        header = lines[0].split("\t")
        id_col = reg.spec.get("id_col", "id")
        values = parse_assignments(args.pairs, header, id_col)
        if not values:
            raise ValueError("沒有給要改的欄位")
    except ValueError as e:
        print(str(e), file=sys.stderr)
        return 2
    idx = header.index(id_col)
    hits = [i for i, line in enumerate(lines[1:], 1) if line.split("\t")[idx:idx + 1] == [args.id]]
    if len(hits) != 1:
        print(f"{reg.spec['path']} 裡 {args.id} 有 {len(hits)} 列，要剛好一列才改", file=sys.stderr)
        return 2
    cells = lines[hits[0]].split("\t")
    cells += [""] * (len(header) - len(cells))
    for k, v in values.items():
        i = header.index(k)
        print(f"{args.id} {k}：{cells[i] or '（空）'} → {v or '（空）'}")
        cells[i] = v
    lines[hits[0]] = "\t".join(cells)
    write_tsv_raw(reg.path, lines, nl, bom)
    return 0


# ---------- 文件與外寄 ----------

def count_files(path):
    if path.is_file():
        return 1
    return sum(1 for p in path.rglob("*") if p.is_file() and not p.name.startswith((".", "~$")))


def cmd_docs(cfg, root, args):
    docs = cfg.get("documents", [])
    tdir = cfg.get("templates_dir", "templates")
    if not docs:
        print("archkit.json 的 documents 是空的：還沒登記這個專案要寫哪些文件。")
    used = set()
    order = {s: i for i, s in enumerate(cfg["stages"])}
    for doc in sorted(docs, key=lambda d: order.get(d.get("stage"), 99)):
        bits = [
            doc.get("id", "?"), doc.get("name", "?"), doc.get("stage") or "階段沒填",
            SHARING.get(doc.get("sharing"), "對外或內部沒填"),
            " ".join(x for x in (doc.get("version"), doc.get("status")) if x) or "狀態沒填",
            "給 " + "、".join(doc["readers"]) if doc.get("readers") else "讀者沒填",
        ]
        if doc.get("to"):
            pm = party_map(cfg)
            bits.append("收件 " + "、".join(party_name(pm, pid) for pid in doc["to"]))
        tpl = doc.get("template")
        if tpl:
            used.add(Path(tpl).as_posix())
            bits.append(f"範本 {tpl}（{'有' if (root / tpl).exists() else '還沒放'}）")
        else:
            bits.append("範本 沒指定")
        src = doc.get("source")
        if src:
            bits.append(f"原始檔 {src}（{'有' if (root / src).exists() else '還沒有'}）")
        out = doc.get("output")
        if out:
            n = count_files(root / out) if (root / out).exists() else 0
            bits.append(f"產出 {out}（{n} 個檔）")
        if doc.get("build"):
            bits.append(f"建置 {doc['build']}")
        mark = "→" if cfg.get("stage") and doc.get("stage") == cfg.get("stage") else " "
        print(f"{mark} " + "｜".join(bits))
    if docs and cfg.get("stage"):
        print(f"\n→ 是目前階段（{cfg['stage']}）的文件")

    troot = root / tdir
    files = sorted(
        p.relative_to(root).as_posix() for p in troot.rglob("*")
        if p.is_file() and not p.name.startswith((".", "~$"))
    ) if troot.is_dir() else []
    loose = [f for f in files if f not in used]
    print()
    if not files:
        print(f"{tdir}/ 是空的。archkit 不附文件範本：把公司的範本放進 {tdir}/，再寫進 documents 的 template。")
    elif loose:
        print(f"{tdir}/ 裡還沒對到任何文件的範本：")
        for f in loose:
            print(f"  - {f}")
    return 0


def plain(xml):
    return html.unescape(re.sub(r"<[^>]+>", "", xml))


def text_parts(path):
    """回傳 [(位置, 文字)]；讀不了就回傳 None。"""
    ext = path.suffix.lower()
    try:
        if ext in TEXT_EXT:
            text = path.read_text(encoding="utf-8-sig", errors="replace")
            return [(str(n), line) for n, line in enumerate(text.split("\n"), 1)]
        if ext in ZIP_EXT:
            parts = []
            with zipfile.ZipFile(path) as z:
                for name in z.namelist():
                    if name.endswith(".xml"):
                        parts.append((name, plain(z.read(name).decode("utf-8", errors="replace"))))
            return parts
    except (OSError, zipfile.BadZipFile):
        return None
    return None


def outbound_files(cfg, root, given):
    seen, out = set(), []

    def add(p):
        if p.is_dir():
            for q in sorted(p.rglob("*")):
                add(q)
        elif p.is_file() and p not in seen and not p.name.startswith((".", "~$")):
            seen.add(p)
            out.append(p)

    if given:
        for g in given:
            p = Path(g)
            add(p if p.is_absolute() else (Path.cwd() / p))
    else:
        for pattern in (cfg.get("outbound") or {}).get("paths", []):
            for p in sorted(root.glob(pattern)):
                add(p)
    return out


def doc_recipients(cfg, rel):
    """這個檔案屬於哪幾份登記過的文件（看 output 與 source），回傳它們的收件方。"""
    out = []
    for doc in cfg.get("documents", []):
        for key in ("output", "source"):
            base = (doc.get(key) or "").rstrip("/")
            if base and (rel == base or rel.startswith(base + "/")):
                out += [pid for pid in doc.get("to", []) if pid not in out]
    return out


def cmd_outbound(cfg, root, args):
    pm = party_map(cfg)
    unknown = [pid for pid in args.to if pid not in pm]
    if unknown:
        print(f"parties 裡沒有「{'、'.join(unknown)}」。有的是：{'、'.join(pm) or '（還沒定義）'}", file=sys.stderr)
        return 2
    terms = [t for t in (cfg.get("outbound") or {}).get("internal_terms", []) if t]
    files = outbound_files(cfg, root, args.paths)
    if not terms and not any(pm[pid]["withhold"] for pid in args.to):
        print(f"{CONFIG_NAME} 的 outbound.internal_terms 是空的，沒有東西可以比對。先列出不能外流的用語。")
        return 2
    hits, unread, checked_for = [], [], {}
    for p in files:
        try:
            rel = p.resolve().relative_to(root).as_posix()
        except ValueError:
            rel = str(p)
        parts = text_parts(p)
        if parts is None:
            unread.append(rel)
            continue
        # 收件方：指令給了就用指令的；沒給就看這個檔案屬於哪份文件
        wanted = [(t, "") for t in terms]
        for pid in args.to or doc_recipients(cfg, rel):
            if pid == "us" or pid not in pm:
                continue
            extra = [t for t in pm[pid]["withhold"] if t]
            checked_for[pid] = len(extra)
            wanted += [(t, f"（不給{party_name(pm, pid)}看）") for t in extra]
        for where, text in parts:
            low = text.lower()
            for t, note in wanted:
                i = low.find(t.lower())
                if i >= 0:
                    snippet = text[max(0, i - 15):i + len(t) + 15].replace("\n", " ").strip()
                    hits.append(f"{rel}:{where}：「{t}」{note}…{snippet}…")
    for h in hits:
        print("命中  " + h)
    if unread:
        print("沒辦法檢查、要自己打開看的檔案（PDF、圖片、舊格式）：")
        for u in unread:
            print(f"  - {u}")
    print(f"\n檢查了 {len(files) - len(unread)} 個檔案、{len(terms)} 個內部用語：{len(hits)} 處命中，{len(unread)} 個檔案沒辦法檢查")
    if checked_for:
        print("依收件方加查：" + "、".join(f"{party_name(pm, pid)}（{n} 個字眼）" for pid, n in checked_for.items()))
    elif len([pid for pid in pm if pid != "us"]) > 1:
        print("沒有指定收件方，只查了共通的內部用語。要照收件方查，加 --to <代號>，或在 documents 寫 to。")
    return 1 if hits else 0


# ---------- playbook ----------

def front_matter(path):
    meta = {}
    try:
        lines = path.read_text(encoding="utf-8-sig").split("\n")
    except OSError:
        return meta
    if lines and lines[0].strip() == "---":
        for line in lines[1:]:
            if line.strip() == "---":
                break
            if ":" in line:
                k, v = line.split(":", 1)
                meta[k.strip()] = v.strip()
    return meta


def find_playbook(name, root):
    """名稱先當成專案裡的路徑找，再找 plugin 附的。"""
    if root:
        p = root / name
        if p.is_file():
            return p
    p = PLUGIN_ROOT / "playbooks" / f"{name}.md"
    return p if p.is_file() else None


def cmd_playbooks(cfg, root, args):
    if args.name:
        p = find_playbook(args.name, root)
        if not p:
            print(f"找不到 playbook「{args.name}」", file=sys.stderr)
            return 2
        sys.stdout.write(p.read_text(encoding="utf-8-sig"))
        return 0
    enabled = (cfg or {}).get("playbooks", [])
    print("archkit 附的（* 是這個專案有掛的）：")
    for p in sorted((PLUGIN_ROOT / "playbooks").glob("*.md")):
        mark = "*" if p.stem in enabled else " "
        print(f"{mark} {p.stem}　{front_matter(p).get('description', '')}")
    local = [n for n in enabled if root and (root / n).is_file()]
    if local:
        print("\n專案自己的：")
        for n in local:
            print(f"* {n}　{front_matter(root / n).get('description', '')}")
    print("\n看內容：archkit playbooks <名稱>。要掛上，把名稱（或專案裡的路徑）加進 archkit.json 的 playbooks。")
    return 0


def dig(value, parts):
    """沿著路徑往下取值。回傳 (有沒有, 值)。"""
    for part in parts:
        if isinstance(value, dict) and part in value:
            value = value[part]
        elif isinstance(value, list) and part.isdigit() and int(part) < len(value):
            value = value[int(part)]
        else:
            return False, None
    return True, value


def spec_at(parts):
    """沿著 SCHEMA 走到某個設定路徑。回傳 (形狀, 查 EFFECTS 用的路徑, 問題)。形狀是 None 代表那一塊不檢查。"""
    def obj(spec):
        return next((a for a in spec if isinstance(a, dict)), spec[0]) if isinstance(spec, tuple) else spec

    spec, walked, pattern = SCHEMA, [], []
    for part in parts:
        spec = obj(spec)
        if isinstance(spec, list):
            spec = obj(spec[0])
            if part.isdigit():
                walked.append(part)
                continue
        if spec is None:
            return None, pattern, None
        here = ".".join(walked) or CONFIG_NAME
        if not isinstance(spec, dict):
            return None, pattern, f"{here} 是{TYPE_NAMES.get(spec, '一個值')}，底下沒有欄位。"
        if part in spec:
            spec = spec[part]
            pattern.append(part)
        elif "*" in spec:
            spec = spec["*"]
            pattern.append("*")
        else:
            near = difflib.get_close_matches(part, list(spec), n=1)
            guess = f"是不是要寫 {near[0]}？" if near else ""
            return None, pattern, f"archkit 不認得 {'.'.join(walked + [part])}：{here} 只認 {'、'.join(spec)}。{guess}寫進去也不會有指令或 skill 讀它。"
        walked.append(part)
    return spec, pattern, None


def describe(spec):
    if spec is None:
        return "沒有固定形狀，由讀它的指令決定認哪些欄位"
    if isinstance(spec, str):
        return TYPE_NAMES[spec]
    if isinstance(spec, list):
        return "陣列，可以任意增減；每一項是" + describe(spec[0])
    if isinstance(spec, tuple):
        return " 或 ".join(describe(a) for a in spec)
    named = [k for k in spec if k != "*"]
    if "*" in spec:
        fixed = f"（{'、'.join(named)} 有固定用途）" if named else ""
        return f"物件，key 自己取、幾個都可以{fixed}；每一個是" + describe(spec["*"])
    return f"物件，只認這幾個 key：{'、'.join(named)}"


def merge_rule(top):
    if top in MERGE_KEYS:
        return f"{top} 只寫其中幾個 key 時，其餘沿用預設值"
    if top == "external_tools":
        return "你寫的會加在預設清單後面，預設的拿不掉"
    return f"{top} 有寫就整個取代預設值，不會合併"


def effect_of(pattern):
    for n in range(len(pattern), 0, -1):
        hit = EFFECTS.get(".".join(pattern[:n]))
        if hit:
            return hit
    return ""


def show(value, limit=160):
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
    return text if len(text) <= limit else text[:limit] + "…"


def config_explain(cfg, key):
    if not key:
        for top, spec in SCHEMA.items():
            print(f"{top}\n  形狀：{describe(spec)}\n  合併：{merge_rule(top)}\n  改了會怎樣：{EFFECTS.get(top, '')}")
        return 0
    parts = key.split(".")
    spec, pattern, problem = spec_at(parts)
    if problem:
        print(problem)
        return 3
    print(key)
    print(f"  形狀：{describe(spec)}")
    found, default = dig(DEFAULT_CONFIG, parts)
    if found:
        print(f"  預設：{show(default)}")
    found, now = dig({k: v for k, v in cfg.items() if not k.startswith('_')}, parts)
    print(f"  現在：{show(now) if found else '（還沒有）'}")
    print(f"  合併：{merge_rule(parts[0])}")
    if effect_of(pattern):
        print(f"  改了會怎樣：{effect_of(pattern)}")
    return 0


def config_change(cfg, root, args):
    """改 archkit.json：先在副本上改、驗過，沒有新的錯誤才寫入。回傳碼 1 是會弄壞，3 是設定表達不了。"""
    path = Path(args.config) if args.config else root / CONFIG_NAME
    user = json.loads(path.read_text(encoding="utf-8-sig"))
    new = copy.deepcopy(user)
    changed = []
    for item in args.set:
        m = re.match(r"^([^=+\s]+)\s*(\+?=)(.*)$", item, re.S)
        if not m:
            print(f"「{item}」看不懂。寫成 key=值，或 key+=值（加進陣列）。", file=sys.stderr)
            return 2
        key, op, raw = m.group(1), m.group(2), m.group(3)
        try:
            value = json.loads(raw)
        except ValueError:
            value = raw
        parts = key.split(".")
        spec, pattern, problem = spec_at(parts)
        if problem:
            print(problem)
            return 3
        if op == "+=" and spec is not None and not isinstance(spec, list):
            print(f"{key} 不是陣列，不能用 +=。", file=sys.stderr)
            return 2
        node = new
        for part in parts[:-1]:
            if isinstance(node, list) and part.isdigit() and int(part) < len(node):
                node = node[int(part)]
            elif isinstance(node, dict):
                node = node.setdefault(part, {})
            else:
                print(f"{key}：走不到這個位置，{part} 的上一層不是物件。", file=sys.stderr)
                return 2
        last = parts[-1]
        if isinstance(node, list):
            if not (last.isdigit() and int(last) < len(node)):
                print(f"{key}：陣列裡沒有第 {last} 項。要加一項用 +=。", file=sys.stderr)
                return 2
            last = int(last)
        elif not isinstance(node, dict):
            print(f"{key}：上一層不是物件。", file=sys.stderr)
            return 2
        if op == "+=":
            current = node.get(last) if isinstance(node, dict) else node[last]
            if current is None:
                # 沒寫過的陣列：從實際生效的值開始加（對外工具除外，它本來就是追加）
                found, eff = dig(cfg, parts)
                current = list(eff) if found and isinstance(eff, list) and parts != ["external_tools"] else []
            if not isinstance(current, list):
                print(f"{key} 不是陣列，不能用 +=。", file=sys.stderr)
                return 2
            if value in current:
                print(f"{key} 裡已經有 {show(value)}，沒有改。")
                continue
            node[last] = current + [value]
        else:
            node[last] = value
        changed.append((parts, pattern))
    for key in args.unset:
        parts = key.split(".")
        found, _ = dig(new, parts[:-1])
        parent = dig(new, parts[:-1])[1] if found else None
        if not isinstance(parent, dict) or parts[-1] not in parent:
            print(f"{CONFIG_NAME} 裡沒有寫 {key}（現在用的是預設值），沒有東西可以拿掉。", file=sys.stderr)
            return 2
        del parent[parts[-1]]
        changed.append((parts, spec_at(parts)[1]))
    if not changed:
        return 0

    before, after = cfg, build_config(new)
    new_errs = [e for e in after["_shape"][0] if e not in before["_shape"][0]]
    unknown = [w for w in after["_shape"][1] if w not in before["_shape"][1]]
    if new_errs:
        print("沒有寫入。這樣改，設定的形狀會不對：")
        for e in new_errs:
            print("  " + e)
        return 1
    if unknown:
        print("沒有寫入。值裡面有 archkit 不認得的欄位，寫進去也不會有指令或 skill 讀它：")
        for w in unknown:
            print("  " + w)
        return 3
    new_warns = []
    if not after["_shape"][0]:
        be, bw = lint_config(before, root, args.today) if not before["_shape"][0] else ([], [])
        ae, aw = lint_config(after, root, args.today)
        broke = [e for e in ae if e not in be]
        if broke:
            print("沒有寫入。這樣改會多出這些錯誤：")
            for e in broke:
                print("  " + e)
            return 1
        new_warns = [w for w in aw if w not in bw]

    clean = lambda c: {k: v for k, v in c.items() if not k.startswith("_")}
    for parts, pattern in changed:
        was, now = dig(clean(before), parts), dig(clean(after), parts)
        if was[0] and now[0] and isinstance(was[1], list) and isinstance(now[1], list):
            added = [x for x in now[1] if x not in was[1]]
            gone = [x for x in was[1] if x not in now[1]]
            bits = ["加了 " + "、".join(show(x) for x in added)] * bool(added) + ["拿掉 " + "、".join(show(x) for x in gone)] * bool(gone)
            print(f"{'.'.join(parts)}：{'；'.join(bits) or '順序變了'}（共 {len(now[1])} 項）")
        else:
            print(f"{'.'.join(parts)}：{show(was[1]) if was[0] else '（沒有）'} → {show(now[1]) if now[0] else '（沒有）'}")
        if effect_of(pattern):
            print(f"  改了會怎樣：{effect_of(pattern)}")
    if new_warns:
        print("會多出這些提醒：")
        for w in new_warns:
            print("  " + w)
    if args.dry_run:
        print("試跑，沒有寫入。")
        return 0
    path.write_text(json.dumps(new, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"已寫入 {path.name}。")
    return 0


def cmd_config(cfg, root, args):
    if args.set or args.unset:
        return config_change(cfg, root, args)
    if args.explain:
        return config_explain(cfg, args.key)
    value = {k: v for k, v in cfg.items() if not k.startswith("_")}
    for part in (args.key.split(".") if args.key else []):
        if not isinstance(value, dict) or part not in value:
            print(f"設定裡沒有 {args.key}", file=sys.stderr)
            return 2
        value = value[part]
    print(value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, indent=2))
    return 0


# ---------- init ----------

def cmd_init(args):
    root = Path(args.root or ".").resolve()
    made = []
    cfg_path = root / CONFIG_NAME
    if not cfg_path.exists():
        cfg_path.write_text(json.dumps(STARTER_CONFIG, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        made.append(CONFIG_NAME)
    try:
        cfg = load_config(root)
    except ValueError as e:
        print(f"{CONFIG_NAME} 讀不了：{e}", file=sys.stderr)
        return 2
    custom = []
    for key, spec in cfg["registers"].items():
        p = root / spec["path"]
        if p.exists():
            continue
        if spec != DEFAULT_CONFIG["registers"].get(key):
            custom.append(spec["path"])  # 欄位是自訂的，不知道表頭該長怎樣
            continue
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(TEMPLATES[key], encoding="utf-8")
        made.append(spec["path"])
    if args.layout:
        for name, _ in LAYOUT:
            d = root / name
            if not d.exists():
                d.mkdir(parents=True)
                made.append(name + "/")
        state = root / DEFAULT_CONFIG["state_file"]
        if not state.exists():
            state.write_text(STATE_STUB.format(name=root.name), encoding="utf-8")
            made.append(DEFAULT_CONFIG["state_file"])
    print("建立了：" + "、".join(made) if made else "都已經有了，沒有動任何檔案")
    if custom:
        print("這幾份登記表還不存在，欄位又是自訂的，要自己建：" + "、".join(custom))
    if args.layout:
        print("\n資料夾各自放什麼：")
        for name, what in LAYOUT:
            print(f"  {name}/　{what}")
    return 0


# ---------- hook ----------

def cmd_guard():
    """PreToolUse hook。exit 2 會擋下這次工具呼叫，stderr 的文字會交給 Claude。"""
    try:
        data = json.load(sys.stdin)
    except ValueError:
        return 0
    tool = data.get("tool_name", "")
    inp = data.get("tool_input") or {}
    root = find_root(os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd") or ".")
    if not root:
        return 0  # 不是 archkit 專案，不管
    external = None
    try:
        cfg = load_config(root)
    except (ValueError, OSError) as e:
        cfg, external = None, f"{CONFIG_NAME} 讀不了（{e}）"
    if cfg and cfg["_shape"][0]:  # 形狀不對：保密詞不能信，唯讀範圍能用多少用多少
        external = f"{CONFIG_NAME} 有問題（{cfg['_shape'][0][0]}）"
        ro = cfg.get("readonly")
        cfg = {"readonly": [x for x in ro if isinstance(x, str)] if isinstance(ro, list) else []}

    defaults = DEFAULT_CONFIG["external_tools"]
    is_external = any(p in tool for p in (cfg or {}).get("external_tools", defaults))
    if is_external:
        if external:  # 保密這一關寧可擋錯
            print(f"archkit：{external}，修好之前不放行對外查詢。", file=sys.stderr)
            return 2
        text = json.dumps(inp, ensure_ascii=False).lower()
        hits = [t for t in cfg.get("confidential_terms", []) if t and t.lower() in text]
        if hits:
            print(
                "archkit：這次對外查詢帶了專案的保密詞（" + "、".join(hits) + "）。"
                "改用通用的技術關鍵字再查一次，不要帶客戶名、人名、案名。",
                file=sys.stderr,
            )
            return 2
        return 0

    if tool in WRITE_TOOLS and cfg:
        target = inp.get("file_path") or inp.get("notebook_path")
        if not target:
            return 0
        p = Path(target)
        p = (p if p.is_absolute() else root / p).resolve()
        try:
            rel = p.relative_to(root).as_posix()
        except ValueError:
            return 0
        hit = matches(rel, cfg.get("readonly", []))
        if hit and p.exists():
            print(
                f"archkit：{rel} 在唯讀範圍（{hit}），已經存在的檔案不改。"
                "要改內容就開新版本或新檔；真的要動這一份，先問使用者。",
                file=sys.stderr,
            )
            return 2
    return 0


def main():
    if len(sys.argv) > 1 and sys.argv[1] in ("guard", "brief"):
        try:
            return cmd_guard() if sys.argv[1] == "guard" else cmd_brief()
        except Exception:  # hook 自己壞掉不該卡住整個 session
            return 0

    ap = argparse.ArgumentParser(prog="archkit", description="專案登記表、文件清單與外寄前檢查")
    ap.add_argument("--version", action="version", version=f"archkit {plugin_version()}")
    ap.add_argument("--root", help="專案根目錄（預設從目前資料夾往上找 archkit.json）")
    ap.add_argument("--config", help="改用這份設定檔（測試用）")
    ap.add_argument("--today", type=datetime.date.fromisoformat, default=datetime.date.today(), help="把今天當成這一天")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("init", help="放一份起手設定檔與空的登記表")
    p.add_argument("--layout", action="store_true", help="連建議的資料夾與 state file 一起建")
    sub.add_parser("lint", help="檢查設定與登記表")
    sub.add_parser("status", help="階段、數字與卡點")
    p = sub.add_parser("open", help="列出還沒結的列")
    p.add_argument("register")
    p.add_argument("--to", help="只看對象含這個字的列")
    p = sub.add_parser("next-id", help="下一個可用編號")
    p.add_argument("register")
    p.add_argument("--count", type=int, default=1)
    p = sub.add_parser("add", help="加一列，編號自動給")
    p.add_argument("register")
    p.add_argument("pairs", nargs="*", metavar="欄=值")
    p = sub.add_parser("set", help="改某一列的欄位")
    p.add_argument("id")
    p.add_argument("pairs", nargs="*", metavar="欄=值")
    sub.add_parser("docs", help="這個專案要寫的文件與範本")
    p = sub.add_parser("outbound", help="外寄前檢查內部用語")
    p.add_argument("paths", nargs="*", help="只檢查這些檔案或資料夾（預設是 outbound.paths）")
    p.add_argument("--to", action="append", default=[], metavar="代號", help="收件的是哪一方（parties 的代號），可以給多次；加查那一方不能看到的字眼")
    p = sub.add_parser("playbooks", help="列出 playbook，或印出某一份")
    p.add_argument("name", nargs="?")
    p = sub.add_parser("config", help="印出實際生效的設定")
    p.add_argument("key", nargs="?", help="只看某一項，例如 facts.max_age_days")
    p.add_argument("--explain", action="store_true", help="這個設定是什麼形狀、能不能加 key、改了會怎樣")
    p.add_argument("--set", action="append", default=[], metavar="key=值", help="改設定，驗過才寫入。值是 JSON，不是 JSON 就當字串；key+=值 是加進陣列")
    p.add_argument("--unset", action="append", default=[], metavar="key", help="把這一項從設定檔拿掉，回到預設值")
    p.add_argument("--dry-run", action="store_true", help="只顯示會怎樣，不寫入")
    args = ap.parse_args()

    if args.cmd == "init":
        return cmd_init(args)
    root = Path(args.root).resolve() if args.root else find_root(".")
    has_config = bool(root) and (args.config or (root / CONFIG_NAME).is_file())
    if args.cmd == "playbooks" and not has_config:
        return cmd_playbooks(None, None, args)
    if not has_config:
        print(f"找不到 {CONFIG_NAME}。在專案根目錄跑 archkit init，或用 --root 指過去。", file=sys.stderr)
        return 2
    try:
        cfg = load_config(root, args.config)
    except ValueError as e:
        print(f"{CONFIG_NAME} 讀不了：{e}", file=sys.stderr)
        return 2
    fixing = args.cmd == "config" and (args.explain or args.set or args.unset)
    if cfg["_shape"][0] and args.cmd != "lint" and not fixing:  # 形狀不對的設定只讓 lint 與修設定的指令跑
        print(f"{CONFIG_NAME} 有問題，先修好：", file=sys.stderr)
        for e in cfg["_shape"][0]:
            print("  " + e, file=sys.stderr)
        return 2
    commands = {
        "lint": cmd_lint, "status": cmd_status, "open": cmd_open, "next-id": cmd_next_id,
        "add": cmd_add, "set": cmd_set, "docs": cmd_docs, "outbound": cmd_outbound,
        "playbooks": cmd_playbooks, "config": cmd_config,
    }
    return commands[args.cmd](cfg, root, args)


if __name__ == "__main__":
    sys.exit(main())
