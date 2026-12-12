"""Linux / Python 3.12: reproduce.py /path/to/codemap [--foreground | --protected]

Default simulates v9. Use --protected for the v10 background hook.
Test what a forced Git-group reap can cause, not what happened on HP.
Run standalone so every adopted child belongs to this experiment.
"""

import argparse
import ctypes
import hashlib
import json
import os
from pathlib import Path
import re
import signal
import subprocess as sp
import sys
import tempfile
import time


GATE = """\
import json, os, sys, time
from pathlib import Path

if sys.argv[1] == "build":
    marker = Path(".codemap/start")
    tmp = marker.with_suffix(".tmp")
    tmp.write_text(json.dumps([os.getpid(), os.getppid()]))
    tmp.rename(marker)
    deadline = time.monotonic() + 90
    while not Path(".codemap/release").exists():
        if time.monotonic() >= deadline:
            sys.exit(124)
        time.sleep(0.02)
cli = os.environ["FIXTURE_CLI"]
os.execv(cli, [cli, *sys.argv[1:]])
"""


class FixtureError(RuntimeError):
    """Safe diagnostic without command output or paths."""


def require(condition, reason):
    if not condition:
        raise FixtureError(reason)


def pause(deadline):
    if time.monotonic() >= deadline:
        raise TimeoutError
    time.sleep(0.02)


def drain(cleanup=False):
    """Reap through the last descendant, including orphaned build workers."""
    deadline = time.monotonic() + (10 if cleanup else 180)
    exits = {}
    while True:
        try:
            pid, status = os.waitpid(-1, os.WNOHANG)
        except ChildProcessError:
            return exits
        if pid:
            exits[pid] = os.waitstatus_to_exitcode(status)
            continue
        if cleanup:
            # Only direct children. No concurrent waiter can free their PIDs.
            for child in Path("/proc/thread-self/children").read_text().split():
                try:
                    os.kill(int(child), signal.SIGKILL)
                except ProcessLookupError:
                    pass
        pause(deadline)


def snapshot(data):
    def digest(name):
        path = data / name
        return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None

    return {name: digest(name) for name in (
        "graph.json", "graph.json.meta.json", "graph.next.json",
        "graph.next.json.meta.json", "rebuild.log",
    )}


def fixture_options(root, cli):
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("GIT_", "CODEMAP_", "PYTHON"))}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               GIT_AUTHOR_NAME="Fixture", GIT_COMMITTER_NAME="Fixture",
               GIT_AUTHOR_EMAIL="fixture@example.invalid",
               GIT_COMMITTER_EMAIL="fixture@example.invalid", FIXTURE_CLI=str(cli))
    private = str(root.parent)
    env.update(HOME=private, TMPDIR=private, XDG_CACHE_HOME=private,
               XDG_CONFIG_HOME=private, XDG_DATA_HOME=private, PYTHONDONTWRITEBYTECODE="1")
    return dict(cwd=root, env=env, stdin=sp.DEVNULL, stdout=sp.DEVNULL, stderr=sp.DEVNULL)


def experiment(root, cli, run, opts, report):
    foreground = report["mode"] == "foreground"
    protected = report["mode"] == "protected"

    def commit(label):
        run("git", "add", "--", "pkg")
        return sp.Popen(["git", "commit", "-m", label], **opts, start_new_session=True)

    run("git", "init", "--template=")
    source = root / "pkg/__init__.py"
    source.parent.mkdir()
    source.write_text("def original():\n    return 1\n")
    run(cli, "devkit", "init", "--package", "pkg", "--no-build")
    state = json.loads((root / ".codemap-devkit.json").read_text())
    report.update(version=state["written_by"], devkit=state["devkit_version"])
    if protected:
        require(state["devkit_version"] == 10, "expected v10 hook")
    data = root / ".codemap"
    log = data / "rebuild.log"
    report["stage"] = "control"
    require(commit("control").wait(180) == 0, "control commit failed")
    drain()
    old = report["control"] = snapshot(data)
    pair = ("graph.json", "graph.json.meta.json")
    pending = ("graph.next.json", "graph.next.json.meta.json")
    control_log = log.read_bytes() if log.exists() else b""
    require(all(old[k] for k in pair) and not any(old[k] for k in pending)
            and b" ok " in control_log, "control publication failed")

    report["stage"] = "gate"
    hook = root / ".git/hooks/post-commit"
    (data / "gate.py").write_text(GATE)
    (data / "python").symlink_to(sys.executable)
    script, count = re.subn(r"^C=.*$", "C='.codemap/python -I .codemap/gate.py'",
                            hook.read_text(), flags=re.M)
    require(count == 1, "unexpected hook assignment")
    hook.write_text(script)
    if foreground:
        run("git", "config", "--local", "codemap.hookMode", "foreground")
    source.write_text(source.read_text() + "\ndef added():\n    return original()\n")
    git = commit("change")
    marker = data / "start"
    deadline = time.monotonic() + 60
    if not foreground:
        require(git.wait(60) == 0, "commit failed")
        report["git_exited_before_reap"] = True
    while not marker.exists():
        if foreground:
            require(git.poll() is None, "Git exited before release")
        pause(deadline)
    build, supervisor = json.loads(marker.read_text())
    report["before_release"] = snapshot(data)
    require(all(report["before_release"][k] == old[k] for k in pair),
            "live pair changed before release")
    sid = git.pid
    require(sid > 1 and sid not in (os.getpgrp(), os.getsid(0))
            and os.getsid(build) == sid, "unexpected session")
    report["build_separate_group"] = os.getpgid(build) != sid
    if foreground:
        require(git.poll() is None, "Git exited before release")
        report["git_waiting"] = True
    else:
        # The unreaped direct child pins Git's session ID even if the
        # original process group is empty. No other session can reuse it.
        require(str(supervisor) in Path("/proc/thread-self/children").read_text().split()
                and os.getsid(supervisor) == sid and os.getpgid(build) == build,
                "unexpected adoption or build group")
        report["supervisor_adopted"] = True
        group = os.getpgid(supervisor)
        report["supervisor_in_git_group"] = group == sid
        require(group == (supervisor if protected else sid), "unexpected supervisor group")
        try:
            os.killpg(sid, signal.SIGKILL)
            report["git_group_signalled"] = True
        except ProcessLookupError:
            require(protected, "missing v9 Git group")
            report["git_group_signalled"] = False
        if protected:
            require(os.waitpid(supervisor, os.WNOHANG)[0] == 0, "supervisor exited early")
        else:
            while True:
                pid, status = os.waitpid(supervisor, os.WNOHANG)
                if pid:
                    break
                pause(deadline)
            require(os.waitstatus_to_exitcode(status) == -signal.SIGKILL, "reap failed")
            report["supervisor_signal"] = "SIGKILL"

    report["stage"] = "completion"
    (data / "release").touch()
    require(git.wait(180) == 0, "commit failed")
    exits = drain()
    after = report["after"] = snapshot(data)
    unchanged = report["pair_unchanged"] = all(after[k] == old[k] for k in pair)
    silent = report["log_unchanged"] = after["rebuild.log"] == old["rebuild.log"]
    if protected:
        report["supervisor_exit"] = exits.get(supervisor)
        require(exits.get(supervisor) == 0, "supervisor failed")
    if foreground or protected:
        new_log = log.read_bytes()
        ok = (all(after[k] and after[k] != old[k] for k in pair)
              and not any(after[k] for k in pending) and new_log.startswith(control_log)
              and b" ok " in new_log[len(control_log):])
    else:
        report["build_exit"] = exits.get(build)
        ok = (exits.get(build) == 0 and unchanged and silent
              and all(after[n] and after[n] != old[p] for n, p in zip(pending, pair)))
    report.update(stage="done", expected_outcome=ok)
    return int(not ok)


def run_fixture(cli, mode, action):
    report = {"mode": mode, "stage": "setup"}
    try:
        signal.signal(signal.SIGTERM, signal.default_int_handler)
        # PR_SET_CHILD_SUBREAPER
        require(ctypes.CDLL(None).prctl(36, 1, 0, 0, 0) == 0, "subreaper unavailable")
        with tempfile.TemporaryDirectory() as tmp:
            try:
                root = Path(tmp) / "repo"
                root.mkdir()
                cli = cli.absolute()
                opts = fixture_options(root, cli)

                def run(*args, timeout=60):
                    sp.run(args, **opts, check=True, timeout=timeout)

                return action(root, cli, run, opts, report)
            finally:
                drain(cleanup=True)
    except (Exception, KeyboardInterrupt) as exc:
        report["error"] = str(exc) if type(exc) is FixtureError else type(exc).__name__
        if isinstance(exc, sp.CalledProcessError):
            report["exit"] = exc.returncode
        return 2
    finally:
        print(json.dumps(report, sort_keys=True))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cli", type=Path)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--foreground", dest="mode", action="store_const", const="foreground")
    modes.add_argument("--protected", dest="mode", action="store_const", const="protected")
    args = parser.parse_args()
    return run_fixture(args.cli, args.mode or "reap", experiment)


if __name__ == "__main__":
    sys.exit(main())
