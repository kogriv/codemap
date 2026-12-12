"""Normalize and score both measure.sh passes. Usage: python3 collect.py JOB_DIR"""

import argparse
import json
import re
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

# Keep the fixture scorer distinct from the sibling score imported by score_cycles.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from r1c113.score import merge, rows, score  # noqa: E402

IMPORT_LIMIT = 5000  # measure.sh cypher -l
FTS_WARNING = (
    "GitNexus: FTS extension unavailable; continuing without FTS features. "
    "load-only policy (no install attempted); LOAD fts failed: Binder exception: "
    "Extension: fts is an official extension and has not been installed. "
    "You can install it by: install fts."
)
FAILURE = re.compile(r"(?i)\b(?:\w*error|fail(?:ed|ure)?|fatal|truncat\w*|timeout|timed out)\b")


def unique_object(items):
    obj = dict(items)
    if len(obj) != len(items):
        raise ValueError("duplicate JSON key")
    return obj


def stderr_failure(line, gitnexus):
    if gitnexus:
        try:
            record = json.loads(line, object_pairs_hook=unique_object)
        except ValueError:
            return FAILURE.search(line) is not None
        if isinstance(record, dict) and type(record.get("level")) is int:
            if record["level"] >= 50:
                return True
            # Neither check --cycles nor the IMPORTS query needs FTS.
            if record["level"] == 40 and record.get("msg") == FTS_WARNING:
                del record["msg"]
        line = json.dumps(record)
    return FAILURE.search(line) is not None


def read_json(path, *, gitnexus=False):
    # measure.sh saves stderr separately and relies on set -e for Cypher.
    err = path.with_suffix(".err")
    if err.exists():
        for line in err.read_text(encoding="utf-8").splitlines():
            if line.strip() and stderr_failure(line, gitnexus):
                raise ValueError(f"{path.name}: query failure or truncation in stderr")
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_object)


def require_fields(obj, *fields):
    if not isinstance(obj, dict) or set(obj) != set(fields):
        raise ValueError(f"expected JSON object with fields {fields}")


def codegraph_imports(db):
    with closing(sqlite3.connect(db.as_uri() + "?mode=ro", uri=True)) as conn:
        return [list(pair) for pair in conn.execute(
            "select s.file_path, t.file_path from edges e join nodes s on s.id=e.source "
            "join nodes t on t.id=e.target where e.kind='imports'"
        )]


def gitnexus_imports(data):
    if data == []:
        return []
    require_fields(data, "markdown", "row_count")
    count = data["row_count"]
    if type(count) is not int or not 0 <= count < IMPORT_LIMIT:
        raise ValueError("invalid or potentially truncated IMPORTS count")
    if not isinstance(data["markdown"], str):
        raise ValueError("expected IMPORTS Markdown table")
    table = []
    for line in data["markdown"].splitlines():
        cells = line.strip().split("|")
        if len(cells) != 4 or cells[0] or cells[-1]:
            raise ValueError("malformed IMPORTS row")
        table.append([cell.strip() for cell in cells[1:3]])
    if table[:2] != [["fa", "fb"], ["---", "---"]] or len(table) != count + 2:
        raise ValueError("unexpected IMPORTS header or row count")
    return table[2:]


def cycle_sets(tool, data, rc):
    if tool == "cg":
        require_fields(data, "count", "cycles")
        count = data["count"]
        groups = rows(data["cycles"], tool, pairs=False)
        members = [path for group in groups for path in group]
        if len(members) != len(set(members)):
            raise ValueError("duplicate CodeGraph component member")
    else:
        require_fields(data, "status", "enumeration", "cycleCount", "componentCount", "cycles")
        count = data["cycleCount"]
        if data["enumeration"] != "complete" or not isinstance(data["cycles"], list):
            raise ValueError("incomplete GitNexus enumeration")
        groups = []
        for cycle in data["cycles"]:
            require_fields(cycle, "files")
            files = rows([cycle["files"]], tool, pairs=False)[0]
            if files[0] != files[-1] or len(set(files)) != len(files) - 1:
                raise ValueError("expected closed elementary GitNexus cycle")
            groups.append(files[:-1])
        if data["status"] != ("cycles_found" if groups else "clean"):
            raise ValueError("inconsistent GitNexus status")
        components = data["componentCount"]
        if type(components) is not int or components != len(merge([set(g) for g in groups])):
            raise ValueError("inconsistent GitNexus component count")

    if type(count) is not int or count != len(groups) or rc != ("1" if groups else "0"):
        raise ValueError(f"{tool}: inconsistent cycle count or exit status")
    return sorted(sorted(group) for group in groups)


def check_files(groups, sources):
    for group in groups:
        for path in group:
            if path not in sources:
                raise ValueError(f"unknown source file {path!r}")


def collect_pass(job, root, n, expected, sources):
    out = job / "out"
    name = root.name
    reports = {}
    for tool, key in (("cg", "codegraph"), ("gn", "gitnexus")):
        stem = f"{name}.{tool}.{n}"
        rc = (out / f"{stem}.rc").read_text(encoding="utf-8").strip()
        groups = cycle_sets(tool, read_json(out / f"{stem}.json", gitnexus=tool == "gn"), rc)
        if tool == "cg":
            imports = codegraph_imports(job / "index" / f"cg-{name}" / ".codegraph/codegraph.db")
        else:
            imports = gitnexus_imports(read_json(out / f"{name}.imports.{n}.json", gitnexus=True))
        rows(imports, key, pairs=True)
        check_files(groups, sources)
        check_files(imports, sources)
        pairs = sorted({(a, b) for a, b in imports if a != b})
        reports[key] = {"exit": int(rc), "components": groups, "imports": [list(p) for p in pairs]}

    dot = (out / f"{name}.{n}.dot").read_text(encoding="utf-8")
    result = score(root, dot, reports, expected)
    check_files(result["uses"], sources)
    return reports, result


def collect(job):
    cases = job / "cases"
    expected = read_json(cases / "expected.json")
    if not isinstance(expected, dict) or not expected or "bytes" in expected:
        raise ValueError("expected.json must map fixture names to source pairs")
    results = {}
    for name in sorted([*expected, "bytes"]):
        if not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", name):
            raise ValueError(f"invalid case name {name!r}")
        root = cases / name
        sources = {p.relative_to(root).as_posix() for p in (root / "src").rglob("*.rs")
                   if p.is_file() and p.resolve().is_relative_to(root.resolve())}
        check_files(rows(expected.get(name, []), name, pairs=True), sources)
        # Compare individual cycles too, since merging can hide a changed enumeration.
        first = collect_pass(job, root, 1, expected, sources)
        second = collect_pass(job, root, 2, expected, sources)
        if first != second:
            raise ValueError(f"{name}: normalized passes disagree")
        results[name] = first[1]
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("job_dir", type=Path)
    args = parser.parse_args()
    print(json.dumps(collect(args.job_dir.resolve()), sort_keys=True, separators=(",", ":")))
