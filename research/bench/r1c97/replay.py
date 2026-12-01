"""Replay R1-C97 with an installed 0.0.52 interpreter and a candidate checkout."""

import argparse
import ast
import asyncio
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import tokenize


PACKAGE = "parcel"
CALL = "from parcel.models.engine import ship\n\ndef run():\n    return ship()\n"
PUBLIC_PACKAGE = "diffusion_reward"
PUBLIC_COMMIT = "1333cadbc885547532b978ac22af9ac9c81c6c18"


def cli_environment(candidate=None):
    env = dict(os.environ)
    env.pop("PYTHONPATH", None)
    if candidate is not None:
        env["PYTHONPATH"] = str(candidate)
    return env


def build(target, output, env, *, deep=False, incremental=False):
    args = ["-m", "codemap", "build", target, "--mode", "full", "-o", output]
    if deep:
        args.append("--deep")
    if incremental:
        args.append("--incremental")
    run = subprocess.run([sys.executable, *args], cwd=output.parent, env=env,
                         text=True, capture_output=True, timeout=150)
    assert run.returncode == 0, (args, run.stdout, run.stderr)
    return json.loads(output.read_text()), run.stderr


def imports(graph, source):
    return sorted(edge["target"] for edge in graph["edges"]
                  if edge["type"] == "imports" and edge["source"] == source)


def reaches(graph, kind, source, target):
    return any(edge["type"] == kind and edge["source"] == source and edge["target"] == target
               for edge in graph["edges"])


async def mcp_stats(graph, source_root, env):
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    server = StdioServerParameters(
        command=sys.executable, cwd=graph.parent, env=env,
        args=["-m", "codemap", "serve", "--graph", str(graph), "--source-root", str(source_root), "--mcp"],
    )
    async with stdio_client(server) as (reader, writer):
        async with ClientSession(reader, writer) as session:
            await session.initialize()
            reply = await session.call_tool("stats", {})
            data = reply.structured_content
            assert not reply.is_error and data["ok"] and data["answer_format"] == 13, data
            return data


def fixture(work, namespace):
    outer = work / PACKAGE
    inner = outer / PACKAGE
    marker = work / "imported"
    sources = {
        "__init__.py": "from parcel.models.engine import ship\n",
        "models/__init__.py": "",
        "models/engine.py": f"from pathlib import Path\nPath({str(marker)!r}).touch()\n\ndef ship():\n    return 1\n",
        "start.py": CALL,
        "nested/start.py": CALL,
        "relative.py": CALL.replace("parcel.models", ".models"),
    }
    if namespace:
        del sources["__init__.py"]
        sources["missing.py"] = "from parcel.models.nonexistent import ship\n"
    sources.update({f"extra_{i}.py": "value = 1\n" for i in range(10)})
    for rel, code in sources.items():
        path = inner / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(code, encoding="utf-8")
    (outer / "runner.py").write_text(CALL, encoding="utf-8")
    return outer, inner, marker


def synthetic(work, candidate, deep, namespace):
    outer, inner, marker = fixture(work, namespace)
    baseline_env, env = cli_environment(), cli_environment(candidate)
    baseline, _ = build(outer, work / "baseline.json", baseline_env, deep=deep)
    package, _ = build(inner, work / "package.json", env, deep=deep)
    path = work / "current.json"
    root, _ = build(outer, path, env, deep=deep)
    inside = "parcel.parcel.models.engine"
    outside = "parcel.models.engine"
    assert imports(baseline, "parcel.parcel.start") == ["parcel"]
    assert imports(package, "parcel.start") == [outside]
    importers = ["parcel.parcel.start", "parcel.parcel.nested.start", "parcel.runner"]
    if namespace:
        assert not imports(root, "parcel.parcel.missing")
    else:
        importers.append("parcel.parcel")
    for src in importers:
        assert inside in imports(root, src), (src, imports(root, src))
        assert reaches(root, "export", src, inside + ".ship"), src
    assert reaches(root, "calls", "parcel.parcel.start.run", inside + ".ship")
    initial = path.read_bytes()
    if not deep:
        other = work / "repeat.json"
        build(outer, other, env)
        assert other.read_bytes() == initial, "fast build is not byte-stable"

    competing = outer / "models" / "engine.py"
    competing.parent.mkdir()
    competing.write_text("def ship():\n    return 2\n", encoding="utf-8")
    changed, error = build(outer, path, env, deep=deep, incremental=True)
    full, full_error = build(outer, work / "collision.json", env, deep=deep)
    assert "[incremental] incremental:" in error, error
    assert "ambig" in full_error.lower() and outside in full_error and inside in full_error, full_error
    for graph in (changed, full):
        for target in (inside, outside):
            assert target not in imports(graph, "parcel.parcel.start")
            assert not reaches(graph, "export", "parcel.parcel.start", target + ".ship")
            assert not reaches(graph, "calls", "parcel.parcel.start.run", target + ".ship")
        assert imports(graph, "parcel.parcel.relative") == [inside]
        assert reaches(graph, "calls", "parcel.parcel.relative.run", inside + ".ship")
    if not deep:
        report = asyncio.run(asyncio.wait_for(mcp_stats(path, work, env), timeout=30))
        assert report["currency"]["status"] == "current", report["currency"]
        diag = json.dumps(report).lower()
        assert all(word in diag for word in ("ambig", inside, outside)), report

    competing.unlink()
    restored, error = build(outer, path, env, deep=deep, incremental=True)
    assert "[incremental] incremental:" in error, error
    full, _ = build(outer, work / "restored.json", env, deep=deep)
    for graph in (restored, full):
        assert imports(graph, "parcel.parcel.start") == [inside]
        assert reaches(graph, "calls", "parcel.parcel.start.run", inside + ".ship")
        assert reaches(graph, "export", "parcel.parcel.start", inside + ".ship")
        assert not any("ambig" in name for name in graph["provenance"]["inputs"])
    assert not marker.exists(), "a target file was executed"
    return {"baseline_outer": imports(baseline, "parcel.parcel.start"),
            "candidate_outer": imports(root, "parcel.parcel.start"),
            "candidate_package": imports(package, "parcel.start"),
            "competing_targets": [outside, inside], "collision_splice": True,
            "restored_splice": True, "mcp_stats": not deep, "source_only": True}


def module_files(graph, target):
    return {node["id"]: (target.parent / node["file"]).resolve() for node in graph["nodes"]
            if node["kind"] == "module" and node.get("file")}


def absolute_targets(file, available):
    with tokenize.open(file) as source:
        tree = ast.parse(source.read())
    for stmt in ast.walk(tree):
        if isinstance(stmt, ast.Import):
            yield from (name.name for name in stmt.names if name.name in available)
        if isinstance(stmt, ast.ImportFrom) and stmt.level == 0 and stmt.module:
            for name in stmt.names:
                submodule = f"{stmt.module}.{name.name}"
                if submodule in available:
                    yield submodule
                elif stmt.module in available:
                    yield stmt.module


def corpus(work, candidate, outer):
    assert outer.name == PUBLIC_PACKAGE, outer
    commit = subprocess.check_output(["git", "-C", outer, "rev-parse", "HEAD"], text=True).strip()
    assert commit == PUBLIC_COMMIT, commit
    inner = outer / PUBLIC_PACKAGE
    env = cli_environment(candidate)
    baseline, _ = build(outer, work / "baseline.json", cli_environment())
    root, _ = build(outer, work / "root.json", env)
    package, _ = build(inner, work / "package.json", env)
    root_files = module_files(baseline, outer)
    assert root_files == module_files(root, outer), "root module identities changed"
    package_files = module_files(package, inner)
    pairs = {(file, package_files[tgt]) for file in set(root_files.values())
             for tgt in absolute_targets(file, package_files) if file != package_files[tgt]}
    competing = set(root_files) & set(package_files)
    ambiguous = {(file, target) for file, target in pairs
                 if any(package_files[spelling] == target and root_files[spelling] != target
                        for spelling in competing)}

    def compare(graph, target, expected):
        files = module_files(graph, target)
        actual = {(files[edge["source"]], files[edge["target"]]) for edge in graph["edges"]
                  if edge["type"] == "imports" and edge["source"] in files and edge["target"] in files}
        missing = sorted((str(src.relative_to(outer)), str(dst.relative_to(outer)))
                         for src, dst in expected - actual)
        return {"exact": len(expected & actual), "total": len(expected), "missing": missing}

    assert pairs, "no public import pairs found"
    expected = pairs - ambiguous
    result = {"commit": commit, "baseline_outer": compare(baseline, outer, expected),
              "candidate_outer": compare(root, outer, expected),
              "candidate_package": compare(package, inner, {p for p in expected if p[0].is_relative_to(inner)}),
              "ambiguous_pairs": sorted((str(src.relative_to(outer)), str(dst.relative_to(outer)))
                                        for src, dst in ambiguous)}
    print(json.dumps(result, indent=2, sort_keys=True), flush=True)
    assert not result["candidate_outer"]["missing"], result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--public-checkout", type=Path)
    args = parser.parse_args()
    candidate = args.candidate.resolve()
    with tempfile.TemporaryDirectory(prefix="r1c97-proof-") as temp:
        root = Path(temp)
        if args.public_checkout:
            corpus(root, candidate, args.public_checkout.resolve())
        else:
            results = {}
            for layout in ("regular", "namespace"):
                results[layout] = {}
                for tier in ("fast", "deep"):
                    work = root / layout / tier
                    work.mkdir(parents=True)
                    results[layout][tier] = synthetic(work, candidate, tier == "deep", layout == "namespace")
            print(json.dumps(results, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
