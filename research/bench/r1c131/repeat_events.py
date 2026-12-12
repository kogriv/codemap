"""T1. Run extract once per frozen local stream. Transfer only stdout.
Local diagnostics go to stderr. Labels have meaning only within one stream.
Wrapper matches are lexical candidates. Aliases, generated code and template
expressions can be missed. No results or snapshot boundaries are inspected.
"""
import argparse
import json
import re
import sys
from collections import Counter

PREFIX = "mcp__codemap__"
KINDS = ("pack", "invalid_pack", "rank", "other_codemap", "other", "exec")
FLAGS = ("candidate_pack", "candidate_rank", "candidate_other_codemap",
         "unresolved_pack")
# Skip quoted data and comments before matching literal member calls.
JS = re.compile(r"""
    //[^\n]* | /\*.*?(?:\*/|\Z)
  | "(?:\\.|[^"\\])*" | '(?:\\.|[^'\\])*' | `(?:\\.|[^`\\])*`
  | (?<![\w$.])tools\s*
    (?:\.\s*mcp__codemap__(\w+)|\[\s*(['"`])mcp__codemap__(\w+)\2\s*\])
    \s*\(
""", re.X | re.S)


def wrapper(code):
    event = {"kind": "exec"}
    if PREFIX not in code:
        return event
    for match in JS.finditer(code):
        name = match[1] or match[3]
        if name:
            flag = name if name in ("pack", "rank") else "other_codemap"
            event["candidate_" + flag] = True
    if "candidate_pack" not in event and re.search(r"mcp__codemap__pack\b", code):
        event["unresolved_pack"] = True
    return event


def pack_key(args):
    if not isinstance(args, dict) or args.keys() - {"budget", "seeds", "direction"}:
        return None
    budget = args.get("budget", 2000)
    if type(budget) is not int or budget < 0:
        return None
    seeds = args.get("seeds")
    if seeds is None:
        seeds = []
    if not isinstance(seeds, list) or not all(isinstance(s, str) for s in seeds):
        return None
    direction = args.get("direction")
    if direction is not None and (not seeds or direction not in ("both", "uses")):
        return None
    return tuple(seeds), (direction or "both") if seeds else None


def decode(line):
    try:
        return json.loads(line)
    except (ValueError, RecursionError, UnicodeError):
        return None


def direct(call, source, labels):
    name = call["name"]
    if name.startswith(PREFIX):
        name = name[len(PREFIX):]
    elif source != "codex" or call.get("namespace") not in ("mcp__codemap", PREFIX, "codemap"):
        return {"kind": "other"}
    if name != "pack":
        return {"kind": "rank" if name == "rank" else "other_codemap"}
    args = call.get("input")
    if source == "codex":
        raw = call.get("arguments")
        args = decode(raw) if isinstance(raw, str) else None
    key = pack_key(args)
    if key is None:
        return {"kind": "invalid_pack"}
    return {"kind": "pack", "label": labels.setdefault(key, len(labels) + 1)}


def calls(row, source):
    if not isinstance(row, dict) or not isinstance(row.get("type"), str):
        return None
    if source == "codex":
        if row["type"] != "response_item":
            return ()
        item = row.get("payload")
        if not isinstance(item, dict) or not isinstance(item.get("type"), str):
            return None
        return (item,) if item["type"] in ("function_call", "custom_tool_call") else ()
    if row["type"] != "assistant":
        return ()
    message = row.get("message")
    if not isinstance(message, dict) or not isinstance(message.get("content"), list):
        return None
    return [b for b in message["content"] if isinstance(b, dict) and b.get("type") == "tool_use"]


def extract(source, lines, diagnostics):
    labels, seen = {}, set()
    markers = ((b'"custom_tool_call"', b'"function_call"') if source == "codex"
               else (b'"tool_use"',))
    for line in lines:
        # CLI input is bytes. Avoid decoding unrelated records, including large results.
        if (not any(marker in line for marker in markers)
                and line.lstrip().startswith(b"{") and line.rstrip().endswith(b"}")
                and b'"type"' in line):
            continue
        items = calls(decode(line), source)
        if items is None:
            diagnostics["malformed_rows"] += 1
            continue
        malformed = False
        for item in items:
            name = item.get("name")
            custom = item["type"] == "custom_tool_call"
            wrapped = custom and name == "exec"
            if not isinstance(name, str) or not name or (wrapped and not isinstance(item.get("input"), str)):
                malformed = True
                continue
            identity = item.get("call_id") or item.get("id")
            if isinstance(identity, str) and identity:
                token = (custom, identity)
                if token in seen:
                    diagnostics["duplicate_wrappers" if wrapped else "duplicate_calls"] += 1
                    continue
                seen.add(token)
            if wrapped:
                yield wrapper(item["input"])
            elif custom:
                yield {"kind": "other"}
            else:
                yield direct(item, source, labels)
        diagnostics["malformed_rows"] += int(malformed)


def summarize(lines):
    counts = Counter(dict.fromkeys((*KINDS, *FLAGS, "events", "malformed_rows"), 0))
    labels = set()
    for line in lines:
        event = decode(line)
        kind = event.get("kind") if isinstance(event, dict) else None
        if kind == "pack":
            label = event.get("label")
            valid = len(event) == 2 and type(label) is int and label > 0
        elif kind == "exec":
            valid = all(k in FLAGS and event[k] is True for k in event if k != "kind")
        else:
            valid = kind in KINDS and len(event) == 1
        if not valid:
            counts["malformed_rows"] += 1
            continue
        counts["events"] += 1
        counts[kind] += 1
        if kind == "pack":
            labels.add(label)
        elif kind == "exec":
            counts.update(k for k in FLAGS if k in event)
    counts["distinct_pack_keys"] = len(labels)
    counts["repeat_pack_requests"] = counts["pack"] - len(labels)
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("extract").add_argument("source", choices=("codex", "claude"))
    summary = commands.add_parser("summarize")
    for source in ("codex", "claude"):
        summary.add_argument(source, metavar="SANITIZED_" + source.upper())
    args = parser.parse_args()
    if args.command == "extract":
        diagnostics = Counter(malformed_rows=0, duplicate_calls=0, duplicate_wrappers=0)
        for event in extract(args.source, sys.stdin.buffer, diagnostics):
            print(json.dumps(event, separators=(",", ":")))
        print(json.dumps(diagnostics), file=sys.stderr)
    else:
        result = {}
        for source in ("codex", "claude"):
            with open(getattr(args, source), "rb") as stream:
                result[source] = summarize(stream)
        print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
