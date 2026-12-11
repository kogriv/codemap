"""Cross-check one native baseline with go list and gopls on the same build."""

import argparse
import json
import re
import subprocess
from pathlib import Path


def json_stream(text):
    decoder = json.JSONDecoder()
    start = re.compile(r"\S")
    while match := start.search(text):
        value, end = decoder.raw_decode(text, match.start())
        yield value
        text = text[end:]


def check_imports(baseline, root):
    cmd = ["go", "list", "-json", "./..."]
    packages = subprocess.run(cmd, cwd=root, check=True, capture_output=True, text=True, timeout=180)
    go_list = {pkg["ImportPath"]: pkg for pkg in json_stream(packages.stdout)}
    differences = {}
    for query in baseline["queries"]:
        if query["kind"] != "imports":
            continue
        package = query["package"]
        row = go_list[package]
        fields = ["Imports"] if query["scope"] == "production" else ["TestImports", "XTestImports"]
        expected = {path for field in fields for path in row.get(field, [])
                    if path in go_list and path != package}
        actual = {item["to"] for item in baseline["answers"][query["id"]]["items"]}
        differences[query["id"]] = {
            "expected_count": len(expected),
            "actual_count": len(actual),
            "missing": sorted(expected - actual),
            "unexpected": sorted(actual - expected),
        }
    return differences


def point_arg(root, point):
    path = root / point["file"]
    line = point["line"]
    if "column" in point:
        return f"{path}:{line}:{point['column']}"
    source = path.read_bytes().splitlines()[line - 1]
    matches = list(re.finditer(rb"\b" + re.escape(point["name"].encode()) + rb"\b", source))
    if len(matches) != 1:
        raise ValueError(f"{point['file']}:{line}: supply an explicit identifier column")
    return f"{path}:{line}:{matches[0].start() + 1}"


def probe_gopls(baseline, root, gopls):
    queries = {}
    for query in baseline["queries"]:
        kind = query["kind"]
        if kind == "definition":
            command, point = "definition", query["use"]
        elif kind == "implementations" and query["scope"] == "production":
            command, point = "implementation", query["target"]
        elif kind == "callers" and query["scope"] == "production":
            command, point = "call_hierarchy", query["target"]
        else:
            continue
        try:
            position = point_arg(root, point)
            result = subprocess.run(
                [gopls, command, position], cwd=root, capture_output=True, text=True, timeout=120
            )
        except subprocess.TimeoutExpired:
            queries[query["id"]] = {"command": command, "status": "timeout"}
            continue
        queries[query["id"]] = {
            "command": command,
            "rc": result.returncode,
            "stdout": result.stdout.replace(str(root) + "/", ""),
            "stderr": result.stderr.replace(str(root) + "/", ""),
        }
    return queries


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--gopls", default="gopls")
    args = parser.parse_args()
    baseline = json.loads(args.baseline.read_text())
    root = args.root.resolve()
    print(json.dumps({
        "imports": check_imports(baseline, root),
        "gopls": probe_gopls(baseline, root, args.gopls),
    }, indent=2))


if __name__ == "__main__":
    main()
