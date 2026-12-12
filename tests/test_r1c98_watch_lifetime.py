"""R1-C98. Hold stdin open independently of the wrapper's lifetime."""

import importlib.util
import json
import os
from pathlib import Path
import select
import shutil
import signal
import subprocess
import sys
import time
from contextlib import contextmanager

import pytest

from codemap import cli
from codemap.watch_lifetime import writer_lock


@pytest.fixture
def tree(tmp_path):
    pkg = tmp_path / "pkg"
    pkg.mkdir()
    src = pkg / "__init__.py"
    src.write_text("def f(): return 0\n")
    return src, tmp_path / "new" / "graph.json"


def watch(src, graph, *options):
    return ["watch", str(src.parent), "-o", str(graph), *options]


def finite(src, graph):
    return watch(src, graph, "--cycles", "0")


def lock_path(graph):
    return Path(str(graph) + ".watch.lock")


@pytest.mark.parametrize("existing", [True, False])
def test_refuse_final_graph_symlink(tree, existing, capsys):
    src, graph = tree
    graph.parent.mkdir()
    target = graph.with_name("valuable")
    if existing:
        target.write_bytes(b"untouched")
    try:
        graph.symlink_to(target)
    except OSError:
        pytest.skip("symlinks unavailable")
    assert cli.main(finite(src, graph)) == 2
    error = capsys.readouterr().err
    assert "symlink" in error and "real output" in error
    assert graph.is_symlink() and target.exists() == existing
    if existing:
        assert target.read_bytes() == b"untouched"
    assert not lock_path(graph).exists() and not lock_path(target).exists()


def test_directory_alias_shares_lock_and_preserves_recipe(tree, tmp_path, monkeypatch):
    src, graph = tree
    monkeypatch.chdir(tmp_path)
    graph.parent.mkdir()
    try:
        Path("alias").symlink_to(graph.parent, target_is_directory=True)
    except OSError:
        pytest.skip("symlinks unavailable")
    output = "./alias/graph.json"
    args = watch(src, output, "--cycles", "1", "--interval", "0")
    with writer_lock(graph):
        assert cli.main(args) == 2
        assert not graph.exists()
    assert cli.main(args) == 0
    recipe = json.loads(Path(str(graph) + ".meta.json").read_text())["argv"]
    assert recipe[recipe.index("-o") + 1] == output


def test_invalid_graph_paths_refused_before_loop(tree, monkeypatch):
    src, graph = tree
    graph.parent.mkdir()
    monkeypatch.setattr(cli, "_watch_loop", lambda *_: pytest.fail("entered loop"))
    for path in (graph.parent, graph.anchor, src / "graph.json", str(graph) + os.sep):
        assert cli.main(finite(src, path)) == 2

    original = Path.resolve

    def resolve(path, *args, **kwargs):
        if path == graph.parent:
            raise RuntimeError("symlink loop")
        return original(path, *args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(Path, "resolve", resolve)
        assert cli.main(finite(src, graph)) == 2
    assert not lock_path(graph).exists()


@pytest.mark.parametrize("value", ["-1", "nan", "inf", "-inf"])
def test_invalid_interval_refused_before_work(tree, value, monkeypatch, capsys):
    src, graph = tree
    option = f"--interval={value}"
    monkeypatch.setattr(cli, "_serve", lambda *_: pytest.fail("loaded graph"))
    assert cli.main([*finite(src, graph), option]) == 2
    assert not graph.parent.exists()
    assert cli.main(["serve", "--watch", "--graph", str(graph), option]) == 2
    assert capsys.readouterr().err.count("--interval") == 2


@pytest.mark.parametrize("transport", [[], ["--mcp"]])
def test_explicit_argv_cannot_arm_reader_exit(monkeypatch, transport):
    monkeypatch.setattr(cli, "_watch_owner", lambda *_: pytest.fail("armed exit monitor"))
    monkeypatch.setattr(cli, "_serve", lambda args: 0)
    assert cli.main(["serve", "--graph", "g", "--watch", *transport]) == 0
    assert cli.main(["serve", "--graph", "g", "--keep-alive", *transport]) == 2


def test_exclusion_before_stale_build_and_normal_release(tree):
    src, graph = tree
    assert cli.main(finite(src, graph)) == 0
    lock = lock_path(graph)
    original = lock.stat()
    files = [graph, Path(str(graph) + ".meta.json")]

    def snapshot():
        return [(p.stat().st_mtime_ns, p.read_bytes()) for p in files]

    before = snapshot()
    src.write_text("def f(): return 1\n")
    with writer_lock(graph):
        alias = graph.parent / ".." / graph.parent.name / graph.name
        peer = subprocess.run([sys.executable, "-m", "codemap", *finite(src, alias),
                               "--keep-alive"], capture_output=True, text=True, timeout=15)
        assert peer.returncode == 2 and not peer.stdout
        assert str(graph) in peer.stderr and str(os.getpid()) in peer.stderr
        assert snapshot() == before
        assert cli.main(finite(src, graph.with_name("other.json"))) == 0
    assert cli.main(finite(src, graph)) == 0
    assert snapshot() != before
    assert os.path.samestat(original, lock.stat())


@pytest.mark.parametrize("kind", ["symlink", "hardlink", "unrelated", "directory"])
def test_unsafe_lock_never_modifies_target(tree, kind):
    src, graph = tree
    graph.parent.mkdir()
    lock = lock_path(graph)
    target = graph.with_name("valuable")
    target.write_bytes(b"codemap watch pid=0000000001\n")
    if kind == "symlink":
        try:
            lock.symlink_to(target)
        except OSError:
            pytest.skip("symlinks unavailable")
    elif kind == "hardlink":
        lock.hardlink_to(target)
    elif kind == "directory":
        lock.mkdir()
    else:
        lock.write_bytes(b"unrelated\x00data")
    assert cli.main(finite(src, graph)) == 2
    assert not graph.exists()
    assert target.read_bytes() == b"codemap watch pid=0000000001\n"
    if kind == "unrelated":
        assert lock.read_bytes() == b"unrelated\x00data"


def test_release_on_failed_start(tree, monkeypatch):
    src, graph = tree

    def fail(*args):
        raise RuntimeError("startup failure")

    with monkeypatch.context() as patch:
        patch.setattr(cli, "_watch_start_is_stale", fail)
        assert cli.main(finite(src, graph)) == 1
    assert lock_path(graph).exists()
    assert cli.main(finite(src, graph)) == 0


@pytest.mark.parametrize("during_build", [False, True])
def test_owner_loss_at_publication_boundary(tree, monkeypatch, during_build):
    from codemap.watch_lifetime import WatchOwner
    src, graph = tree
    alive = True

    def stale(*args):
        nonlocal alive
        alive = during_build
        return True

    build = cli._cmd_build

    def finish_build(args):
        nonlocal alive
        alive = False
        return build(args)

    monkeypatch.setattr(cli, "_watch_owner", lambda args: WatchOwner())
    monkeypatch.setattr(WatchOwner, "alive", lambda self: alive)
    monkeypatch.setattr(cli, "_watch_start_is_stale", stale)
    monkeypatch.setattr(cli, "_cmd_build", finish_build)
    assert cli.main(finite(src, graph)) == 0
    assert graph.exists() == during_build
    assert Path(str(graph) + ".meta.json").exists() == during_build


# Use a real waiting parent, never a shell that could exec its last command.
_WRAPPER = "import subprocess, sys; sys.exit(subprocess.call(sys.argv[1:]))"


@contextmanager
def adopt_children():
    """Reap orphaned watchers even in containers with an inert PID 1."""
    if sys.platform != "linux":
        yield
        return
    import ctypes
    prctl = ctypes.CDLL(None).prctl
    previous = ctypes.c_int()
    assert prctl(37, ctypes.byref(previous), 0, 0, 0) == 0  # PR_GET_CHILD_SUBREAPER
    assert prctl(36, 1, 0, 0, 0) == 0  # PR_SET_CHILD_SUBREAPER
    try:
        yield
    finally:
        assert prctl(36, previous.value, 0, 0, 0) == 0


@contextmanager
def wrapped(args, *, uv=False):
    if os.name != "posix":
        pytest.skip("POSIX process groups")
    cmd = [sys.executable, "-m", "codemap", *args]
    if uv:
        if not sys.platform.startswith("linux") or not shutil.which("uv"):
            pytest.skip("requires Linux and uv")
        cmd = ["uv", "run", "--offline", "--no-project", *cmd]
    with adopt_children(), subprocess.Popen(
            [sys.executable, "-c", _WRAPPER, *cmd], start_new_session=True,
            stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, bufsize=0) as wrapper:
        try:
            yield wrapper
        finally:
            try:
                os.killpg(wrapper.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            wrapper.wait(timeout=5)
            if sys.platform == "linux":
                deadline = time.monotonic() + 5
                while True:
                    try:
                        pid, _ = os.waitpid(-wrapper.pid, os.WNOHANG)
                    except ChildProcessError:
                        break
                    if not pid:
                        assert time.monotonic() < deadline
                        time.sleep(.02)


def receive(pipe, marker=None, timeout=15):
    """Wait for a marker or EOF, including when the child stays blocked."""
    deadline = time.monotonic() + timeout
    data = b""
    while marker is None or marker not in data:
        remaining = deadline - time.monotonic()
        assert remaining > 0 and select.select([pipe], [], [], remaining)[0], data
        chunk = pipe.read(4096)
        if not chunk:
            assert marker is None, data
            break
        data += chunk
    return data


@pytest.mark.parametrize("uv", [False, True])
def test_idle_writer_exits_with_unreaped_wrapper(tree, uv):
    src, graph = tree
    with wrapped(watch(src, graph, "--interval", "60"), uv=uv) as wrapper:
        receive(wrapper.stderr, b"Ctrl-C")
        wrapper.terminate()
        assert receive(wrapper.stdout, timeout=3) == b""
        if sys.platform == "linux" and not uv:
            # Check graceful exit of the adopted writer, leaving its parent unreaped.
            pid = int(lock_path(graph).read_bytes().split(b"=")[1])
            deadline = time.monotonic() + 2
            while True:
                child, status = os.waitpid(pid, os.WNOHANG)
                if child:
                    assert status == 0
                    break
                assert time.monotonic() < deadline
                time.sleep(.02)
        assert cli.main(finite(src, graph)) == 0


def test_keep_alive_rebuilds_and_still_excludes_until_killed(tree):
    src, graph = tree
    with wrapped(watch(src, graph, "--keep-alive", "--interval", ".05",
                       "--quick-debounce", ".05")) as wrapper:
        receive(wrapper.stderr, b"Ctrl-C")
        wrapper.terminate()
        wrapper.wait(timeout=3)
        time.sleep(.5)
        src.write_text("def f(): return 2\n")
        receive(wrapper.stderr, b"rebuilt")
        assert cli.main(finite(src, graph)) == 2
        os.killpg(wrapper.pid, signal.SIGKILL)
        assert receive(wrapper.stdout, timeout=3) == b""
    assert cli.main(finite(src, graph)) == 0


@pytest.mark.parametrize("mode", ["json", "mcp", "plain", "keep", "eof"])
def test_stdio_lifetime(tree, mode):
    src, graph = tree
    assert cli.main(finite(src, graph)) == 0
    args = ["serve", "--graph", str(graph), "--interval", "60"]
    if mode != "plain":
        args.append("--watch")
    if mode == "keep":
        args.append("--keep-alive")
    request = {"op": "search", "args": {"term": "f"}}
    if mode == "mcp":
        if not importlib.util.find_spec("mcp"):
            pytest.skip("optional MCP transport")
        args.append("--mcp")
        request = {"jsonrpc": "2.0", "id": 1, "method": "initialize",
                   "params": {"protocolVersion": "2025-06-18", "capabilities": {},
                              "clientInfo": {"name": "watch-test", "version": "1"}}}
    with writer_lock(graph), wrapped(args) as wrapper:
        def ask():
            wrapper.stdin.write(json.dumps(request).encode() + b"\n")
            response = json.loads(receive(wrapper.stdout, b"\n"))
            if mode == "mcp":
                assert response["id"] == 1 and "serverInfo" in response["result"]
            else:
                assert response["ok"], response

        ask()
        if mode == "eof":
            wrapper.stdin.close()
            assert wrapper.wait(timeout=5) == 0
            assert receive(wrapper.stdout, timeout=3) == b""
            return
        wrapper.terminate()
        if mode in ("plain", "keep"):
            time.sleep(.5)
            ask()
            wrapper.stdin.close()
        assert receive(wrapper.stdout, timeout=3) == b""
