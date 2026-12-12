"""extract 測試共用的東西：照真實檔案的結構組測試檔。

部件之間用關聯表（.rels）串起來，檔名故意跟順序不一致。"""

import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

from support import SCRIPT

REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
W = (
    'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
    ' xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006"'
    ' xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"'
)
P = (
    'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"'
    ' xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"'
    f' xmlns:r="{REL}"'
)
X = f'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="{REL}"'
ODF = " ".join(
    f'xmlns:{k}="urn:oasis:names:tc:opendocument:xmlns:{v}:1.0"'
    for k, v in (
        ("office", "office"),
        ("text", "text"),
        ("table", "table"),
        ("draw", "drawing"),
        ("presentation", "presentation"),
    )
)


def rels(*items):
    body = "".join(
        f'<Relationship Id="{i}" Type="{REL}/{kind}" Target="{target}"/>'
        for i, kind, target in items
    )
    return (
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        f"{body}</Relationships>"
    )


def run_extract(path):
    return subprocess.run(
        [sys.executable, "-B", str(SCRIPT), "extract", str(path)],
        capture_output=True,
        text=True,
        input="",
    )


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)

    def package(self, name, parts):
        path = self.dir / name
        with zipfile.ZipFile(path, "w") as z:
            for part, body in parts.items():
                z.writestr(part, body)
        return path

    def extract(self, name, parts):
        r = run_extract(self.package(name, parts))
        self.assertEqual(r.returncode, 0, r.stderr)
        return r
