"""R1-C156 D1–D3. Exercise the rendered Bash hook with Git and a gated fake pin."""

from __future__ import annotations

import os
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

from codemap import devkit
from codemap.devkit import install

pytestmark = pytest.mark.skipif(sys.platform != "linux", reason="Linux job control and flock")

LOG = Path(".codemap/rebuild.log")
GRAPH = Path(install.GRAPH)
META = Path(f"{GRAPH}.meta.json")
COMMIT = ["commit", "--allow-empty", "-qm", "fixture"]

PIN = r"""#!/bin/bash
if [[ $1 == devkit && $2 == index ]]; then
    echo index >> calls
    [[ $RESULT != index-fail ]]
    exit $?
fi
[[ $1 == build ]] || exit 2
echo build >> calls
echo "$@" >> args
while [[ $# -gt 0 && $1 != -o ]]; do shift; done
out=$2
trap 'touch terminated; exit 143' TERM
echo "$$ $PPID" > pids
while [[ -e gate ]]; do
    (( SECONDS < 15 )) || exit 3
    sleep 0.02
done
[[ $RESULT == noop ]] && exit 0
[[ $RESULT == meta-only ]] || echo new > "$out"
[[ $RESULT == graph-only ]] || echo recipe > "$out.meta.json"
[[ $RESULT == empty ]] && : > "$out"
[[ $RESULT != fail ]]
"""


def _script(path, body):
    path.write_text(body)
    path.chmod(0o755)


def _git(*args):
    subprocess.run(["git", *args], check=True, timeout=10)


@pytest.fixture(autouse=True)
def repo(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    for name in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "CODEMAP_FULL", "RESULT"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("PATH", f"{tmp_path}:{os.environ['PATH']}")
    _git("init", "-q", "--template=")
    Path(".git/hooks").mkdir(exist_ok=True)
    _git("config", "user.name", "Fixture")
    _git("config", "user.email", "fixture@example.org")
    _script(Path("fake-pin"), PIN)
    ctx = install.context({"package": "pkg"}, ["fake-pin"], "0.0.0")
    _script(Path(".git/hooks/post-commit"), devkit.render(devkit.template("post-commit.sh"), ctx))
    GRAPH.parent.mkdir()
    GRAPH.write_text("old")
    META.write_text("previous")
    yield
    Path("gate").unlink(missing_ok=True)


def _wait(path, fragment=""):
    deadline = time.monotonic() + 8
    while time.monotonic() < deadline:
        if path.exists() and fragment in path.read_text():
            return
        time.sleep(0.02)
    pytest.fail(f"waiting for {fragment!r} in {path}, log={LOG.read_text() if LOG.exists() else ''}")


def _foreground():
    _git("config", "--local", "codemap.hookMode", "foreground")


@pytest.mark.parametrize("mode", [None, "background", "foreground"])
def test_git_wait_and_process_groups(mode):
    if mode:
        _git("config", "--local", "codemap.hookMode", mode)
    Path("gate").touch()
    with subprocess.Popen(["git", *COMMIT], start_new_session=True) as git:
        try:
            _wait(Path("pids"), " ")
            assert "START" in LOG.read_text()
            assert GRAPH.read_text() == "old"
            if mode == "foreground":
                assert git.poll() is None
            else:
                assert git.wait(timeout=5) == 0
                build, supervisor = map(int, Path("pids").read_text().split())
                assert os.getpgid(supervisor) == supervisor != git.pid
                assert os.getpgid(build) == build != supervisor
                assert os.getsid(supervisor) == git.pid
        finally:
            Path("gate").unlink()
        assert git.wait(timeout=5) == 0
    if mode != "foreground":
        _wait(LOG, "full ok")
    assert "full ok" in LOG.read_text()
    assert GRAPH.read_text() == "new\n"
    assert META.read_text() == "recipe\n"
    assert Path("calls").read_text().splitlines() == ["build", "index"]


def test_supervisor_signal_stops_build_group():
    Path("gate").touch()
    _git(*COMMIT)
    _wait(Path("pids"), " ")
    build, supervisor = map(int, Path("pids").read_text().split())
    assert supervisor > 1 and os.getpgid(supervisor) == supervisor
    assert os.getpgid(build) == build
    os.kill(supervisor, signal.SIGTERM)
    _wait(LOG, "signal")
    _wait(Path("terminated"))
    assert GRAPH.read_text() == "old"
    assert META.read_text() == "previous"


@pytest.mark.parametrize("mode", ["off", "", "Foreground", "foreground ", "background\n", "bogus"])
def test_disabled_and_invalid_modes(mode, monkeypatch):
    monkeypatch.setenv("CODEMAP_FULL", "1")
    _git("config", "--local", "codemap.hookMode", mode)
    _git(*COMMIT)
    assert not Path(".codemap/rebuild.again").exists()
    assert not Path("calls").exists()
    if mode != "off":
        assert "FAILED" in LOG.read_text()


def test_config_error_is_not_unset(monkeypatch):
    monkeypatch.setenv("CODEMAP_FULL", "1")
    git = shutil.which("git")
    _script(Path("git"), f'#!/bin/bash\n[[ $1 == config ]] && exit 3\nexec "{git}" "$@"\n')
    subprocess.run([".git/hooks/post-commit"], timeout=10)
    assert "FAILED" in LOG.read_text()
    assert not Path("calls").exists()


@pytest.mark.parametrize("incremental", [False, True])
@pytest.mark.parametrize("result", ["fail", "noop", "graph-only", "meta-only", "empty"])
def test_failed_or_incomplete_build_keeps_live_pair(monkeypatch, incremental, result):
    _foreground()
    monkeypatch.setenv("RESULT", result)
    if incremental:
        Path(".codemap/last_full").touch()
    Path(install.GRAPH_NEXT).write_text("stale")
    Path(f"{install.GRAPH_NEXT}.meta.json").write_text("stale recipe")
    before = GRAPH.stat().st_ino, META.stat().st_ino
    _git(*COMMIT)
    assert ("--incremental" in Path("args").read_text()) == incremental
    assert (GRAPH.stat().st_ino, META.stat().st_ino) == before
    assert GRAPH.read_text() == "old"
    assert META.read_text() == "previous"
    assert Path("calls").read_text() == "build\n"
    log = LOG.read_text()
    assert "START" in log and "FAILED" in log and " ok" not in log


def test_graph_rename_failure_restores_metadata():
    _foreground()
    mv = shutil.which("mv")
    _script(Path("mv"), f'#!/bin/bash\n[[ ${{!#}} == {GRAPH} ]] && exit 1\nexec "{mv}" "$@"\n')
    _git(*COMMIT)
    assert "FAILED" in LOG.read_text()
    assert GRAPH.read_text() == "old"
    assert META.read_text() == "previous"
    assert Path("calls").read_text() == "build\n"


def test_index_failure_is_distinct_from_publication_failure(monkeypatch):
    _foreground()
    monkeypatch.setenv("RESULT", "index-fail")
    _git(*COMMIT)
    assert GRAPH.read_text() == "new\n"
    assert META.read_text() == "recipe\n"
    assert "full ok, index FAILED" in LOG.read_text()


def test_commits_during_build_coalesce_into_one_serialized_followup():
    Path("gate").touch()
    _git(*COMMIT)
    _wait(Path("pids"), " ")
    _git(*COMMIT)
    _git(*COMMIT)
    assert Path(".codemap/rebuild.again").exists()
    assert Path("calls").read_text() == "build\n"
    Path("gate").unlink()
    _wait(LOG, "incremental ok")
    assert LOG.read_text().count("START") == 2
    assert Path("calls").read_text().splitlines() == ["build", "index"] * 2
    assert not Path(".codemap/rebuild.again").exists()


def test_request_at_unlock_gets_a_followup():
    # Simulate the marker left by a losing requester at the last possible
    # instant before unlock, after any checks made under the lock.
    flock = shutil.which("flock")
    _script(Path("flock"), f"""#!/bin/bash
if [[ $1 == -u && ! -e injected ]]; then
    touch injected .codemap/rebuild.again
fi
exec "{flock}" "$@"
""")
    _git(*COMMIT)
    _wait(LOG, "incremental ok")
    assert Path("calls").read_text().splitlines() == ["build", "index"] * 2
    assert not Path(".codemap/rebuild.again").exists()
