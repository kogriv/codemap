"""Linux / Python 3.12: live.py /path/to/codemap

H4. Keep one MCP STDIO session open across two foreground post-commit builds.
Run standalone so the fixture can reap all its descendants.
"""

import argparse
import json
from pathlib import Path
import subprocess as sp
import sys
import time

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "r1c130")]
from measure import MCP, process
from reproduce import pause, require, run_fixture, snapshot


def experiment(root, cli, run, opts, report):
    run("git", "init", "--template=")
    source = root / "pkg/m.py"
    source.parent.mkdir()
    (source.parent / "__init__.py").touch()
    original = "def original():\n    return 1\n"
    source.write_text(original)
    docs = root / "docs"
    docs.mkdir()
    (docs / "intro.md").write_text("# Fixture\n")
    run(cli, "devkit", "init", "--package", "pkg", "--docs", "docs", "--no-build")
    run("git", "config", "--local", "codemap.hookMode", "foreground")
    data = root / ".codemap"
    graph = data / "graph.json"
    meta = data / "graph.json.meta.json"
    log = data / "rebuild.log"
    watch = root / "serve.log"

    def commit(label, outcome):
        report["stage"] = label
        before = log.read_bytes() if log.exists() else b""
        run("git", "add", "-A", "--", "pkg", "docs")
        run("git", "commit", "-m", label, timeout=180)
        after = log.read_bytes()
        require(after.startswith(before) and outcome in after[len(before):],
                "missing foreground hook outcome")
        report[label] = snapshot(data)
        return report[label]

    def scope():
        identity = json.loads(graph.read_bytes())["provenance"]["scope_id"]
        require(identity and identity == json.loads(meta.read_bytes())["scope"]["scope_id"],
                "graph and metadata disagree")
        return identity

    control = commit("control", b" ok ")
    old_scope = control["scope"] = scope()
    stamps = [(p.stat().st_ino, p.stat().st_mtime_ns) for p in (graph, meta)]
    report["stage"] = "initialize"
    args = [cli, "serve", "--graph", graph, "--source-root", root, "--mcp",
            "--watch", "--interval", "0.1", "--debounce", "0.1", "--currency-ttl", "0"]
    with watch.open("wb") as err, process(
        args, cwd=root, env=opts["env"], stdin=sp.PIPE, stdout=sp.PIPE, stderr=err
    ) as child:
        client = MCP(child)
        report["protocol"] = client.initialize()

        def resolve(name, outcome="ok", current=True):
            body, _ = client.call("resolve", {"name": name}, current=current, outcome=outcome)
            if body["outcome"] == "ok":
                require(body["result"]["id"] == name, "wrong symbol")
            return body

        require(b"[watch] following" in watch.read_bytes(), "watch not active")
        initial = resolve("pkg.m.original")
        require(initial["currency"]["scope_id"] == old_scope, "wrong startup scope")
        resolve("pkg.m.added", "not_found")
        source.write_text(original + "\ndef attempted():\n    return original()\n")
        docs.rename(root / "held")
        failed = commit("refused", b"FAILED")
        diagnostic = (data / "rebuild.log.err").read_bytes()
        require(b"`--docs docs`: no such directory" in diagnostic and b"build exited 2" in diagnostic,
                "expected missing docs refusal")
        failed["build_exit"] = 2
        # Restore the root for currency checks while leaving the source edit in place.
        (root / "held").rename(docs)
        time.sleep(1)  # several poll and debounce intervals
        failed["pair_unchanged"] = all(
            failed[p.name] == control[p.name] and (p.stat().st_ino, p.stat().st_mtime_ns) == stamp
            for p, stamp in zip((graph, meta), stamps)
        )
        failed["reloads"] = watch.read_bytes().count(b"[watch] reloaded")
        require(failed["pair_unchanged"] and failed["reloads"] == 0, "failed build published")
        resolve("pkg.m.original", current=False)
        absent = resolve("pkg.m.attempted", "not_found", current=False)
        failed.update(attempted=absent["outcome"], currency=absent["currency"]["status"])
        require(failed["currency"] == "behind" and absent["currency"]["recorded"] == old_scope,
                "expected old graph behind edited source")
        resolve("pkg.m.added", "not_found", current=False)

        source.write_text(original + "\ndef added():\n    return original()\n")
        good = commit("published", b" ok ")
        good["scope"] = scope()
        require(good["scope"] != old_scope
                and all(good[p.name] != control[p.name] for p in (graph, meta)), "old publication")
        deadline = time.monotonic() + 30
        while True:
            answer = resolve("pkg.m.added", outcome=None, current=False)
            reloads = watch.read_bytes().count(b"[watch] reloaded")
            if reloads and answer["outcome"] == "ok" and answer["currency"]["status"] == "current":
                break
            pause(deadline)
        require(answer["currency"]["scope_id"] == good["scope"], "wrong reloaded scope")
        good.update(symbol=answer["result"]["id"], currency=answer["currency"]["status"],
                    reloads=reloads)
        require(child.poll() is None, "MCP exited")
    report.update(stage="done", expected_outcome=True)
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cli", type=Path)
    sys.exit(run_fixture(parser.parse_args().cli, "live", experiment))
