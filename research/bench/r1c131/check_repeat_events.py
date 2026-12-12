"""Synthetic T1 controls. No files or external services."""
import json
import unittest
from collections import Counter

import repeat_events as events


def lines(rows):
    return (json.dumps(row).encode() for row in rows)


class RepeatEvents(unittest.TestCase):
    def test_codex(self):
        def row(**payload):
            return dict(type="response_item", payload=payload)

        code = """tools.mcp__codemap__pack({secret:1})
                  tools["mcp__codemap__pack"]({})
                  tools['mcp__codemap__rank']()
                  tools.mcp__codemap__search()"""
        wrapper = row(type="custom_tool_call", name="exec", call_id="secret", input=code)
        pack = row(type="function_call", namespace="mcp__codemap", name="pack",
                   call_id="private", arguments='{"seeds":["secret"]}')
        rows = [wrapper, wrapper, pack, pack,
                row(type="function_call", name="mcp__codemap__pack",
                    arguments='{"seeds":["secret"],"direction":"both","budget":0}'),
                row(type="custom_tool_call", name="exec", input="'tools.mcp__codemap__pack()'"),
                row(type="function_call", name="mcp__codemap__pack", arguments="{"),
                row(type="function_call_output", output=code),
                row(type="message", content=code),
                dict(type="session_meta", payload=pack)]
        diag = Counter()
        out = list(events.extract("codex", [b"broken", *lines(rows)], diag))
        self.assertEqual(out, [
            dict(kind="exec", candidate_pack=True, candidate_rank=True,
                 candidate_other_codemap=True),
            dict(kind="pack", label=1), dict(kind="pack", label=1),
            dict(kind="exec", unresolved_pack=True), dict(kind="invalid_pack")])
        self.assertEqual(diag, dict(malformed_rows=1, duplicate_calls=1, duplicate_wrappers=1))
        self.assertEqual(events.summarize(lines(out))["repeat_pack_requests"], 1)

    def test_claude(self):
        def pack(**args):
            return dict(type="tool_use", name="mcp__codemap__pack", input=args)

        blocks = [dict(type="text", text="secret"), pack(), pack(seeds=[]),
                  pack(seeds=["secret"]), pack(seeds=["secret"], direction="uses"),
                  pack(direction="both"), pack(seeds="secret"), pack(budget=True),
                  dict(type="tool_use", name="Bash", input={"command": "secret"})]
        rows = [dict(type=role, message=dict(content=blocks)) for role in ("user", "assistant")]
        out = list(events.extract("claude", lines(rows), Counter()))
        self.assertEqual(out, [dict(kind="pack", label=i) for i in (1, 1, 2, 3)]
                         + [dict(kind="invalid_pack")] * 3 + [dict(kind="other")])
        counts = events.summarize(lines(out + [dict(kind="secret")]))
        self.assertEqual(counts["events"], 8)
        self.assertEqual(counts["malformed_rows"], 1)
        self.assertNotIn("secret", json.dumps(counts))
