"""Compare installed 0.0.51 and the R1-C107 candidate through the CLI."""

import argparse
import asyncio
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


CORE = '''\
class Registry:
    def __init__(self):
        self._handlers = {}

    def command(self, key):
        def register(handler):
            self._handlers[key] = handler
            return handler
        return register

    def run(self, key, *args, **kwargs):
        return self._handlers[key](*args, **kwargs)


public = Registry()
admin = Registry()
command = public.command


@command("status")
def public_status(suffix, *, prefix):
    return prefix + suffix


@admin.command("status")
def admin_status():
    return "admin status"
'''

TESTS = '''\
from proofregistry import public as client, admin


def helper():
    return client.run("status", "status", prefix="public ")


def test_public():
    assert helper() == "public status"


def test_admin():
    assert admin.run("status") == "admin status"
'''

HANDLERS = ("proofregistry.public_status", "proofregistry.admin_status")
TEST_IDS = ("tests.test_registry.test_public", "tests.test_registry.test_admin")


async def verify_mcp(work, graph, env, rows):
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    server = StdioServerParameters(command=sys.executable, cwd=work, env=env,
                                   args=["-m", "codemap", "serve", "--graph", str(graph),
                                         "--source-root", str(work), "--mcp"])
    async with stdio_client(server) as (reader, writer):
        async with ClientSession(reader, writer) as session:
            await session.initialize()
            for row in rows:
                for op, args in (("tests", {"symbol": row["handler"]}), ("covers", {"test": row["test"]})):
                    reply = await session.call_tool(op, args)
                    data = reply.structured_content
                    assert not reply.is_error and data["ok"] and data["answer_format"] == 13, data
                    result = data["result"]
                    if op == "tests":
                        assert [(r["id"], r["confidence"]) for r in result["tests"]] == row["tests"], result
                    else:
                        assert sorted(r["id"] for r in result["symbols"] if r["id"] in HANDLERS) == row["covers"], result


def replay(work, candidate, deep):
    env = dict(os.environ)
    env.pop("PYTHONPATH", None)
    if candidate is not None:
        env["PYTHONPATH"] = str(candidate)

    def cli(*args, status=(0,)):
        result = subprocess.run([sys.executable, "-m", "codemap", *args], cwd=work,
                                env=env, check=False, text=True, stdout=subprocess.PIPE)
        assert result.returncode in status, (args, result.returncode, result.stdout)
        return result.stdout

    graph = work / "graph.json"
    cli("build", "proofregistry", "--consumer", "tests", "--mode", "full", "-o", graph,
        *(["--deep"] if deep else []))
    args = ("--graph", graph, "--format", "json")
    rows = []
    for handler, test in zip(HANDLERS, TEST_IDS):
        tests = json.loads(cli("tests", handler, *args, status=(0, 1)))["tests"]
        covered = json.loads(cli("tests", test, "--covers", *args, status=(0, 1)))["symbols"]
        reached = sorted(row["id"] for row in covered if row["id"] in HANDLERS)
        if candidate is None:
            assert not reached and not any(row["id"] in TEST_IDS for row in tests), (reached, tests)
        else:
            assert reached == [handler], reached
            assert [(row["id"], row["confidence"]) for row in tests] == [(test, "low")], tests
        rows.append({"handler": handler, "test": test, "covers": reached,
                     "tests": [(row["id"], row["confidence"]) for row in tests]})
    edges = sorted((row["source"], row["target"]) for row in json.loads(graph.read_text())["edges"]
                   if row["type"] == "calls" and row["extras"].get("resolution") == "named-dispatch")
    if candidate is not None:
        assert edges == [("tests.test_registry.helper", HANDLERS[0]), (TEST_IDS[1], HANDLERS[1])], edges
        asyncio.run(asyncio.wait_for(verify_mcp(work, graph, env, rows), timeout=20))
    else:
        assert not edges
    return {"results": rows, "named_edges": edges}


def main(candidate):
    with tempfile.TemporaryDirectory(prefix="r1c107-proof-") as tmp:
        work = Path(tmp)
        for name, filename, source in (("proofregistry", "__init__.py", CORE),
                                       ("tests", "test_registry.py", TESTS)):
            package = work / name
            package.mkdir()
            (package / filename).write_text(source)
        command = "from runpy import run_path; t=run_path('tests/test_registry.py'); t['test_public'](); t['test_admin']()"
        subprocess.run([sys.executable, "-c", command], cwd=work, check=True)
        results = {"runtime_controls_passed": True}
        for name, source in (("baseline", None), ("candidate", candidate)):
            results[name] = {tier: replay(work, source, tier == "deep") for tier in ("fast", "deep")}
            assert results[name]["fast"] == results[name]["deep"], results[name]
        print(json.dumps(results, indent=2, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("candidate", type=Path)
    main(parser.parse_args().candidate.resolve())
