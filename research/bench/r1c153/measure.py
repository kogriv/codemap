"""Measure unreachable call-site effects without changing production extraction."""

from __future__ import annotations

import argparse
import ast
from collections import Counter, defaultdict
from dataclasses import dataclass, replace
from importlib.metadata import version
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest.mock import patch

from codemap.extract import behavior, extract
from codemap.model import BEHAVIOR_CALL_RES
from codemap.query import Query


PRIMARY = frozenset({"after_return", "if_false"})
EXTENDED = PRIMARY | {"after_both_arms_exit"}
SCOPE_BOUNDARIES = (
    ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda, ast.GeneratorExp,
)
PUBLIC = (
    ("rich", "6ac483cbea39cab124dfd3483bba70ffafb71050", "rich"),
    ("click", "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1", "src/click"),
)


@dataclass(frozen=True)
class Site:
    file: str | None
    line: int
    column: int
    route: str
    reasons: tuple[str, ...]


def exits_directly(statements):
    return any(isinstance(stmt, (ast.Return, ast.Raise)) for stmt in statements)


def statement_evidence(function):
    """Use explicit local statement lists, with no cross-block exit propagation."""
    found = {}

    def block(statements, reasons):
        for statement in statements:
            visit(statement, reasons)
            if isinstance(statement, ast.Return):
                reasons = reasons | {"after_return"}
            if (isinstance(statement, ast.If) and exits_directly(statement.body)
                    and exits_directly(statement.orelse)):
                reasons = reasons | {"after_both_arms_exit"}

    def visit(node, reasons):
        if isinstance(node, SCOPE_BOUNDARIES):
            return
        if isinstance(node, ast.Call) and reasons:
            found[node] = tuple(sorted(reasons))
        for name, value in ast.iter_fields(node):
            if isinstance(value, list) and value and all(isinstance(item, ast.stmt) for item in value):
                branch_reasons = reasons
                if (isinstance(node, ast.If) and name == "body"
                        and isinstance(node.test, ast.Constant) and node.test.value is False):
                    branch_reasons = reasons | {"if_false"}
                block(value, branch_reasons)
            elif isinstance(value, list):
                for item in value:
                    if isinstance(item, ast.AST):
                        visit(item, reasons)
            elif isinstance(value, ast.AST):
                visit(value, reasons)

    block(function.body, frozenset())
    return found


def traced_build(package, deep):
    sites = defaultdict(list)
    owners = Counter()
    process = behavior._process_function

    def capture(graph, node_id, function, resolve, accumulate=False, *, literal_getattr=None):
        owners[node_id] += 1
        node = graph.nodes[node_id]
        reasons = statement_evidence(function)

        def resolve_and_record(call):
            target, route = resolve(call)
            if route in BEHAVIOR_CALL_RES and target in graph.nodes:
                sites[node_id, target].append(Site(node.file, call.lineno,
                                                   call.col_offset, route, reasons.get(call, ())))
            return target, route

        return process(graph, node_id, function, resolve_and_record, accumulate,
                       literal_getattr=literal_getattr)

    with patch.object(behavior, "_process_function", capture):
        graph = extract(package, deep=deep)
    if not deep:
        plain = extract(package, deep=False).to_dict()
        traced = graph.to_dict()
        assert (plain["nodes"], plain["edges"]) == (traced["nodes"], traced["edges"]), package
    return graph, sites, owners


def impact_signature(query, target):
    rows = query.impact(target, depth=2)["refs"]
    return {(r["source"], r["target"], r["type"], r["distance"]) for r in rows}


def flow_signature(query, source):
    rows = query.flow(source, max_depth=5)["edges"]
    return {(r["source"], r["target"], r["distance"]) for r in rows}


def delta(before, after):
    return {"lost": sorted(before - after), "gained": sorted(after - before)}


def counterfactual(graph, sites, owners, rules, controls):
    by_pair = defaultdict(list)
    for edge in graph.edges:
        if (edge.type == "calls" and not edge.extras.get("via")
                and edge.extras.get("resolution") in BEHAVIOR_CALL_RES):
            by_pair[edge.source, edge.target].append(edge)

    removed = set()
    evidence = []
    for (source, target), places in sorted(sites.items()):
        dead = [place for place in places if rules.intersection(place.reasons)]
        if not dead:
            continue
        edges = by_pair[source, target]
        if (owners[source] != 1 or len(edges) != 1
                or edges[0].extras.get("callsites") != len(places)):
            status = "incomplete"
        elif len(dead) < len(places):
            status = "mixed"
        else:
            removed.add(id(edges[0]))
            status = "removed"
        evidence.append({"source": source, "target": target, "status": status,
                         "dead_sites": [vars(place) for place in dead],
                         "other_traced_sites": len(places) - len(dead)})

    changed = replace(graph, edges=[edge for edge in graph.edges if id(edge) not in removed])
    before, after = Query(graph), Query(changed)
    for source, target in controls:
        assert source in before.callers(target) and source in after.callers(target), (source, target)
    protected = set(controls)
    assert all((row["source"], row["target"]) not in protected or row["status"] == "mixed"
               for row in evidence), evidence
    sources = sorted({row["source"] for row in evidence if row["status"] == "removed"})
    targets = sorted({row["target"] for row in evidence if row["status"] == "removed"})
    prior_high = {x["id"] for x in before.dead_code(min_confidence="high")}
    new_high = {x["id"] for x in after.dead_code(min_confidence="high")}
    stats = Counter(row["status"] for row in evidence)
    return {
        "dead_sites": sum(len(row["dead_sites"]) for row in evidence),
        "pairs": {key: stats[key] for key in ("removed", "mixed", "incomplete")},
        "evidence": evidence,
        "dead_code_high": delta(prior_high, new_high),
        "callers": {key: delta(set(before.callers(key)), set(after.callers(key))) for key in targets},
        "impact_depth_2": {key: delta(impact_signature(before, key), impact_signature(after, key))
                           for key in targets},
        "flows_depth_5": {key: delta(flow_signature(before, key), flow_signature(after, key))
                          for key in sources},
        "checked_retained_pairs": controls,
    }


def measure(package, deep=False, controls=()):
    graph, sites, owners = traced_build(package, deep)
    return {
        "tier": "deep" if deep else "fast",
        "unmodified_fast_graph_checked": not deep,
        "resolved_call_pairs": len({(e.source, e.target) for e in graph.edges if e.type == "calls"}),
        "traced_resolved_sites": sum(map(len, sites.values())),
        "first_rule": counterfactual(graph, sites, owners, PRIMARY, controls),
        "with_branch_exit": counterfactual(graph, sites, owners, EXTENDED, controls),
    }


FIXTURE = '''\
visits = []


def _after(): visits.append("after")
def _false(): visits.append("false")
def _after_branches(): visits.append("after_branches")
def _mixed(): visits.append("mixed")
def _conditional(): visits.append("conditional")
def _finalizer(): visits.append("finalizer")
def _deferred(): visits.append("deferred")


def entry(flag):
    if False:
        _false()
        gen = (_deferred() for _ in ())
        def nested():
            return _deferred()
    if flag:
        _conditional()
    _mixed()
    return 17
    _mixed()
    _after()


def branch(flag):
    if flag:
        return 2
    else:
        raise ValueError()
    _after_branches()


def finalize():
    try:
        return 3
    finally:
        _finalizer()
'''


def synthetic(work):
    package = work / "deadprobe"
    package.mkdir()
    (package / "__init__.py").write_text(FIXTURE, encoding="utf-8")
    runtime = (
        'from deadprobe import entry, branch, finalize, visits; '
        'assert (entry(True), branch(True), finalize()) == (17,2,3); '
        'assert visits == ["conditional","mixed","finalizer"]'
    )
    subprocess.run([sys.executable, "-I", "-c", "import sys; sys.path.insert(0,sys.argv[1]); " + runtime,
                    str(work)], cwd=work, check=True)
    controls = (("deadprobe.entry", "deadprobe._conditional"),
                ("deadprobe.entry", "deadprobe._mixed"),
                ("deadprobe.entry", "deadprobe._deferred"),
                ("deadprobe.finalize", "deadprobe._finalizer"))
    result = {}
    for name in ("fast", "deep"):
        report = measure(package, deep=name == "deep", controls=controls)
        first, extended = report["first_rule"], report["with_branch_exit"]
        expected = {"deadprobe._after", "deadprobe._false"}
        assert set(first["dead_code_high"]["gained"]) == expected, first
        assert set(extended["dead_code_high"]["gained"]) == expected | {"deadprobe._after_branches"}, extended
        assert first["pairs"] == {"removed": 2, "mixed": 1, "incomplete": 0}, first
        assert extended["pairs"] == {"removed": 3, "mixed": 1, "incomplete": 0}, extended
        for target in expected:
            assert first["callers"][target]["lost"] == ["deadprobe.entry"], first
            assert any(r[1] == target for r in first["impact_depth_2"][target]["lost"]), first
            assert any(r[1] == target for r in first["flows_depth_5"]["deadprobe.entry"]["lost"]), first
        result[name] = report
    return result


def public(checkout, revision, layout):
    actual = subprocess.check_output(["git", "-C", checkout, "rev-parse", "HEAD"], text=True).strip()
    dirty = subprocess.check_output(["git", "-C", checkout, "status", "--porcelain"], text=True)
    assert actual == revision and not dirty, (checkout, actual, dirty)
    return {"revision": actual, **measure(checkout / layout)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rich", type=Path, required=True)
    parser.add_argument("--click", type=Path, required=True)
    args = parser.parse_args()
    assert version("codmap") == "0.0.54", version("codmap")
    with tempfile.TemporaryDirectory(prefix="r1c153-") as temp:
        results = {"version": version("codmap"), "synthetic": synthetic(Path(temp))}
        for name, revision, layout in PUBLIC:
            results[name] = public(getattr(args, name).resolve(), revision, layout)
    print(json.dumps(results, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
