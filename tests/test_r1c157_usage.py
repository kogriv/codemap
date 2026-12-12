"""R1-C157. Replay only synthetic transcripts through the usage CLI."""

import json
import os
from datetime import datetime, timezone

import pytest

from codemap.cli import main
from codemap.devkit import usage, usage_codex

_OLD = "2000-01-01T00:00:00Z"
_STATS = "mcp__codemap__stats"


def _context(cwd, kind="session_meta"):
    return {"type": kind, "timestamp": _OLD, "payload": {"cwd": str(cwd)}}


def _call(identity, name=_STATS, **fields):
    payload = {"type": "function_call", "name": name, "call_id": identity, "arguments": "{}", **fields}
    return {"type": "response_item", "timestamp": datetime.now(timezone.utc).isoformat(), "payload": payload}


def _write(path, *rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")


def _run(capsys, root, *args, source="codex", fmt="json"):
    command = ["devkit", "usage", "--root", str(root), "--format", fmt, *args]
    if source:
        command.extend(["--source", source])
    assert main(command) == 0
    captured = capsys.readouterr()
    assert not captured.err
    return json.loads(captured.out) if fmt == "json" else captured.out


def test_claude_default_and_explicit_keep_original_report(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    root = tmp_path / "project"
    directory = usage.transcripts_dir(root)
    _write(directory / "codex.jsonl", _context(root), _call("a"))
    assert _run(capsys, root, source=None)["codemap_total"] == 0
    _write(directory / "claude.jsonl", {
        "type": "assistant", "timestamp": datetime.now(timezone.utc).isoformat(),
        "message": {"content": [{"type": "tool_use", "id": "a", "name": "Bash",
                                 "input": {"command": "codemap stats"}}]},
    })
    original = usage.count(directory, 7)
    assert original["codemap_total"] == original["grep_total"] == 0
    assert original["codemap_cli"] == {"codemap in Bash": 1}
    assert original["share"]["fraction"] == 1
    assert original["not_read"] == "Codex transcripts"
    for source in (None, "claude"):
        assert _run(capsys, root, source=source) == original
        assert _run(capsys, root, source=source, fmt="markdown") == usage.render(original)
    assert _run(capsys, root, "--transcripts", str(directory), source="claude") == original


def test_codex_directories(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    monkeypatch.delenv("CODEX_HOME", raising=False)
    root = tmp_path / "project"
    _write(tmp_path / ".codex/sessions/2026/12/a.jsonl", _context(root), _call("a"))
    assert _run(capsys, root)["codemap"] == {"stats": 1}
    monkeypatch.setenv("CODEX_HOME", str(tmp_path / "custom"))
    _write(tmp_path / "custom/sessions/b.jsonl", _context(root), _call("b", "mcp__codemap__query"))
    assert _run(capsys, root)["codemap"] == {"query": 1}
    assert _run(capsys, root, "--transcripts", str(tmp_path / "empty"))["files"] == 0


def test_scope_and_window_precede_global_deduplication(tmp_path):
    root = tmp_path / "project"
    first = tmp_path / "a.jsonl"
    _write(first, _call("a"), _context(tmp_path / "project-other"), _call("a"),
           _context(root / "sub/../child", "turn_context"),
           {**_call("a"), "timestamp": _OLD}, {**_call("a"), "timestamp": "2999-01-01T00:00:00Z"},
           _call("a", id="different"), _context("relative", "turn_context"), _call("ignored"),
           _context(root), {"type": "turn_context", "payload": []}, _call("ignored"),
           _context(root / "../elsewhere"), _call("outside"), _context(root), _call(None, id="b"))
    os.utime(first, (1, 1))
    _write(tmp_path / "b.jsonl", _call("no-context"), _context(root),
           _call("a", "mcp__codemap__query"), _call("b"), _call("different"))
    report = usage_codex.count(tmp_path, 7, root)
    assert report["codemap"] == {"stats": 3}
    assert report["diagnostics"] == {"malformed": 2, "missing_scope": 4, "duplicates": 2, "unreadable": 0}


def test_mixed_requests(tmp_path, capsys):
    _write(tmp_path / "s.jsonl", _context(tmp_path), _call("a"),
           _call("b", "stats", namespace="mcp__codemap"),
           _call("c", "exec_command", arguments=json.dumps({"cmd": "cd src\nuv run codemap stats | rg x; grep y"})),
           _call("d", "shell_command", arguments={"command": "find . | xargs rg x"}),
           _call("e", type="function_call_output"), _call("f", type="message", input="codemap stats"),
           _call("g", type="custom_tool_call_output"), _call("h", "stats", namespace="other"),
           _call("i", "exec_command", namespace="other", arguments={"cmd": "codemap stats"}))
    report = _run(capsys, tmp_path, "--transcripts", str(tmp_path))
    assert report["source"] == "codex" and str(tmp_path) in report["scope"]
    assert report["codemap"] == {"stats": 2}
    assert report["codemap_cli_total"] == 1 and report["grep_total"] == 2
    assert report["share"] == {"numerator": 3, "denominator": 5, "fraction": 0.6,
                               "basis": "(MCP + CLI) / (MCP + CLI + grep)"}
    markdown = _run(capsys, tmp_path, "--transcripts", str(tmp_path), fmt="markdown")
    assert "60 %" in markdown and report["share"]["basis"] in markdown


def test_shell_argv_and_data(tmp_path):
    _write(tmp_path / "s.jsonl", _context(tmp_path),
           _call("a", "shell", arguments={"command": ["/bin/bash", "-lc", "python3 -I -m codemap stats && rg x"]}),
           _call("b", "shell", arguments={"command": [".venv/bin/codemap", "query", "x; rg x"]}),
           _call("c", "shell", arguments={"command": ["rg", "x; codemap stats"]}),
           _call("d", "exec_command", arguments={"cmd": "printf 'x; grep y\nrg x' # ; rg y\n# codemap stats"}),
           _call("e", "shell_command", arguments={"command": 'echo --arg="x; rg y" | cat # ; grep x'}),
           _call("f", "shell", arguments={"command": ["echo", "x | rg y"]}))
    report = usage_codex.count(tmp_path, 7, tmp_path)
    assert report["codemap_cli_total"] == report["grep_total"] == 2


def test_wrappers_only(tmp_path, capsys):
    def wrapper(i, code, name="exec"):
        return _call(i, name, type="custom_tool_call", input=code)

    _write(tmp_path / "s.jsonl", _context(tmp_path),
           wrapper("a", "tools.mcp__codemap__query({}); tools.mcp__codemap__stats()"),
           wrapper("a", "tools.mcp__codemap__stats()"),
           wrapper("b", 'const x = "text"; tools["mcp__codemap__query"]({})', "functions.exec"),
           wrapper("c", "'tools.mcp__codemap__query()'; // tools.mcp__codemap__stats()"),
           wrapper("d", '/* tools["mcp__codemap__query"]() */ `tools.mcp__codemap__query()`'),
           wrapper("e", 'tools.exec_command({cmd:"codemap stats | rg x"})'),
           wrapper("f", 'tools["mcp__codemap__" + x]()'),
           wrapper("g", '"' + "\\" * 10000 + "tools.mcp__codemap__query()"))
    report = _run(capsys, tmp_path, "--transcripts", str(tmp_path))
    assert report["wrappers"] == {"total": 7, "candidates": 2, "mentions_only": 4}
    assert report["share"]["fraction"] is None and report["share"]["denominator"] == 0
    markdown = _run(capsys, tmp_path, "--transcripts", str(tmp_path), fmt="markdown")
    assert "| codemap share | — |" in markdown and "2 Codemap candidates" in markdown


def test_untrusted_input(tmp_path, capsys):
    private = "PRIVATE_CANARY"
    marker = tmp_path / "executed"
    script = f"touch '{marker}' # {private}"
    path = tmp_path / f"{private}.jsonl"
    _write(path, [], None, {"type": "response_item", "payload": 1}, _context(tmp_path / private),
           _call("", id=""), _call(["x"]), _call("a", []), _call("a", arguments="{"),
           _call("a", arguments='{"x":NaN}'), {**_call("bad"), "timestamp": None},
           _call("a", "shell", arguments={"command": [{}]}), _call("a", "exec", type="custom_tool_call", input=[]),
           _call("a", "mcp__codemap__bad\n" + private), _call("a", "mcp__codemap__" + "x" * 1000),
           {**_call("bad"), "timestamp": []}, {**_call("bad"), "timestamp": "invalid"},
           _call(private, arguments={"secret": private}), _call("a", "exec_command", arguments={"cmd": script}),
           _call("b", "exec", type="custom_tool_call", input=f"tools.exec_command({{cmd:{json.dumps(script)}}})"))
    with path.open("ab") as stream:
        stream.write(b'{invalid\n\xff\n' + b'[' * 2000 + b'\n')
    for fmt in ("json", "markdown"):
        report = _run(capsys, tmp_path, "--transcripts", str(tmp_path), fmt=fmt)
        assert private not in str(report) and "touch " not in str(report)
        if fmt == "json":
            assert report["codemap"] == {"stats": 1}
            assert report["diagnostics"]["malformed"] == 18
    assert not marker.exists()


def test_symlinked_transcript_is_skipped(tmp_path):
    target = tmp_path / "outside"
    _write(target, _context(tmp_path), _call("a"))
    try:
        (tmp_path / "link.jsonl").symlink_to(target)
    except OSError:
        pytest.skip("symlinks unavailable")
    assert usage_codex.count(tmp_path, 7, tmp_path)["files"] == 0
