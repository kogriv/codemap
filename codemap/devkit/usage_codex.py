"""Project-scoped Codex requests. Only the transcript directory supplies files to open."""

from __future__ import annotations

import json
import os
import re
import time
from collections import Counter
from pathlib import Path

from codemap.devkit.usage import (_SHARE_BASIS, _SHELL_TRIVIA, _cli_command, _shell_commands,
                                  _ts, _unquote)

_PREFIX = "mcp__codemap__"
_TOOL = r"[a-z][a-z0-9_]{0,63}"
# Consume strings (including unfinished ones) and comments before trying member calls.
# The alternatives inside each string are disjoint, even on runs of backslashes.
_JS = re.compile(rf"""
    //[^\r\n]* | /\*.*?(?:\*/|\Z)
  | "(?:\\.|[^"\\])*+"? | '(?:\\.|[^'\\])*+'? | `(?:\\.|[^`\\])*+`?
  | (?P<call>(?<![\w$.])tools\s*
    (?:\.\s*{_PREFIX}{_TOOL}|\[\s*(?P<quote>['"`]){_PREFIX}{_TOOL}(?P=quote)\s*\])\s*\()
""", re.VERBOSE | re.DOTALL)
_LIMITS = ("Direct requests only, with unknown outcomes. Simple shell positions only. "
           "Wrapper candidates are literal calls in text, possibly unexecuted. "
           "Wrappers do not affect the share.")


def transcripts_dir() -> Path:
    return Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex") / "sessions"


def _invalid_constant(value):
    # json.loads otherwise accepts NaN and Infinity in requests.
    raise ValueError


def _object(raw) -> dict | None:
    if isinstance(raw, (str, bytes)):
        try:
            raw = json.loads(raw, parse_constant=_invalid_constant)
        except (ValueError, RecursionError):
            return None
    return raw if isinstance(raw, dict) else None


def _scope(payload, root: Path) -> bool | None:
    cwd = payload.get("cwd") if isinstance(payload, dict) else None
    if not isinstance(cwd, str) or "\0" in cwd or not Path(cwd).is_absolute():
        return None
    # Purely lexical. Even a valid-looking cwd need not exist on this machine.
    return Path(os.path.normpath(cwd)).is_relative_to(root)


def _requests(stream, root, since, now, diagnostics):
    scope = None
    for line in stream:
        row = _object(line)
        if not row or not isinstance(row.get("type"), str):
            diagnostics["malformed"] += 1
            continue
        payload = row.get("payload")
        if row["type"] in ("session_meta", "turn_context"):
            scope = _scope(payload, root)
            if scope is None:
                diagnostics["malformed"] += 1
            continue
        if row["type"] != "response_item":
            continue
        if not isinstance(payload, dict) or not isinstance(payload.get("type"), str):
            diagnostics["malformed"] += 1
            continue
        if payload["type"] not in ("function_call", "custom_tool_call"):
            continue
        ts = _ts(row)
        if ts is None:
            diagnostics["malformed"] += 1
        elif since <= ts <= now:
            if scope is None:
                diagnostics["missing_scope"] += 1
            elif scope:
                yield payload


def _shell(name, args):
    command = args.get("cmd" if name == "exec_command" else "command")
    if name == "shell":
        if not isinstance(command, list) or not command or not all(isinstance(s, str) for s in command):
            return None
        # An argv is already split. Only a shell's script argument has command separators.
        if command[0].rsplit("/", 1)[-1] not in ("sh", "bash", "zsh", "dash"):
            return [command]
        if len(command) < 3 or command[1] not in ("-c", "-lc"):
            return []
        command = command[2]
    if not isinstance(command, str) or not command.strip():
        return None

    # Non-POSIX shlex retains quotes but can split inside e.g. --arg="a; rg b".
    def protect(match):
        token = match[0]
        if token[0] in ("'", '"'):
            return token[0] + re.sub(r"""[;&|()\s'"\\]""", "_", token[1:-1]) + token[-1]
        return token

    return _shell_commands(_SHELL_TRIVIA.sub(protect, command))


def _classify(call):
    name = call.get("name")
    if not isinstance(name, str) or not name.strip():
        return None
    if call["type"] == "custom_tool_call":
        code = call.get("input")
        if not isinstance(code, str):
            return None
        if name in ("exec", "functions.exec"):
            return "wrapper", code
        return "other", None

    args = _object(call.get("arguments", {}))
    if args is None:
        return None
    if name.startswith(_PREFIX) or call.get("namespace") == "mcp__codemap":
        tool = name.removeprefix(_PREFIX)
        return ("mcp", tool) if re.fullmatch(_TOOL, tool) else None
    if name in ("exec_command", "shell_command", "shell") and call.get("namespace") in (None, "", "functions"):
        commands = _shell(name, args)
        return ("shell", commands) if commands is not None else None
    return "other", None


def _observations(stream, root, since, now, seen, diagnostics):
    for call in _requests(stream, root, since, now, diagnostics):
        identity = call.get("call_id") or call.get("id")
        observation = _classify(call)
        if not isinstance(identity, str) or not identity.strip() or observation is None:
            diagnostics["malformed"] += 1
        elif identity in seen:
            diagnostics["duplicates"] += 1
        else:
            seen.add(identity)
            yield observation


def _shell_counts(commands) -> tuple[bool, bool]:
    cli = grep = False
    for words in commands:
        cli |= _cli_command(words)
        if words[0] == "xargs":
            words = words[1:]
        if words and _unquote(words[0]).rsplit("/", 1)[-1] in ("grep", "egrep", "rg"):
            grep = True
    return cli, grep


def count(directory: Path, days: int, root: Path) -> dict:
    root = Path(os.path.abspath(root))
    now = time.time()
    since = now - days * 86400
    seen: set[str] = set()
    codemap = Counter()
    wrappers = Counter(total=0, candidates=0, mentions_only=0)
    diagnostics = Counter(missing_scope=0, malformed=0, duplicates=0, unreadable=0)
    files = cli = grep = 0
    for path in sorted(directory.rglob("*.jsonl")):
        try:
            if path.is_symlink() or not path.is_file():
                continue
            with path.open("rb") as stream:
                files += 1
                for kind, value in _observations(stream, root, since, now, seen, diagnostics):
                    if kind == "mcp":
                        codemap[value] += 1
                    elif kind == "shell":
                        uses_cli, uses_grep = _shell_counts(value)
                        cli += uses_cli
                        grep += uses_grep
                    elif kind == "wrapper":
                        wrappers["total"] += 1
                        if _PREFIX in value:
                            candidate = any(m["call"] for m in _JS.finditer(value))
                            wrappers["candidates" if candidate else "mentions_only"] += 1
        except OSError:
            diagnostics["unreadable"] += 1

    mcp = sum(codemap.values())
    numerator = mcp + cli
    denominator = numerator + grep
    return {"source": "codex", "scope": f"Session or turn cwd at or below {root}",
            "days": days, "files": files, "limitations": _LIMITS,
            "codemap": dict(codemap), "codemap_total": mcp, "codemap_cli_total": cli, "grep_total": grep,
            "wrappers": dict(wrappers), "diagnostics": dict(diagnostics),
            "share": {"basis": _SHARE_BASIS, "numerator": numerator, "denominator": denominator,
                      "fraction": numerator / denominator if denominator else None}}


def render(r: dict) -> str:
    fraction = r["share"]["fraction"]
    share = f"{100 * fraction:.0f} %" if fraction is not None else "—"
    w = r["wrappers"]
    lines = [f"# codemap usage — last {r['days']} day(s)", "",
             f"Source: {r['source']} ({r['files']} files scanned). Scope: {r['scope']}.", "",
             "| | requests |", "|---|---|",
             f"| codemap (MCP) | {r['codemap_total']} |",
             f"| codemap (CLI) | {r['codemap_cli_total']} |",
             f"| grep/rg | {r['grep_total']} |",
             f"| codemap share | {share} |", "",
             f"Share: {r['share']['basis']}. A shell request can count once for CLI and once for grep.", "",
             f"Exec wrappers: {w['total']} total, {w['candidates']} Codemap candidates, "
             f"{w['mentions_only']} mentions only.", ""]
    if r["codemap"]:
        lines.extend(["By tool: " + ", ".join(f"`{k}` {v}" for k, v in sorted(r["codemap"].items())), ""])
    lines.append("Diagnostics: " + ", ".join(f"{k} {v}" for k, v in r["diagnostics"].items()))
    return "\n".join([*lines, "", r["limitations"], ""])
