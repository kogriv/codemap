"""Linux process acceptance for R1-C98. Run as a script with PYTHONPATH set to the checkout."""
import ctypes
import json
import os
from pathlib import Path
import select
import signal
import subprocess as sp
import sys
import tempfile
import time
from contextlib import contextmanager


def wait_for(predicate, timeout=30):
    deadline = time.monotonic() + timeout
    while not predicate():
        if time.monotonic() > deadline:
            raise TimeoutError(predicate)
        time.sleep(0.025)


@contextmanager
def wrapper(name, args, via_uv=False):
    """Own only this job's new group. Keep the child's stdin open across wrapper death."""
    cmd = [sys.executable, "-m", "codemap", *args]
    if via_uv:
        cmd = ["uv", "run", "--offline", "--no-project", *cmd]
    log = Path(name + ".log")
    with log.open("wb") as err:
        proc = sp.Popen(["sh", "-c", 'exec 3<&0; "$@" <&3 & wait "$!"', "wrapper", *cmd],
                        start_new_session=True, stdin=sp.PIPE, stdout=sp.PIPE,
                        stderr=err, bufsize=0)
    try:
        wait_for(lambda: "(poll " in log.read_text() or proc.poll() is not None)
        assert proc.poll() is None, log.read_text()
        yield proc
    except BaseException:
        print(log.read_text(), file=sys.stderr)
        raise
    finally:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        proc.wait(timeout=3)
        proc.stdin.close()
        proc.stdout.close()
        try:
            while True:
                os.waitpid(-proc.pid, 0)
        except ChildProcessError:
            pass


def empty(proc):
    try:
        while os.waitpid(-proc.pid, os.WNOHANG)[0]:
            pass
    except ChildProcessError:
        return True
    return False


def stop_owner(proc, label):
    start = time.monotonic()
    proc.terminate()
    proc.wait(timeout=2)
    wait_for(lambda: empty(proc), timeout=3 - (time.monotonic() - start))
    print(f"{label} exited after owner death in {time.monotonic()-start:.3f}s")


def request(proc, payload, reply=True):
    proc.stdin.write(json.dumps(payload).encode() + b"\n")
    if reply:
        assert select.select([proc.stdout], [], [], 30)[0], payload
        return json.loads(proc.stdout.readline())


def stats(proc, mcp=False, init=False):
    if not mcp:
        data = request(proc, {"op": "stats"})
    else:
        if init:
            result = request(proc, {"jsonrpc": "2.0", "id": 1, "method": "initialize",
                                    "params": {"protocolVersion": "2025-06-18", "capabilities": {},
                                               "clientInfo": {"name": "lifetime", "version": "1"}}})
            assert result["result"]["serverInfo"]
            request(proc, {"jsonrpc": "2.0", "method": "notifications/initialized"}, False)
        result = request(proc, {"jsonrpc": "2.0", "id": 2 if init else 3, "method": "tools/call",
                                "params": {"name": "stats", "arguments": {}}})
        data = result["result"]["structuredContent"]
    assert data["ok"] and data["answer_format"] == 13, data
    return data["result"]["nodes"]


def race(watch):
    """Two live launches against a missing artifact, with different path spellings."""
    Path("alias").symlink_to(".", target_is_directory=True)
    argv = [sys.executable, "-m", "codemap", *watch[:-1]]
    jobs = []
    try:
        for out in ("graph.json", "alias/graph.json"):
            jobs.append(sp.Popen([*argv, out], stdout=sp.PIPE, stderr=sp.PIPE))
        wait_for(lambda: any(job.poll() is not None for job in jobs))
        loser, = [job for job in jobs if job.poll() is not None]
        winner, = [job for job in jobs if job is not loser]
        stdout, stderr = loser.communicate(timeout=3)
        assert loser.returncode == 2 and not stdout and b"watch" in stderr, stderr
        wait_for(lambda: Path("graph.json.meta.json").exists())
        assert winner.poll() is None
        print("Two concurrent starts, one writer and one refusal (exit 2)")
    finally:
        for job in jobs:
            if job.poll() is None:
                job.kill()
            job.communicate(timeout=3)


def run():
    source = Path("pkg/__init__.py")
    source.parent.mkdir()
    source.write_text("x = 0\n")
    graph = Path("graph.json")
    watch = ["watch", "pkg", "-o", str(graph)]
    serve = ["serve", "--graph", str(graph), "--watch"]
    race(watch)
    for uv in (False, True):
        label = "uv" if uv else "direct"
        with wrapper(label, [*watch, "--interval", "60"], uv) as writer:
            old = graph.stat().st_mtime_ns
            stop_owner(writer, label)
            source.write_text(f"x = {int(uv)+1}\n")
            assert old == graph.stat().st_mtime_ns
    with wrapper("auto", [*watch, "--interval", ".05", "--keep-alive"]) as writer:
        writer.terminate()
        writer.wait(timeout=3)
        with (wrapper("reader", [*serve, "--interval", ".05"]) as reader,
              wrapper("mcp", [*serve, "--mcp", "--interval", ".05"], True) as mcp):
            before = stats(reader)
            assert before == stats(mcp, True, True)
            source.write_text("def added(): pass\ndef extra(): pass\n")
            for name in ("reader", "mcp"):
                wait_for(lambda: "reloaded " in Path(name + ".log").read_text())
            after = stats(reader)
            assert before < after and after == stats(mcp, True)
            print("JSON and MCP node counts agree before and after the edit")
            stop_owner(mcp, "MCP via uv, open stdin")
            stop_owner(reader, "JSON, open stdin")
        assert Path("auto.log").read_text().count(" rebuilt in ") == 2  # stale startup + save
        assert not empty(writer)
    with wrapper("autonomous-reader", [*serve, "--keep-alive"]) as reader:
        reader.terminate()
        reader.wait(timeout=3)
        time.sleep(1.2)
        stats(reader)
        reader.stdin.close()
        wait_for(lambda: empty(reader), timeout=3)
    print("Autonomous reader survived owner, served stats and stopped on EOF")


if __name__ == "__main__":
    if not sys.platform.startswith("linux") or ctypes.CDLL(None).prctl(36, 1, 0, 0, 0):
        raise SystemExit("requires Linux PR_SET_CHILD_SUBREAPER")
    with tempfile.TemporaryDirectory() as work:
        os.chdir(work)
        run()
