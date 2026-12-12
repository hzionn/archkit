"""測試共用的東西：編出來的小專案（Project）與幾組設定。"""

import atexit
import json
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "archkit.py"


CONFIG = {
    "registers": {
        "D": {
            "path": "tracking/decisions.tsv",
            "id": "D\\d{3}",
            "title": "decision",
            "date": "date",
        },
        "Q": {
            "path": "tracking/questions.tsv",
            "id": "Q\\d{3}",
            "title": "question",
            "to": "to",
            "owner": "owner",
            "due": "need_by",
            "status": "status",
            "unasked": ["new"],
            "closed": ["answered"],
        },
        "KD": {
            "path": "tracking/key-decisions.md",
            "id": "KD-\\d{2}",
            "status": "狀態",
            "closed": ["已定案"],
        },
    },
    "links": [{"from": "Q", "col": "blocks", "to": "KD", "field": "關聯"}],
    "confidential_terms": ["範例銀行", "Example Bank"],
    "readonly": ["inbound/*"],
}


DECISIONS = "id\tdate\tdecision\nD001\t2030-01-02\t區域選 A\n"


QUESTIONS = (
    "id\tto\tquestion\tblocks\towner\tneed_by\tstatus\n"
    "Q001\t客戶\t有沒有既有的網路\tKD-01\t架構師\t2030-01-05\tnew\n"
    "Q002\t原廠\t功能在這個區域有沒有\tKD-01\t\t\tanswered\n"
)


KEY_DECISIONS = (
    "# 關鍵決策\n\n### KD-01 區域\n\n- **狀態**：提案\n- **關聯**：D001；Q001、Q002\n"
)


_PROJECTS = []


@atexit.register
def _cleanup():
    for p in _PROJECTS:
        p.tmp.cleanup()


class Project:
    def __init__(
        self, questions=QUESTIONS, key_decisions=KEY_DECISIONS, extra=None, config=None
    ):
        self.tmp = tempfile.TemporaryDirectory()
        _PROJECTS.append(self)
        self.root = Path(self.tmp.name).resolve()
        self.write(
            "archkit.json", json.dumps({**CONFIG, **(config or {})}, ensure_ascii=False)
        )
        self.write("tracking/decisions.tsv", DECISIONS)
        self.write("tracking/questions.tsv", questions)
        self.write("tracking/key-decisions.md", key_decisions)
        for rel, body in (extra or {}).items():
            self.write(rel, body)

    def write(self, rel, body):
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(body, encoding="utf-8")

    def run(self, *args, stdin=None, env=None):
        return subprocess.run(
            [sys.executable, "-B", str(SCRIPT), *args],
            cwd=self.root,
            input=stdin or "",  # 不繼承外面的 stdin，讀 stdin 的指令才不會卡住
            capture_output=True,
            text=True,
            env={"PATH": "/usr/bin:/bin", **(env or {})},
        )

    def read(self, rel):
        return (self.root / rel).read_bytes().decode("utf-8")

    def guard(self, tool, tool_input):
        payload = json.dumps(
            {"tool_name": tool, "tool_input": tool_input, "cwd": str(self.root)}
        )
        return self.run("guard", stdin=payload)


DOCS = {
    "stage": "簽約",
    "parties": {"us": "範例雲端", "customer": "範例銀行"},
    "documents": [
        {
            "id": "sow",
            "name": "工作說明書",
            "stage": "簽約",
            "sharing": "external",
            "readers": ["it"],
            "template": "templates/sow.docx",
            "source": "src/sow",
            "output": "deliverables/sow",
        },
        {
            "id": "estimate",
            "name": "人天估算",
            "stage": "簽約",
            "sharing": "internal",
            "output": "internal/estimate",
        },
    ],
    "readers": {
        "it": {
            "who": "客戶資訊單位的工程師",
            "knows": "懂網路，不熟這朵雲",
            "wants": "知道要開哪些規則",
        }
    },
    "outbound": {"paths": ["deliverables/*"], "internal_terms": ["人天", "毛利"]},
}


def make_docx(path, xml):
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("word/document.xml", xml)


FACTS = dict(
    CONFIG,
    registers={
        **CONFIG["registers"],
        "F": {
            "path": "tracking/facts.tsv",
            "id": "F\\d{3}",
            "title": "claim",
            "date": "checked",
            "recheck": "checked",
            "optional": True,
        },
    },
)


FACT_ROWS = (
    "id\tclaim\tverdict\tsource\tmaturity\tchecked\n"
    "F001\t某服務支援私有端點\t成立\thttps://example.com/a\tGA\t2029-11-01\n"
    "F002\t某功能在某區域可用\t查不到\t\t\t\n"
)


NOTES = dict(
    CONFIG,
    registers={
        **CONFIG["registers"],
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
)


NOTE_ROWS = "id\tnote\twhy\tsince\tuntil\tstatus\n"


PARTIES = {
    "us": {"name": "範例雲端", "role": "經銷與導入"},
    "customer": {"name": "範例銀行", "role": "客戶"},
    "vendor": {"name": "範例原廠", "role": "原廠", "withhold": ["報價", "折扣"]},
    "disti": {"name": "範例代理", "role": "代理商", "withhold": ["客戶預算"]},
}
