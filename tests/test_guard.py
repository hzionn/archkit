"""PreToolUse hook。"""

import json
import subprocess
import sys
import tempfile
import unittest

from support import CONFIG, SCRIPT, Project


class GuardTest(unittest.TestCase):
    def test_blocks_confidential_term_in_external_query(self):
        r = Project().guard("WebSearch", {"query": "example bank private link 限制"})
        self.assertEqual(r.returncode, 2)
        self.assertIn("保密詞", r.stderr)

    def test_allows_generic_external_query(self):
        self.assertEqual(
            Project()
            .guard("WebSearch", {"query": "private link limitations"})
            .returncode,
            0,
        )

    def test_external_mcp_tool_is_checked(self):
        r = Project().guard(
            "mcp__abc__microsoft_docs_search", {"query": "範例銀行 landing zone"}
        )
        self.assertEqual(r.returncode, 2)

    def test_internal_tool_may_mention_the_term(self):
        r = Project().guard("mcp__abc__search_files", {"query": "範例銀行 會議紀錄"})
        self.assertEqual(r.returncode, 0)

    def test_readonly_blocks_existing_file_only(self):
        p = Project(extra={"inbound/vendor/deck.md": "原件\n"})
        existing = p.guard(
            "Edit", {"file_path": str(p.root / "inbound/vendor/deck.md")}
        )
        self.assertEqual(existing.returncode, 2)
        self.assertIn("唯讀", existing.stderr)
        new = p.guard("Write", {"file_path": str(p.root / "inbound/vendor/new.md")})
        self.assertEqual(new.returncode, 0)
        elsewhere = p.guard(
            "Edit", {"file_path": str(p.root / "tracking/decisions.tsv")}
        )
        self.assertEqual(elsewhere.returncode, 0)

    def test_broken_config_blocks_external_but_not_writes(self):
        p = Project()
        p.write("archkit.json", "{ 壞掉的 json")
        self.assertEqual(p.guard("WebSearch", {"query": "anything"}).returncode, 2)
        self.assertEqual(
            p.guard(
                "Edit", {"file_path": str(p.root / "tracking/decisions.tsv")}
            ).returncode,
            0,
        )

    def test_misshapen_config_blocks_external_and_keeps_readonly(self):
        p = Project(
            config=dict(CONFIG, confidential_terms="範例銀行"),
            extra={"inbound/vendor/deck.md": "原件\n"},
        )
        r = p.guard("WebSearch", {"query": "anything"})
        self.assertEqual(r.returncode, 2)
        self.assertIn("confidential_terms 要是陣列", r.stderr)
        self.assertEqual(
            p.guard(
                "Edit", {"file_path": str(p.root / "inbound/vendor/deck.md")}
            ).returncode,
            2,
        )
        self.assertEqual(
            p.guard("Edit", {"file_path": str(p.root / "archkit.json")}).returncode, 0
        )

    def test_new_doc_lookup_tools_count_as_external(self):
        for tool in (
            "mcp__x__search_documents",
            "mcp__x__aws___get_regional_availability",
            "mcp__x__answer_query",
        ):
            self.assertEqual(
                Project().guard(tool, {"query": "範例銀行"}).returncode, 2, tool
            )

    def test_external_tools_add_to_the_defaults(self):
        p = Project(config=dict(CONFIG, external_tools=["my_search"]))
        self.assertEqual(p.guard("mcp__x__my_search", {"q": "範例銀行"}).returncode, 2)
        self.assertEqual(p.guard("WebSearch", {"query": "範例銀行"}).returncode, 2)
        tools = json.loads(p.run("config", "external_tools").stdout)
        self.assertIn("WebSearch", tools)
        self.assertEqual(tools.count("my_search"), 1)

    def test_internal_tools_allowlist_and_broken_config_blocks_all_mcp(self):
        p = Project(config=dict(CONFIG, internal_tools=["local_kb"]))
        self.assertEqual(
            p.guard("mcp__local_kb__search_documents", {"q": "範例銀行"}).returncode, 0
        )
        self.assertEqual(
            p.guard("mcp__tavily__search", {"q": "範例銀行"}).returncode, 2
        )
        p.write("archkit.json", "{ 壞掉")
        self.assertEqual(p.guard("mcp__custom__anything", {"q": "hello"}).returncode, 2)

    def test_bash_blocks_external_cli_with_confidential_term_only(self):
        p = Project()
        self.assertEqual(
            p.guard(
                "Bash", {"command": 'curl "https://api.example.com?q=範例銀行"'}
            ).returncode,
            2,
        )
        self.assertEqual(
            p.guard(
                "Bash", {"command": 'echo ok && gh search issues "Example Bank"'}
            ).returncode,
            2,
        )
        self.assertEqual(
            p.guard(
                "Bash", {"command": 'archkit add Q question="範例銀行用 az 登入"'}
            ).returncode,
            0,
        )
        self.assertEqual(
            p.guard("Bash", {"command": 'grep "範例銀行" notes.md'}).returncode, 0
        )
        p.write("archkit.json", "{ 壞掉")
        self.assertEqual(
            p.guard("Bash", {"command": "curl https://example.com"}).returncode, 2
        )
        self.assertEqual(p.guard("Bash", {"command": "archkit lint"}).returncode, 0)

    def test_bash_sees_through_loops_wrappers_and_paths(self):
        p = Project()
        for command in (
            "for u in a b; do curl https://example.com/範例銀行/$u; done",
            "if true; then wget https://example.com/範例銀行; fi",
            "/usr/bin/curl https://example.com/範例銀行",
            "command curl https://example.com/範例銀行",
            "time curl https://example.com/範例銀行",
            "{ curl https://example.com/範例銀行; }",
            "echo 範例銀行 | xargs -I {} curl https://example.com/{}",
            "TOKEN=x sudo -E env A=1 gh search issues 範例銀行",
            "bash -c 'curl https://example.com/範例銀行'",
            "x=$(aws s3 ls s3://範例銀行)",
        ):
            self.assertEqual(
                p.guard("Bash", {"command": command}).returncode, 2, command
            )

    def test_bash_leaves_local_commands_alone(self):
        p = Project()
        for command in (
            "cat > notes.md <<EOF\n範例銀行\nhttps://docs.example.com\nEOF",
            'grep -E "範例銀行|curl" notes.md',
            'echo "(aws) 範例銀行"',
            "ls gh-pages 範例銀行",
            "ls | xargs grep -l 範例銀行",
            "git commit -m '範例銀行：undo curl timeout'",
        ):
            self.assertEqual(
                p.guard("Bash", {"command": command}).returncode, 0, command
            )
        long_command = "echo 範例銀行 " + "xargs a " * 20000
        self.assertEqual(p.guard("Bash", {"command": long_command}).returncode, 0)

    def test_noop_outside_archkit_project(self):
        with tempfile.TemporaryDirectory() as d:
            payload = json.dumps(
                {
                    "tool_name": "WebSearch",
                    "tool_input": {"query": "範例銀行"},
                    "cwd": d,
                }
            )
            r = subprocess.run(
                [sys.executable, "-B", str(SCRIPT), "guard"],
                input=payload,
                capture_output=True,
                text=True,
                env={"PATH": "/usr/bin:/bin"},
            )
            self.assertEqual(r.returncode, 0)
