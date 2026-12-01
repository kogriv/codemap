#!/usr/bin/env python3
"""Survey pinned public Python trees without importing or extracting them."""

import ast
from collections import Counter, defaultdict
import gzip
import hashlib
import io
import json
import multiprocessing
from pathlib import Path, PurePosixPath
import re
import subprocess
import tarfile
import tokenize
import urllib.error
import urllib.request

CLICK = ("pallets/click", "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1")
LIMITS = {
    "download_bytes": 32 * 2**20,
    "unpacked_bytes": 128 * 2**20,
    "file_bytes": 512 * 2**10,
    "python_files": 4000,
    "seconds": 90,
}
REGISTRARS = {"command", "group", "task", "shared_task", "register", "add_command", "route", "add_url_rule"}
INVOCATIONS = {
    "run", "dispatch", "send_task", "reverse", "reverse_lazy", "url_for",
    "url", "path", "re_path", "invoke", "get_command",
}
KEYWORDS = {"name", "key", "task_id", "command", "task", "task_name", "viewname", "endpoint", "rule"}
FRAMEWORKS = {"click", "celery", "django", "flask", "typer", "invoke"}


class LimitExceeded(Exception):
    pass


def pins():
    manifest = Path(__file__).resolve().parents[1] / "repobench_context_results.jsonl"
    with manifest.open() as stream:
        rows = [row for line in stream if (row := json.loads(line)).get("pos") is not None]
    selected = {}
    for row in sorted(rows, key=lambda row: row["repo_order"]):
        repo, sha = row["repo"], row["commit"]
        if not re.fullmatch(r"[\w.-]+/[\w.-]+", repo, re.ASCII) or not re.fullmatch(
            r"[a-f0-9]{40}", sha
        ):
            raise ValueError("Invalid public repository pin")
        selected.setdefault(repo, sha)
        if selected[repo] != sha:
            raise ValueError(f"Conflicting scored pins for {repo}")
    if len(selected) < 8:
        raise ValueError("Expected at least eight scored repositories")
    return list(selected.items())[:8]


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()[:24]


def dotted(node):
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute) and (base := dotted(node.value)):
        return f"{base}.{node.attr}"
    return ""


def string(node):
    return isinstance(node, ast.Constant) and isinstance(node.value, str)


def location(path, node):
    return {"file": path, "line": node.lineno, "column": node.col_offset}


def imports(tree):
    bindings = {}
    for node in tree.body:
        if isinstance(node, ast.Import):
            for alias in node.names:
                local = alias.asname or alias.name.split(".")[0]
                bindings[local] = alias.name if alias.asname else local
        elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
            for alias in node.names:
                bindings[alias.asname or alias.name] = f"{node.module}.{alias.name}"
    return bindings


def map_slot(node, receiver, key):
    if isinstance(node, ast.Subscript) and dotted(node.slice) == key:
        base = dotted(node.value).split(".")
        if len(base) == 2 and base[0] == receiver:
            return base[1]
    return None


def class_patterns(tree):
    """Find direct decorator stores and calls on the same class attribute."""
    functions = (ast.FunctionDef, ast.AsyncFunctionDef)
    for cls in (node for node in tree.body if isinstance(node, ast.ClassDef)):
        writes, calls = defaultdict(list), defaultdict(list)
        for method in (node for node in cls.body if isinstance(node, functions)):
            args = method.args.posonlyargs + method.args.args
            if len(args) < 2:
                continue
            receiver, key = (arg.arg for arg in args[:2])
            for stmt in method.body:
                if isinstance(stmt, ast.Return) and isinstance(stmt.value, ast.Call):
                    if slot := map_slot(stmt.value.func, receiver, key):
                        calls[slot].append((method, stmt))
                if not isinstance(stmt, ast.FunctionDef):
                    continue
                handler_args = stmt.args.posonlyargs + stmt.args.args
                if not handler_args:
                    continue
                if not any(
                    isinstance(ret, ast.Return) and dotted(ret.value) == stmt.name
                    for ret in method.body
                ):
                    continue
                handler = handler_args[0].arg
                for assignment in stmt.body:
                    if isinstance(assignment, ast.Assign) and dotted(assignment.value) == handler:
                        for target in assignment.targets:
                            if slot := map_slot(target, receiver, key):
                                writes[slot].append((method, assignment))
        for slot in writes.keys() & calls.keys():
            for registrar, store in writes[slot]:
                for dispatcher, call in calls[slot]:
                    yield cls, slot, registrar, dispatcher, store, call


def survey_file(path, tree, report):
    bindings = imports(tree)
    assignments = defaultdict(list)
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            if isinstance(node.targets[0], ast.Name):
                assignments[node.targets[0].id].append(node.value)
    aliases = {
        name: dotted(values[0]) for name, values in assignments.items()
        if len(values) == 1 and isinstance(values[0], ast.Attribute)
    }
    decorators = {
        id(decorator) for node in ast.walk(tree)
        for decorator in getattr(node, "decorator_list", ())
    }
    patterns = defaultdict(list)
    for cls, slot, registrar, dispatcher, store, call in class_patterns(tree):
        pattern_id = digest(f"{path}:{cls.lineno}:{slot}")
        report["map_patterns"].append({
            "map_id": pattern_id, "class": location(path, cls),
            "decorator_store": location(path, store), "indexed_call": location(path, call),
        })
        for name, role in ((registrar.name, "registration"), (dispatcher.name, "invocation")):
            for instance, values in assignments.items():
                if len(values) == 1 and isinstance(values[0], ast.Call):
                    if dotted(values[0].func) == cls.name:
                        patterns[f"{instance}.{name}"].append((pattern_id, role))

    for node in ast.walk(tree):
        bare = id(node) in decorators and isinstance(node, (ast.Name, ast.Attribute))
        if not isinstance(node, ast.Call) and not bare:
            continue
        callee = dotted(node if bare else node.func)
        resolved = aliases.get(callee, callee)
        receiver, _, terminal = resolved.rpartition(".")
        root, _, tail = resolved.partition(".")
        imported = bindings.get(root)
        framework = imported.split(".")[0] if imported else None
        if imported and not tail:
            terminal = imported.rsplit(".", 1)[-1]
        matches = patterns.get(resolved, [])
        roles = {role for _, role in matches}
        if terminal in REGISTRARS:
            roles.add("registration")
        if terminal in INVOCATIONS:
            roles.add("invocation")
        if not roles:
            continue
        literal_arguments = [
            (kw.arg, kw.value.value) for kw in (() if bare else node.keywords)
            if kw.arg in KEYWORDS and string(kw.value)
        ]
        if not bare:
            position = 1 if terminal in {"get_command", "add_command"} else 0
            if len(node.args) > position and string(node.args[position]):
                literal_arguments.append((f"positional_{position}", node.args[position].value))
        for role in sorted(roles):
            receiver_id = digest(
                f"import:{imported}:{receiver.partition('.')[2]}" if receiver and imported
                else f"{path}:{receiver or resolved}"
            )
            site = {
                **location(path, node), "role": role,
                "api": terminal if terminal in REGISTRARS | INVOCATIONS else "local_map_method",
                "form": (
                    "bare_decorator" if bare else "decorator_call" if id(node) in decorators else "call"
                ),
                "receiver_id": receiver_id,
                "origin": framework if framework in FRAMEWORKS else (
                    "imported_unresolved" if imported else "unresolved"
                ),
                "arguments": [
                    {"position": position, "key_id": digest(key)}
                    for position, key in literal_arguments
                ],
                "test_file": is_test(path),
            }
            map_ids = sorted({pattern for pattern, kind in matches if kind == role})
            if map_ids:
                site["candidate_map_ids"] = map_ids
            if framework == "click" and terminal in {"command", "group"}:
                site["framework_name"] = (
                    "explicit_literal" if literal_arguments else
                    "implicit" if bare or (not node.args and not node.keywords) else
                    "implicit_or_dynamic"
                )
            report["sites"].append(site)


def is_test(path):
    parts = PurePosixPath(path.lower()).parts
    return (
        any(part in {"tests", "test", "testing"} for part in parts[:-1])
        or parts[-1].startswith("test_") or parts[-1].endswith("_test.py")
        or parts[-1] in {"test.py", "tests.py", "conftest.py"}
    )


def scan_tar(stream, report, expected_root=None):
    counts = report["counts"]
    with tarfile.open(fileobj=stream, mode="r|") as archive:
        for member in archive:
            path = PurePosixPath(member.name)
            if expected_root is not None:
                if not path.parts or path.parts[0].casefold() != expected_root.casefold():
                    raise ValueError("unexpected archive root")
                path = PurePosixPath(*path.parts[1:])
            if path.is_absolute() or ".." in path.parts or path.suffix != ".py":
                continue
            if not member.isfile():
                counts["non_regular_python"] += 1
                continue
            counts["python_entries"] += 1
            if counts["python_entries"] > LIMITS["python_files"]:
                raise LimitExceeded("python_files")
            if member.size > LIMITS["file_bytes"]:
                counts["file_bytes_limit"] += 1
                continue
            source = archive.extractfile(member).read()
            try:
                encoding, _ = tokenize.detect_encoding(io.BytesIO(source).readline)
                source = source.decode(encoding)
            except (SyntaxError, UnicodeError, LookupError):
                counts["decode_failures"] += 1
                continue
            counts["readable_python"] += 1
            counts["readable_tests"] += is_test(str(path))
            try:
                tree = ast.parse(source)
            except (SyntaxError, ValueError, RecursionError):
                counts["parse_failures"] += 1
                continue
            counts["parsed_python"] += 1
            counts["parsed_tests"] += is_test(str(path))
            survey_file(str(path), tree, report)


def summarize(report):
    counts = report["counts"]
    candidates, spellings = defaultdict(list), defaultdict(set)
    report["sites"].sort(key=lambda site: (site["file"], site["line"], site["column"], site["role"]))
    for index, site in enumerate(report["sites"]):
        role = site["role"]
        counts[f"{role}_shapes"] += 1
        counts[f"literal_{role}_sites"] += bool(site["arguments"])
        if site["arguments"]:
            counts[f"literal_{role}_test_sites"] += site["test_file"]
            if site["origin"] in FRAMEWORKS:
                counts[f"literal_{role}_framework_import_sites"] += 1
        for arg in site["arguments"]:
            key = arg["key_id"]
            spellings[key].add(site["receiver_id"])
            # Only first positional and explicit name/key are considered for map pairing.
            if arg["position"] in {"positional_0", "name", "key"}:
                for map_id in site.get("candidate_map_ids", []):
                    candidates[map_id, site["receiver_id"], key].append(index)
    report["same_literal_multiple_receivers"] = sorted(
        key for key, receivers in spellings.items() if len(receivers) > 1
    )
    report["candidate_pairs"] = [
        {"map_id": identity[0], "receiver_id": identity[1], "key_id": identity[2],
         "site_indices": indices}
        for identity, indices in sorted(candidates.items())
        if {report["sites"][index]["role"] for index in indices} == {"registration", "invocation"}
    ]
    counts["shared_map_attributes"] = len({item["map_id"] for item in report["map_patterns"]})
    counts["candidate_pairs"] = len(report["candidate_pairs"])
    counts["repeated_literals_across_receivers"] = len(report["same_literal_multiple_receivers"])
    report["map_patterns"].sort(key=lambda item: (
        item["class"]["file"], item["decorator_store"]["line"], item["indexed_call"]["line"]
    ))


def survey(repo, sha, checkout=None):
    report = {"repo": repo, "commit": sha, "status": "complete",
              "counts": Counter(), "sites": [], "map_patterns": []}
    try:
        if checkout:
            # Archive the pinned Git object, excluding local and untracked files.
            with subprocess.Popen(
                ["git", "-C", checkout, "archive", "--format=tar", sha],
                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            ) as git:
                try:
                    data = git.stdout.read(LIMITS["unpacked_bytes"] + 1)
                    if len(data) > LIMITS["unpacked_bytes"]:
                        raise LimitExceeded("unpacked_bytes")
                    if git.wait():
                        raise ValueError("git archive failed")
                finally:
                    if git.poll() is None:
                        git.kill()
            scan_tar(io.BytesIO(data), report)
        else:
            url = f"https://codeload.github.com/{repo}/tar.gz/{sha}"
            with urllib.request.urlopen(url, timeout=20) as response:
                compressed = response.read(LIMITS["download_bytes"] + 1)
            if len(compressed) > LIMITS["download_bytes"]:
                raise LimitExceeded("download_bytes")
            with gzip.GzipFile(fileobj=io.BytesIO(compressed)) as archive:
                data = archive.read(LIMITS["unpacked_bytes"] + 1)
            if len(data) > LIMITS["unpacked_bytes"]:
                raise LimitExceeded("unpacked_bytes")
            scan_tar(io.BytesIO(data), report, f"{repo.split('/')[1]}-{sha}")
    except LimitExceeded as exc:
        report.update(status="partial", reason=str(exc))
    except (OSError, EOFError, ValueError, tarfile.TarError) as exc:
        report.update(status="failed", reason=type(exc).__name__)
        if isinstance(exc, urllib.error.HTTPError):
            report["http_status"] = exc.code
    if report["status"] == "complete" and any(
        report["counts"][key] for key in ("decode_failures", "parse_failures", "file_bytes_limit", "non_regular_python")
    ):
        report["status"] = "partial"
    summarize(report)
    return report


def worker(pipe, repo, sha, checkout):
    with pipe:
        pipe.send(survey(repo, sha, checkout))


def bounded_survey(repo, sha, checkout=None):
    receive, send = multiprocessing.Pipe(duplex=False)
    with receive, send:
        process = multiprocessing.Process(target=worker, args=(send, repo, sha, checkout))
        process.start()
        send.close()
        try:
            if receive.poll(LIMITS["seconds"]):
                return receive.recv()
            reason = "seconds"
        except EOFError:
            reason = "worker_exit"
        finally:
            if process.is_alive():
                process.terminate()
            process.join()
    return {"repo": repo, "commit": sha, "status": "failed", "reason": reason}


def main():
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--click-checkout", help="Archived R1-C132 Click Git checkout on m99")
    args = parser.parse_args()
    sample = [bounded_survey(repo, sha) for repo, sha in pins()]
    click = bounded_survey(*CLICK, checkout=args.click_checkout)
    totals = Counter()
    for row in sample:
        totals.update(row.get("counts", {}))
    print(json.dumps({
        "repobench_totals": totals,
        "limits": LIMITS, "repobench": sample, "click_comparator": click,
        "repobench_status_counts": dict(Counter(row["status"] for row in sample)),
    }, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
