"""R1-C156 D2/D4 — inspect local policy and the installed file without running a hook."""

import json
import subprocess
import sys

import pytest

from codemap.devkit import install


@pytest.fixture
def repo(tmp_path, monkeypatch):
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", "/dev/null")
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    (tmp_path / "pkg").mkdir()
    monkeypatch.setattr(install, "running_pin", lambda: [sys.executable, "-I", "-m", "codemap"])
    monkeypatch.setattr(install, "pin_version", lambda pin: "1.0")
    monkeypatch.setattr(install, "pin_has_mcp", lambda pin: True)
    return tmp_path


def _init(root, hook=True):
    return install.init(root, package="pkg", consumers=[], docs=[], agents_file=None, claude_hooks=False,
                        codex=False, ci=None, hook=hook, build=False, ratchet=False, dry_run=False, force=False)


def _status(root, capsys, rc=0):
    capsys.readouterr()
    assert install.status(root, fmt="json") == rc
    report = json.loads(capsys.readouterr().out)
    assert report["needs_attention"] == bool(rc)
    return report


def _set_mode(root, value):
    subprocess.run(["git", "config", "--local", "codemap.hookMode", value], cwd=root, check=True)


@pytest.mark.parametrize("value", [None, "background", "foreground", "off", "", "OFF", "off ", "foreground\n"])
def test_requested_mode(repo, capsys, value):
    assert _init(repo) == 0
    if value is not None:
        _set_mode(repo, value)
    expected = "background" if value is None else value
    if expected not in ("background", "foreground", "off"):
        expected = "invalid"
    report = _status(repo, capsys, int(expected == "invalid"))
    assert report["hook_mode"] == expected
    assert report["hook_status"] == "current"
    if expected in ("off", "invalid"):
        assert "git config --local" in " ".join(report["hook_advice"])
        assert install.status(repo) == int(expected == "invalid")
        text = capsys.readouterr().out
        assert "post-commit hook keeps it" not in text and "codemap refresh" in text


def test_config_failure_is_not_unset(repo, monkeypatch, capsys):
    assert _init(repo) == 0
    run = subprocess.run

    def fail(cmd, **kwargs):
        if cmd[:2] != ["git", "config"]:
            return run(cmd, **kwargs)
        assert cmd == ["git", "config", "--local", "--get", "codemap.hookMode"]
        assert kwargs["cwd"] == repo
        return subprocess.CompletedProcess(cmd, 128, b"", b"cannot read config")

    monkeypatch.setattr(subprocess, "run", fail)
    report = _status(repo, capsys)
    assert report["hook_mode"] == "error" and report["hook_advice"]


def test_repeated_init_keeps_hook_and_local_choice(repo, capsys):
    assert _init(repo) == 0
    _set_mode(repo, "foreground")
    capsys.readouterr()
    assert _init(repo, hook=False) == 0
    note = capsys.readouterr().out
    assert "--no-hook is install-only" in note and "git config --local codemap.hookMode off" in note
    report = _status(repo, capsys)
    assert report["hook_mode"] == "foreground" and report["hook_status"] == "current"


def test_no_hook_is_fine(repo, capsys):
    assert _init(repo, hook=False) == 0
    report = _status(repo, capsys)
    assert report["hook_status"] == "disabled" and report["hook_advice"]
    assert not (repo / ".git/hooks/post-commit").exists()


def test_old_then_missing_hook_and_update(repo, capsys, monkeypatch):
    with monkeypatch.context() as old:
        old.setattr(install, "DEVKIT_VERSION", 9)
        assert _init(repo) == 0
    _set_mode(repo, "off")
    report = _status(repo, capsys, 1)
    assert report["hook_mode"] == "off" and report["hook_status"] == "outdated"
    assert install.status(repo) == 1
    text = capsys.readouterr().out
    assert "codemap.hookMode (requested): off" in text
    assert "before v10 ignore" in text and "codemap devkit update" in text
    assert install.update(repo, force=False, repin=False, dry_run=False) == 0
    report = _status(repo, capsys)
    assert report["hook_mode"] == "off" and report["hook_status"] == "current"
    assert "hook_mode" not in (repo / install.STATE).read_text()
    (repo / ".git/hooks/post-commit").unlink()
    report = _status(repo, capsys, 1)
    assert report["hook_status"] == "missing" and "devkit update" in " ".join(report["hook_advice"])


@pytest.mark.parametrize("kind", ["edited", "foreign"])
def test_update_protects_existing_hook(repo, capsys, kind):
    assert _init(repo) == 0
    hook = repo / ".git/hooks/post-commit"
    content = (hook.read_text() if kind == "edited" else "#!/bin/sh\n") + "echo mine\n"
    hook.write_text(content)
    _set_mode(repo, "off")
    assert install.update(repo, force=False, repin=False, dry_run=False) == 1
    assert hook.read_text() == content
    report = _status(repo, capsys, 1)
    assert report["hook_status"] == kind and report["hook_mode"] == "off"
    assert "before relying" in " ".join(report["hook_advice"])
