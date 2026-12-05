"""R1-C152 differential replay against installed codmap 0.0.53."""

import argparse
import asyncio
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


SOURCE = '''\
class Active:
    def _dispatch(self, amount, *, detail):
        return amount, detail

    def _direct(self):
        return 23


class Spare:
    def _dispatch(self, amount, *, detail):
        return -amount, detail


class Guarded:
    @property
    def _dispatch(self):
        return lambda: True


def named():
    receiver = Active()
    return getattr(receiver, "_dispatch")(17, detail="named")


def inline():
    return getattr(Active(), "_dispatch")(11, detail="inline")


def ordinary():
    return Active._direct(Active())


def presence():
    return hasattr(Spare(), "_dispatch")


def shadow(getattr):
    return getattr(Spare(), "_dispatch")()


def dynamic(name):
    return getattr(Spare(), name)(1, detail="dynamic")


def reassigned(flag):
    receiver = Active()
    if flag:
        receiver = Spare()
    return getattr(receiver, "_dispatch")(1, detail="ambiguous")


def property_dispatch():
    return getattr(Guarded(), "_dispatch")()


def alias_mutation():
    receiver = Spare()
    alias = receiver
    alias._dispatch = lambda: 41
    return getattr(receiver, "_dispatch")()


def replace_method(receiver):
    receiver._dispatch = lambda: 43


def escaped_argument():
    receiver = Spare()
    replace_method(receiver)
    return getattr(receiver, "_dispatch")()
'''
ACTIVE = "proof.worker.Active._dispatch"
SPARE = "proof.worker.Spare._dispatch"
NAMED = "proof.worker.named"
INLINE = "proof.worker.inline"
DIRECT = "proof.worker.ordinary"
DIRECT_TARGET = "proof.worker.Active._direct"
ROUTE = "literal-getattr"
PUBLIC_COMMIT = "6ac483cbea39cab124dfd3483bba70ffafb71050"


def environment(candidate=None):
    env = dict(os.environ)
    env.pop("PYTHONPATH", None)
    if candidate is not None:
        env["PYTHONPATH"] = str(candidate)
    return env


def cli(cwd, env, *args):
    run = subprocess.run([sys.executable, "-m", "codemap", *args], cwd=cwd,
                         env=env, text=True, capture_output=True, timeout=140)
    assert run.returncode == 0, (args, run.stdout, run.stderr)
    return run


def build(work, env, target, out, *, deep=False, incremental=False, repeat=None):
    args = ["build", target, "--mode", "full", "-o", out]
    if deep:
        args.append("--deep")
    if incremental:
        args.append("--incremental")
    if repeat:
        args.extend(["--repeat", str(repeat)])
    run = cli(work, env, *args)
    return json.loads(out.read_text()), run.stderr


def find_calls(graph, *, route=None):
    return {(edge["source"], edge["target"]): edge["extras"] for edge in graph["edges"]
            if edge["type"] == "calls" and (route is None or edge["extras"].get("resolution") == route)}


def high(work, env, path):
    data = cli(work, env, "report", "dead-code", "--graph", path,
               "--min-confidence", "high", "--format", "json")
    return {row["id"] for row in json.loads(data.stdout)["candidates"]}


async def caller_queries(work, graph, env):
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    server = StdioServerParameters(
        command=sys.executable, cwd=work, env=env,
        args=["-m", "codemap", "serve", "--graph", str(graph), "--source-root", str(work), "--mcp"],
    )
    async with stdio_client(server) as (reader, writer):
        async with ClientSession(reader, writer) as session:
            await session.initialize()
            results = []
            for params in ({"symbol": ACTIVE}, {"symbol": ACTIVE, "min_confidence": "exact"}):
                reply = await session.call_tool("callers", params)
                data = reply.structured_content
                assert not reply.is_error and data["ok"] and data["answer_format"] == 13, data
                assert data["currency"]["status"] == "current", data["currency"]
                results.append(sorted(data["result"]))
            assert set(results[0]) == {NAMED, INLINE}, results
            assert not ({NAMED, INLINE} & set(results[1])), results
            return results


def assert_expected(graph, expected):
    found = find_calls(graph, route=ROUTE)
    assert set(found) == expected, found
    for pair, extras in found.items():
        assert extras["callsites"] == 1 and extras["posargs"] == [1], (pair, extras)
        assert extras["kwargs"] == ["detail"], (pair, extras)
    assert (DIRECT, DIRECT_TARGET) in find_calls(graph)
    return found


def fixture(work):
    package = work / "proof"
    package.mkdir()
    (package / "__init__.py").touch()
    path = package / "worker.py"
    path.write_text(SOURCE, encoding="utf-8")
    for index in range(10):
        (package / f"spacer_{index}.py").write_text("flag = True\n", encoding="utf-8")
    command = "from proof.worker import alias_mutation, escaped_argument, inline, named, shadow; assert (alias_mutation(), escaped_argument())==(41,43); assert inline()==(11,'inline'); assert named()==(17,'named'); assert shadow(lambda *_: lambda: False) is False"
    subprocess.run([sys.executable, "-c", command], cwd=work, check=True, env=environment())
    return package, path


def synthetic(work, candidate, deep):
    target, source = fixture(work)
    baseline_env, env = environment(), environment(candidate)
    baseline_path = work / "baseline.json"
    baseline, _ = build(work, baseline_env, target, baseline_path, deep=deep)
    assert (NAMED, ACTIVE) not in find_calls(baseline) and (INLINE, ACTIVE) not in find_calls(baseline)
    assert {ACTIVE, SPARE} <= high(work, baseline_env, baseline_path)

    path = work / "candidate.json"
    graph, _ = build(work, env, target, path, deep=deep)
    pairs = {(NAMED, ACTIVE), (INLINE, ACTIVE)}
    assert_expected(graph, pairs)
    if not deep:
        repeat_path = work / "fast-repeat.json"
        build(work, env, target, repeat_path)
        assert path.read_bytes() == repeat_path.read_bytes(), "fast graph must be byte-stable"
    assert ACTIVE not in high(work, env, path) and SPARE in high(work, env, path)
    query = cli(work, env, "query", ACTIVE, "--graph", path, "--format", "json")
    callers = set(json.loads(query.stdout)["functions"][ACTIVE]["callers"])
    assert callers == {NAMED, INLINE}, callers
    mcp = asyncio.run(asyncio.wait_for(caller_queries(work, path, env), timeout=28))

    blank = target / "spacer_0.py"
    blank.write_text("flag = False\n", encoding="utf-8")
    changed, error = build(work, env, target, path, deep=deep, incremental=True)
    assert "[incremental] incremental:" in error, error
    assert_expected(changed, pairs)
    source.write_text(SOURCE.replace('getattr(receiver, "_dispatch")(17, detail="named")',
                                     'getattr(Spare(), "_dispatch")(17, detail="named")'), encoding="utf-8")
    changed, error = build(work, env, target, path, deep=deep, incremental=True)
    assert "[incremental] incremental:" in error, error
    assert_expected(changed, {(NAMED, SPARE), (INLINE, ACTIVE)})
    source.write_text(SOURCE.replace('getattr(receiver, "_dispatch")(17, detail="named")',
                                     '(17, "removed")'), encoding="utf-8")
    changed, error = build(work, env, target, path, deep=deep, incremental=True)
    assert "[incremental] incremental:" in error, error
    assert_expected(changed, {(INLINE, ACTIVE)})
    full, _ = build(work, env, target, work / "full.json", deep=deep)
    assert_expected(full, {(INLINE, ACTIVE)})
    if deep:
        repeated, _ = build(work, env, target, work / "repeat.json", deep=True, repeat=2)
        assert_expected(repeated, {(INLINE, ACTIVE)})
    return {"baseline_pairs": [], "resolved_pairs": sorted(pairs), "mcp_callers": mcp,
            "incremental_retained_changed_removed": True, "sample_merge": deep,
            "spare_still_high": True, "outer_argument_shape": [1, ["detail"]]}


def corpus(work, candidate, checkout):
    revision = subprocess.check_output(["git", "-C", checkout, "rev-parse", "HEAD"], text=True).strip()
    assert revision == PUBLIC_COMMIT, revision
    package = checkout / "rich"
    baseline, _ = build(work, environment(), package, work / "before.json")
    after, _ = build(work, environment(candidate), package, work / "after.json")
    before_ids, after_ids = set(find_calls(baseline)), set(find_calls(after))
    result = {"checkout": "Textualize/rich", "revision": revision, "tier": "fast",
              "baseline_call_pairs": len(before_ids), "candidate_call_pairs": len(after_ids),
              "added_pairs": sorted(after_ids - before_ids), "removed_pairs": sorted(before_ids - after_ids),
              "literal_getattr_pairs": sorted(find_calls(after, route=ROUTE))}
    print(json.dumps(result, indent=2, sort_keys=True), flush=True)
    assert not result["removed_pairs"], result
    assert set(after_ids - before_ids) <= set(find_calls(after, route=ROUTE)), result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--public-checkout", type=Path)
    options = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="r1c152-replay-") as temp:
        root = Path(temp)
        if options.public_checkout:
            corpus(root, options.candidate.resolve(), options.public_checkout.resolve())
            return
        results = {}
        for tier in ("fast", "deep"):
            work = root / tier
            work.mkdir()
            results[tier] = synthetic(work, options.candidate.resolve(), tier == "deep")
        print(json.dumps(results, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
