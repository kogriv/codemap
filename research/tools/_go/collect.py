"""Collect pinned graph answers from existing indexes. See README.md."""

import argparse
from contextlib import closing
import json
import os
import re
import sqlite3
import subprocess
import tempfile
import time
from pathlib import Path


PINS = {"codegraph": "1.6.4", "gitnexus": "1.6.12"}
LIMIT = 5000


class Outcome(Exception):
    def __init__(self, status, reason):
        super().__init__(reason)
        self.status = status


def dump(value):
    print(json.dumps(value, indent=2, sort_keys=True))


def canonical(items):
    return [json.loads(key) for key in sorted({json.dumps(item, sort_keys=True) for item in items})]


def quoted(value):
    return "'" + value.replace("\\", "\\\\").replace("'", "\\'") + "'"


class Graph:
    def __init__(self, args):
        self.args = args
        self.records = []
        self.env = {
            **os.environ,
            "CODEGRAPH_TELEMETRY": "0",
            "DO_NOT_TRACK": "1",
            "NO_COLOR": "1",
            "GITNEXUS_HOME": str(args.home),
            "HOME": str(args.home),
            "XDG_CONFIG_HOME": str(args.home / "config"),
            "XDG_DATA_HOME": str(args.home / "data"),
            "XDG_CACHE_HOME": str(args.home / "cache"),
        }

    def invoke(self, *args):
        argv = [str(self.args.binary), *args]
        start = time.monotonic()
        record = {"argv": argv, "cwd": str(self.args.root)}
        self.records.append(record)
        # GitNexus can lose large replies when stdout is a pipe.
        with tempfile.TemporaryFile(mode="w+b") as output:
            try:
                run = subprocess.run(argv, cwd=self.args.root, env=self.env, stdout=output,
                                     stderr=subprocess.PIPE, timeout=self.args.timeout)
            except (OSError, subprocess.TimeoutExpired) as exc:
                output.seek(0)
                record.update(error=str(exc), seconds=time.monotonic() - start,
                              stdout=output.read().decode("utf-8", errors="replace"))
                raise Outcome("failed", str(exc)) from exc
            output.seek(0)
            stdout = output.read().decode("utf-8", errors="replace")
        record.update(returncode=run.returncode, seconds=time.monotonic() - start,
                      stdout=stdout, stderr=run.stderr.decode("utf-8", errors="replace"))
        if run.returncode:
            raise Outcome("failed", f"CLI exit {run.returncode}")
        return stdout

    def cg(self, *args):
        raw = self.invoke(*args, "--path", str(self.args.root), "--json")
        if f'Symbol "{args[1]}" not found' in raw and not raw.lstrip().startswith("{"):
            raise Outcome("missing", raw.strip())
        if "not a type something can implement or extend" in raw and not raw.lstrip().startswith("{"):
            raise Outcome("unsupported", raw.strip())
        payload = json.loads(raw)
        if isinstance(payload, dict) and payload.get("changedOnDisk"):
            raise Outcome("failed", "tool reports source drift since indexing")
        if isinstance(payload, dict) and payload.get("error"):
            raise Outcome("failed", str(payload["error"]))
        return payload

    def sql(self, statement, params=()):
        db = self.args.root / ".codegraph/codegraph.db"
        start = time.monotonic()
        record = {"database": str(db), "sql": statement, "parameters": params}
        self.records.append(record)
        try:
            with closing(sqlite3.connect(db.as_uri() + "?mode=ro", uri=True)) as conn:
                conn.row_factory = sqlite3.Row
                deadline = start + self.args.timeout
                conn.set_progress_handler(lambda: int(time.monotonic() >= deadline), 10000)
                rows = [dict(row) for row in conn.execute(statement, params).fetchmany(LIMIT + 1)]
            record["rows"] = rows
            return rows[:LIMIT], len(rows) > LIMIT
        except sqlite3.Error as exc:
            record["error"] = str(exc)
            raise
        finally:
            record["seconds"] = time.monotonic() - start

    def cypher(self, statement):
        stdout = self.invoke("cypher", "-r", self.args.repo, "-l", str(LIMIT), f"{statement} LIMIT {LIMIT}")
        if stdout.strip().endswith("[]") and "{" not in stdout:
            return [], False
        if "{" not in stdout:
            raise Outcome("failed", "Cypher returned no JSON")
        payload = json.loads(stdout[stdout.index("{"):])
        if payload.get("error"):
            raise Outcome("failed", str(payload["error"]))
        lines = payload["markdown"].strip().splitlines()
        if len(lines) < 2 or not lines[0].startswith("|"):
            raise Outcome("failed", "unrecognized Cypher table")
        headers = [cell.strip() for cell in lines[0].strip("|").split("|")]
        rows = []
        for line in lines[2:]:
            cells = [cell.strip() for cell in line.strip("|").split("|")]
            if len(cells) != len(headers):
                raise Outcome("failed", "unrecognized Cypher row")
            rows.append(dict(zip(headers, cells)))
        reported = payload.get("row_count")
        if isinstance(reported, int) and reported > len(rows):
            return rows, True
        return rows, has_limit(payload, len(rows))


def has_limit(payload, count):
    if count >= LIMIT:
        return True
    if isinstance(payload, dict):
        if payload.get("truncated") is True or payload.get("hasMore") is True:
            return True
        total = payload.get("total")
        if isinstance(total, int) and total > count:
            return True
        return isinstance(payload.get("limit"), dict) and has_limit(payload["limit"], count)
    return False


def cg_node(node):
    return {"file": node.get("filePath"), "line": node.get("startLine"),
            "name": node.get("name"), "kind": node.get("kind")}


def gn_node(row):
    line = row.get("s")
    return {"file": row["f"], "line": int(line) + 1 if line and line != "null" else None,
            "name": row["n"], "kind": row.get("k")}


class Normalize:
    def __init__(self, root, native):
        self.root = root
        self.files = native["files"]
        self.call_lines = native["call_lines"]
        self.declarations = {}
        for decl in native["declarations"] or []:
            sym = decl["symbol"]
            key = (sym["file"], sym["line"], sym["name"], decl["kind"])
            self.declarations.setdefault(key, []).append(sym)

    def path(self, file):
        if not file:
            return None
        path = Path(file.replace("\\", "/"))
        if path.is_absolute():
            if not path.is_relative_to(self.root):
                return None
            path = path.relative_to(self.root)
        return path.as_posix() if ".." not in path.parts else None

    def symbol(self, node, kind, scope=None):
        file = self.path(node["file"])
        meta = self.files.get(file)
        if not meta:
            return None, "outside active local source"
        if scope is not None and meta["scope"] != scope:
            return None, "different scope"
        if not isinstance(node["line"], int) or node["line"] < 1 or not node["name"]:
            return None, "no declaration coordinates"
        key = (file, node["line"], node["name"], kind)
        candidates = self.declarations.get(key, [])
        if len(candidates) > 1:
            return None, "ambiguous declaration coordinates"
        if candidates:
            return candidates[0], None
        return {"file": file, "line": node["line"], "name": node["name"],
                "package": meta["package"]}, None

    def target(self, q):
        sym = q["target"]
        kind = "type" if q["kind"] == "implementations" else "func"
        key = (sym["file"], sym["line"], sym["name"], kind)
        candidates = [s for s in self.declarations.get(key, [])
                      if s["package"] == sym["package"] and s.get("receiver", "") == sym.get("receiver", "")
                      and (not sym.get("column") or sym["column"] == s["column"])]
        if len(candidates) != 1:
            raise Outcome("missing" if not candidates else "ambiguous",
                          "manifest target does not identify a unique active declaration")
        # Graph target coordinates have no receiver or column discriminator.
        if len(self.declarations[key]) != 1:
            raise Outcome("ambiguous", "multiple source declarations share the graph coordinates")
        return candidates[0]


def codegraph_rows(graph, q, norm, target):
    kind = q["kind"]
    if kind == "definition":
        use = q["use"]
        if norm.files.get(use["file"], {}).get("scope") != q["scope"]:
            raise Outcome("missing", "use file is outside the active query scope")
        if norm.call_lines.get(use["file"], {}).get(str(use["line"])) != 1:
            raise Outcome("unsupported", "SQLite line evidence needs a single call expression on the use line")
        return graph.sql(
            "SELECT DISTINCT t.file_path AS file, t.start_line AS line, t.name, t.kind "
            "FROM edges e JOIN nodes s ON s.id=e.source JOIN nodes t ON t.id=e.target "
            "WHERE e.kind='calls' AND e.line=? AND (s.file_path=? OR s.file_path=?) "
            "ORDER BY t.file_path, t.start_line, t.name, t.kind",
            (use["line"], use["file"], str(graph.args.root / use["file"])),
        )
    options = ["--limit", str(LIMIT)] if kind == "callers" else ["--depth", "1"]
    payload = graph.cg(kind, target["name"], "--file", target["file"], *options)
    blocks = payload["definitions"]
    matches = []
    for block in blocks:
        node = cg_node(block["definition"])
        if (norm.path(node["file"]), node["line"], node["name"]) == (
            target["file"], target["line"], target["name"]
        ):
            matches.append(block)
    if len(matches) != 1:
        if has_limit(payload, len(blocks)):
            raise Outcome("truncated", "definition list did not establish a unique target")
        raise Outcome("missing" if not matches else "ambiguous",
                      f"{len(matches)} graph definitions at the target coordinates")
    block = matches[0]
    if len(block.get("roots", [])) > 1:
        raise Outcome("ambiguous", "CodeGraph merged multiple graph roots in the selected definition")
    nodes = block[kind]
    truncated = block.get("bounded") is True or has_limit(block, len(nodes))
    if kind == "callers":
        truncated = truncated or has_limit(payload, len(payload["callers"]))
    return [cg_node(node) for node in nodes], truncated


def gitnexus_rows(graph, q, target):
    if q["kind"] == "definition":
        raise Outcome("unsupported", "the GitNexus CALLS projection has no per-use coordinates")
    name, file = quoted(target["name"]), quoted(target["file"])
    nodes, truncated = graph.cypher(
        f"MATCH (n) WHERE n.name={name} AND n.filePath={file} "
        "RETURN n.id AS id, n.name AS n, n.filePath AS f, n.startLine AS s ORDER BY id"
    )
    if truncated:
        raise Outcome("truncated", "target lookup reached the Cypher limit")
    matches = [row for row in nodes if gn_node(row)["line"] == target["line"]]
    if len(matches) != 1:
        raise Outcome("missing" if not matches else "ambiguous",
                      f"{len(matches)} graph nodes at the target coordinates")
    edge = "CALLS" if q["kind"] == "callers" else "IMPLEMENTS"
    rows, truncated = graph.cypher(
        f"MATCH (a)-[r]->(b) WHERE b.id={quoted(matches[0]['id'])} AND r.type='{edge}' "
        "RETURN DISTINCT a.name AS n, a.filePath AS f, a.startLine AS s, labels(a) AS k ORDER BY f, s, n, k"
    )
    return [gn_node(row) for row in rows], truncated


def imports(graph):
    if graph.args.tool == "codegraph":
        return graph.sql(
            "SELECT DISTINCT s.file_path AS source, t.file_path AS target "
            "FROM edges e JOIN nodes s ON s.id=e.source JOIN nodes t ON t.id=e.target "
            "WHERE e.kind='imports' ORDER BY source, target"
        )
    return graph.cypher(
        "MATCH (a)-[r]->(b) WHERE r.type='IMPORTS' "
        "RETURN DISTINCT a.filePath AS source, b.filePath AS target ORDER BY source, target"
    )


def collect_query(graph, norm, q, import_rows, import_records):
    items, excluded = [], []
    start = len(graph.records)
    status, reason = "ok", None
    ids = []
    try:
        if q["kind"] == "imports":
            ids = import_records
            rows, truncated = import_rows
            if isinstance(rows, Outcome):
                raise rows
            package_files = {file for file, meta in norm.files.items()
                             if meta.get("import_from", meta["package"]) == q["package"]}
            if not package_files:
                raise Outcome("missing", "source package is absent from the active source")
            directories = {Path(file).parent for file in package_files}
            for row in rows:
                source, target = norm.path(row["source"]), norm.path(row["target"])
                if source not in package_files:
                    if source and source.endswith(".go") and Path(source).parent in directories and source not in norm.files:
                        excluded.append({"reason": "outside active local source", "row": row})
                    continue
                if norm.files[source]["scope"] != q["scope"]:
                    excluded.append({"reason": "different scope", "row": row})
                    continue
                dest = norm.files.get(target)
                if dest and dest["package"] != q["package"]:
                    items.append({"from": q["package"], "to": dest["package"]})
                elif not dest:
                    excluded.append({"reason": "destination outside active local source", "row": row})
        else:
            target = norm.target(q) if q["kind"] != "definition" else None
            if graph.args.tool == "codegraph":
                rows, truncated = codegraph_rows(graph, q, norm, target)
            else:
                rows, truncated = gitnexus_rows(graph, q, target)
            for row in rows:
                kind = "type" if q["kind"] == "implementations" else "func"
                if str(row.get("kind", "")).lower().strip('[]"') in {"file", "import"}:
                    excluded.append({"reason": "file or import node has no declaring symbol", "row": row})
                    continue
                scope = q["scope"] if q["kind"] != "definition" else None
                sym, why = norm.symbol(row, kind, scope)
                if why:
                    excluded.append({"reason": why, "row": row})
                else:
                    item = {"symbol": sym}
                    if q["kind"] == "callers":
                        item["target"] = target
                    items.append(item)
        if truncated:
            status, reason = "truncated", "tool reported truncation or result reached the configured limit"
        elif any(x["reason"] == "ambiguous declaration coordinates" for x in excluded):
            status, reason = "ambiguous", "some rows share declaration coordinates"
        elif q["kind"] == "definition":
            if not items:
                status, reason = "missing", "no in-scope graph target on the use line"
            elif len(canonical(items)) > 1:
                status, reason = "ambiguous", "multiple graph targets on the use line"
    except Outcome as exc:
        status, reason = exc.status, str(exc)
    except (ValueError, KeyError, TypeError, AttributeError, sqlite3.Error) as exc:
        status, reason = "failed", f"unrecognized tool response or database error: {exc}"
    return {"status": status, "reason": reason, "items": canonical(items),
            "excluded": canonical(excluded), "records": ids + list(range(start, len(graph.records)))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tool", choices=PINS)
    for name in ("binary", "root", "home", "native"):
        parser.add_argument("--" + name, type=lambda s: Path(s).resolve(), required=True)
    parser.add_argument("--repo", help="registered GitNexus repository alias")
    parser.add_argument("--timeout", type=float, default=120, help="seconds per operation")
    args = parser.parse_args()
    if args.tool == "gitnexus" and not args.repo:
        parser.error("--repo is required for gitnexus")
    if not args.home.is_dir() or args.home.is_relative_to(args.root):
        parser.error("--home must be an existing isolated directory outside --root")
    native = json.loads(args.native.read_text())
    norm = Normalize(args.root, native)
    graph = Graph(args)
    version = ""
    blocked = None
    try:
        version = graph.invoke("--version").strip()
        if re.search(r"(?<![\w.])v?" + re.escape(PINS[args.tool]) + r"(?![\w.+-])", version) is None:
            raise Outcome("failed", f"expected {args.tool} {PINS[args.tool]}, got {version!r}")
        if args.tool == "codegraph" and not (args.root / ".codegraph/codegraph.db").is_file():
            raise Outcome("failed", "no CodeGraph index at the exact source root")
    except Outcome as exc:
        blocked = exc
    rows, import_records = ([], False), []
    if not blocked and any(q["kind"] == "imports" for q in native["queries"]):
        start = len(graph.records)
        try:
            rows = imports(graph)
        except (Outcome, ValueError, KeyError, TypeError, AttributeError, sqlite3.Error) as exc:
            rows = (Outcome("failed", str(exc)), False)
        import_records = list(range(start, len(graph.records)))
    answers = {}
    for q in native["queries"]:
        answers[q["id"]] = (
            {"status": blocked.status, "reason": str(blocked), "items": [], "excluded": [], "records": [0]}
            if blocked else collect_query(graph, norm, q, rows, import_records)
        )
    dump({"tool": args.tool, "version": version, "config": native["config"],
          "queries": native["queries"], "answers": answers, "records": graph.records})


if __name__ == "__main__":
    main()
