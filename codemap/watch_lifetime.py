"""Parent observation and cooperative output ownership for local watchers."""

from __future__ import annotations

import errno
import os
import re
import stat
import sys
import time
from contextlib import contextmanager
from pathlib import Path


def _process(pid: int) -> tuple[bytes, int] | None:
    """Linux state and parent. The parenthesized comm may itself contain ')'."""
    try:
        fields = Path(f"/proc/{pid}/stat").read_bytes().rpartition(b") ")[2].split()
        return fields[0], int(fields[1])
    except (OSError, IndexError, ValueError):
        return None


def _uv_owner(pid: int) -> int | None:
    proc = Path(f"/proc/{pid}")
    try:
        if Path(os.readlink(proc / "exe")).name != "uv":
            return None
        argv = (proc / "cmdline").read_bytes().split(b"\0")
        if argv[1:2] != [b"run"]:
            return None
    except OSError:
        return None
    info = _process(pid)
    return info[1] if info else None


class OwnerGone(Exception):
    """Stop at a safe boundary in the writer."""


class WatchOwner:
    def __init__(self) -> None:
        self.parent = os.getppid()
        self.linux = sys.platform == "linux"
        self.launcher = _uv_owner(self.parent) if self.linux else None

    def alive(self) -> bool:
        if os.getppid() != self.parent:
            return False
        if self.linux:
            parent = _process(self.parent)
            if parent and (parent[0] == b"Z" or
                           (self.launcher is not None and parent[1] != self.launcher)):
                return False
            if self.launcher:
                owner = _process(self.launcher)
                if owner and owner[0] == b"Z":
                    return False
        return True

    def check(self) -> None:
        if not self.alive():
            raise OwnerGone

    def sleep(self, seconds: float) -> None:
        deadline = time.monotonic() + seconds
        self.check()
        while seconds > 0.2:
            time.sleep(0.2)
            self.check()
            seconds = max(0, deadline - time.monotonic())
        time.sleep(seconds)
        self.check()


class WatchLockError(Exception):
    """A writer could not safely claim its output."""


def _regular(info: os.stat_result, path: Path) -> None:
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise WatchLockError(f"unsafe watch lock {path} (expected a single-link regular file)")


def _lock(fd: int) -> bool:
    try:
        if os.name == "nt":
            import msvcrt
            # Mandatory byte locks would also prevent a contender reading the PID.
            os.lseek(fd, 64, os.SEEK_SET)
            msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError as exc:
        if exc.errno in (errno.EAGAIN, errno.EACCES):
            return False
        raise
    return True


def _claim(fd: int, path: Path) -> None:
    held = _lock(fd)
    info = os.fstat(fd)
    _regular(info, path)
    if not os.path.samestat(info, path.lstat()):
        raise WatchLockError(f"watch lock changed while opening {path}")

    os.lseek(fd, 0, os.SEEK_SET)
    data = os.read(fd, 64)
    match = re.fullmatch(rb"codemap watch pid=([0-9]{10})\n", data)
    if not held:
        owner = f" (PID {int(match[1])})" if match else ""
        raise WatchLockError(f"another watch writer holds {path}{owner}; "
                             "stop that watcher or choose a different -o")
    # Only update our own fixed-size record. Never truncate an unrelated file.
    if len(data) != info.st_size or (data and not match):
        raise WatchLockError(f"unrecognized watch lock contents in {path}")
    record = f"codemap watch pid={os.getpid():010d}\n".encode("ascii")
    os.lseek(fd, 0, os.SEEK_SET)
    if os.write(fd, record) != len(record):
        raise OSError(f"short write to {path}")


def _lock_path(graph: Path) -> Path:
    if not graph.name or graph.name == "..":
        raise WatchLockError("specify a graph file, not a directory")
    try:
        graph.parent.mkdir(parents=True, exist_ok=True)
        # Canonicalize directory aliases only. Publication replaces the final entry.
        parent = graph.parent.resolve(strict=True)
        try:
            mode = (parent / graph.name).lstat().st_mode
        except FileNotFoundError:
            pass
        else:
            if stat.S_ISLNK(mode):
                raise WatchLockError("graph output is a symlink; specify the real output with -o")
            if not stat.S_ISREG(mode):
                raise WatchLockError("graph output must be a regular file")
    except (OSError, RuntimeError, ValueError) as exc:
        raise WatchLockError(f"cannot resolve graph output: {exc}") from exc
    return parent / (graph.name + ".watch.lock")


def _open_lock(path: Path) -> int:
    try:
        _regular(path.lstat(), path)
    except FileNotFoundError:
        pass
    flags = os.O_RDWR | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0)
    flags |= getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_BINARY", 0)
    return os.open(path, flags, 0o600)  # non-inheritable by default


@contextmanager
def writer_lock(graph: Path):
    """Hold a stable inode beside the resolved graph across atomic replacements."""
    path = _lock_path(graph)
    fd = None
    try:
        try:
            fd = _open_lock(path)
            _claim(fd, path)
        except OSError as exc:
            raise WatchLockError(f"cannot lock {path}: {exc}") from exc
        yield
    finally:
        if fd is not None:
            os.close(fd)
