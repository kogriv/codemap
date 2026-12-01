"""R1-C107 source-only named dispatch controls."""

import asyncio
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from codemap import store
from codemap.cli import main
from codemap.extract.roots import extract_repo
from codemap.model import ANSWER_FORMAT, confidence_of, unrecognised_routes
from codemap.query import Query

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "named_dispatch"
PUBLIC = "commands.handlers.public_status"
PRIVATE = "commands.handlers.private_status"
ORDINARY = "commands.handlers.ordinary"
HELPER = "tests.test_status._invoke"
TEST_PUBLIC = "tests.test_status.test_public"
TEST_PRIVATE = "tests.test_status.test_private"
BUILD = ["build", "commands", "--consumer", "tests", "--mode", "full"]


def _build(root=FIXTURE, **opts):
    return extract_repo(root / "commands", consumers=(root / "tests",),
                        mode=opts.pop("mode", "full"), **opts)


def _named(graph):
    edges = [e for e in graph.edges if e.extras.get("resolution") == "named-dispatch"]
    assert all(e.type == "calls" and confidence_of(e) == "heuristic" for e in edges)
    assert len({(e.source, e.target) for e in edges}) == len(edges)
    return {(e.source, e.target) for e in edges}


@pytest.fixture
def repo(tmp_path):
    return shutil.copytree(FIXTURE, tmp_path / "repo")


def test_distinct_instances_helpers_and_runtime():
    subprocess.run([sys.executable, "-B", "-c",
                    "from commands.handlers import events; import runpy; "
                    "t = runpy.run_path('tests/test_status.py'); "
                    "t['test_public'](); t['test_private'](); "
                    "assert events == ['public', 'public', 'private']"], cwd=FIXTURE, check=True)
    graph = _build()
    assert _named(graph) == {(HELPER, PUBLIC), (TEST_PRIVATE, PRIVATE)}
    query = Query(graph)
    for handler, test in ((PUBLIC, TEST_PUBLIC), (PRIVATE, TEST_PRIVATE)):
        result = query.tests_for(handler)
        assert [row["id"] for row in result["tests"]] == [test]
        assert result["confidence"] == result["tests"][0]["confidence"] == "low"
        assert any("heuristic named dispatch" in c for c in result["caveats"])
        assert query.callers(handler, min_confidence="exact") == []
        covered = query.covers(test)
        assert {s["id"] for s in covered["symbols"]} & {PUBLIC, PRIVATE} == {handler}
        assert any("heuristic named dispatch" in c for c in covered["caveats"])
        assert any("over-set" in c for c in covered["caveats"])
    assert TEST_PUBLIC in query.callers(ORDINARY, min_confidence="exact")
    assert TEST_PUBLIC in query.callers(HELPER, min_confidence="exact")
    assert PUBLIC not in query.callees(HELPER, min_confidence="exact")
    assert any(e.source == TEST_PUBLIC and e.target == ORDINARY
               and e.extras.get("resolution") == "imported" for e in graph.edges)


@pytest.mark.parametrize("deep,repeat", [(False, 1), (True, 1), (True, 2)])
def test_tiers_and_repeat(deep, repeat):
    assert _named(_build(deep=deep, repeat=repeat)) == {(HELPER, PUBLIC), (TEST_PRIVATE, PRIVATE)}


def test_thin_and_graph_without_route(tmp_path):
    assert _named(_build(mode="thin")) == set()
    graph = _build()
    assert graph.to_dict() == _build().to_dict()
    graph.edges = [e for e in graph.edges if e.extras.get("resolution") != "named-dispatch"]
    path = tmp_path / "old.json"
    store.save(graph, path)
    old = store.load(path)
    assert not unrecognised_routes(old)
    assert Query(old).tests_for(PUBLIC)["confidence"] == "unknown"


@pytest.mark.parametrize("missing", ["registry", "tests"])
def test_skips_named_dispatch_source_scan(repo, monkeypatch, missing):
    from codemap.extract import named_dispatch

    if missing == "registry":
        (repo / "commands/registry.py").write_text("pass\n")
    else:
        (repo / "tests/test_status.py").write_text("def helper(): pass\n")

    def unexpected(*args, **kwargs):
        pytest.fail("named dispatch attempted to index a source module")

    monkeypatch.setattr(named_dispatch, "_Module", unexpected)
    assert not _named(_build(repo))


@pytest.mark.parametrize("rel,old,new,expected", [
    ("commands/handlers.py", "", '\n@command("status")\ndef duplicate(): pass\n', {PRIVATE}),
    ("commands/handlers.py", "", "\ndef public_status(): pass\n", {PRIVATE}),
    ("commands/handlers.py", "", "\ncommand = private.command\n", {PRIVATE}),
    ("commands/handlers.py", '@command("status")', '@command("sta" + "tus")', {PRIVATE}),
    ("commands/handlers.py", '@command("status")', '@command(key="status")', {PRIVATE}),
    ("commands/registry.py", "return handler", "return lambda: handler()", set()),
    ("commands/registry.py", "self._handlers[key] = handler", "self._handlers[key.lower()] = handler", set()),
    ("commands/registry.py", "return self._handlers[key]()", "return self._handlers.get(key)()", set()),
    ("commands/registry.py", "private = Registry()", "private = Registry()\npublic = Registry()", {PRIVATE}),
    ("tests/test_status.py", "def _invoke():", "def _invoke(exported=None):", {PRIVATE}),
    ("tests/test_status.py", "def _invoke():", "def _invoke():\n    from commands import internal as exported", {PRIVATE}),
    ("tests/test_status.py", "", "\nexported = object()\n", {PRIVATE}),
    ("tests/test_status.py", "", '\n@exported.api.command("status")\ndef override(): pass\n', {PRIVATE}),
    ("tests/test_status.py", "", '\nexported.api._handlers.clear()\n', {PRIVATE}),
    ("tests/test_status.py", "", "\ndef _invoke(): pass\n", {PRIVATE}),
    ("tests/test_status.py", 'dispatch("status")', 'dispatch("sta" + "tus")', set()),
    ("tests/test_status.py", 'dispatch("status")', 'dispatch(key="status")', set()),
    ("tests/test_status.py", 'dispatch("status")', 'dispatch(*("status",))', set()),
    ("tests/test_status.py", 'second.dispatch("status")', 'second.unrelated("status")', {PUBLIC}),
])
def test_declines_uncertain_evidence(repo, rel, old, new, expected):
    path = repo / rel
    src = path.read_text()
    path.write_text(src.replace(old, new) if old else src + new)
    assert {target for _, target in _named(_build(repo))} == expected


def test_only_surviving_handler_can_own_its_registration(repo):
    handler = repo / "commands/handlers.py"
    handler.write_text(handler.read_text().replace(
        '@command("status")', '@command("old")\ndef public_status(): pass\n\n\n@command("status")'))
    consumer = repo / "tests/test_status.py"
    consumer.write_text(consumer.read_text() + '\n\ndef test_old(): exported.api.dispatch("old")\n')
    assert _named(_build(repo)) == {(HELPER, PUBLIC), (TEST_PRIVATE, PRIVATE)}


def test_instances_can_be_constructed_through_a_class_import(repo):
    registry = repo / "commands/registry.py"
    registry.write_text(registry.read_text().split("\n\npublic =")[0] + "\n")
    (repo / "commands/instances.py").write_text(
        "from .registry import Registry as Factory\npublic = Factory()\nprivate = Factory()\n")
    for name in ("__init__.py", "handlers.py"):
        path = repo / "commands" / name
        path.write_text(path.read_text().replace("from .registry import", "from .instances import"))
    assert _named(_build(repo)) == {(HELPER, PUBLIC), (TEST_PRIVATE, PRIVATE)}


@pytest.fixture
def payload_repo(repo):
    registry = repo / "commands/registry.py"
    registry.write_text(registry.read_text().replace(
        "def dispatch(self, key):\n        return self._handlers[key]()",
        "def dispatch(self, key, *args, **kwargs):\n"
        "        return self._handlers[key](*args, **kwargs)",
    ))
    handlers = repo / "commands/handlers.py"
    handlers.write_text(handlers.read_text().replace(
        'def public_status():\n    events.append("public")\n    return ordinary()',
        'def public_status(value, *, prefix):\n    events.append("public")\n    return prefix + value',
    ))
    consumer = repo / "tests/test_status.py"
    consumer.write_text(consumer.read_text().replace(
        'exported.api.dispatch("status")', 'exported.api.dispatch("status", "status", prefix="public ")',
    ).replace('assert _invoke() == "ordinary"', 'assert _invoke() == "public status"'))
    return repo


def test_dispatch_forwards_payload_at_runtime_and_joins_on_first_key(payload_repo):
    subprocess.run([sys.executable, "-B", "-c",
                    "from commands.handlers import events; import runpy; "
                    "t = runpy.run_path('tests/test_status.py'); "
                    "t['test_public'](); t['test_private'](); "
                    "assert events == ['public', 'public', 'private']"],
                   cwd=payload_repo, check=True)
    graph = _build(payload_repo)
    assert _named(graph) == {(HELPER, PUBLIC), (TEST_PRIVATE, PRIVATE)}
    query = Query(graph)
    assert [row["id"] for row in query.tests_for(PUBLIC)["tests"]] == [TEST_PUBLIC]
    assert query.tests_for(PUBLIC)["confidence"] == "low"
    assert PUBLIC in {row["id"] for row in query.covers(TEST_PUBLIC)["symbols"]}


@pytest.mark.parametrize("expression", [
    'exported.api.dispatch("sta" + "tus", "status", prefix="public ")',
    'exported.api.dispatch("other", "status", prefix="public ")',
    'exported.api.dispatch("status", "status", key="status", prefix="public ")',
    'exported.api.dispatch("status", "status", self=None, prefix="public ")',
    'exported.api.dispatch("status", *payload, prefix="public ")',
    'exported.api.dispatch("status", "status", **payload)',
    'get_api().dispatch("status", "status", prefix="public ")',
])
def test_dispatch_declines_ambiguous_payload_calls(payload_repo, expression):
    consumer = payload_repo / "tests/test_status.py"
    consumer.write_text(consumer.read_text().replace(
        'exported.api.dispatch("status", "status", prefix="public ")', expression,
    ))
    assert _named(_build(payload_repo)) == {(TEST_PRIVATE, PRIVATE)}


def test_dispatch_does_not_infer_forwarding_from_signature_alone(payload_repo):
    registry = payload_repo / "commands/registry.py"
    registry.write_text(registry.read_text().replace(
        "self._handlers[key](*args, **kwargs)", "self._handlers[key](*args)",
    ))
    assert not _named(_build(payload_repo))


def test_named_dispatch_preserves_an_existing_exact_call_pair(payload_repo):
    path = payload_repo / "tests/test_status.py"
    source = path.read_text() + "\nfrom commands.handlers import public_status\n"
    path.write_text(source.replace("def _invoke():", 'def _invoke():\n    public_status("status", prefix="public ")'))
    graph = _build(payload_repo)
    assert _named(graph) == {(TEST_PRIVATE, PRIVATE)}
    calls = [e for e in graph.edges if (e.type, e.source, e.target) == ("calls", HELPER, PUBLIC)]
    assert len(calls) == 1 and confidence_of(calls[0]) == "exact"
    query = Query(graph)
    assert query.callers(PUBLIC, min_confidence="exact") == [HELPER]
    assert query.tests_for(PUBLIC)["confidence"] == "high"


def test_cli_and_mcp_envelopes(repo, capsys, monkeypatch):
    monkeypatch.chdir(repo)
    assert main(BUILD + ["-o", "graph.json"]) == 0
    capsys.readouterr()
    requests = [
        ("tests", {"symbol": PUBLIC}, [PUBLIC]),
        ("covers", {"test": TEST_PUBLIC}, [TEST_PUBLIC, "--covers"]),
    ]
    cli_results = {}
    for op, _, args in requests:
        command = ["tests", *args, "--graph", "graph.json"]
        assert main(command) == 0
        assert "heuristic named dispatch" in capsys.readouterr().err
        assert main(command + ["--format", "json"]) == 0
        cli_results[op] = json.loads(capsys.readouterr().out)

    # MCP's stdio client captures sys.stderr in a default argument at import time.
    with capsys.disabled():
        pytest.importorskip("mcp")
        from anyio import to_thread

    from codemap.serve.mcp_server import build_mcp_server
    from codemap.serve.session import Session

    # Exercise the MCP adapter independently of the host worker-thread scheduler.
    async def run_inline(fn, *args, **kwargs):
        return fn(*args)

    monkeypatch.setattr(to_thread, "run_sync", run_inline)
    server = build_mcp_server(Session(store.load("graph.json")))

    async def check():
        for op, arguments, _ in requests:
            reply = await server.call_tool(op, arguments)
            envelope = reply.structured_content
            assert not reply.is_error and envelope["ok"]
            assert envelope["answer_format"] == ANSWER_FORMAT and "currency" in envelope
            assert envelope["result"] == cli_results[op]
            assert json.loads(reply.content[0].text) == envelope

    asyncio.run(asyncio.wait_for(check(), 5))
