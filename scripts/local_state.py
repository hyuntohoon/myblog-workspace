"""Private files and locks for the local translation worker, on Windows and POSIX.

On POSIX the directory and files must belong to the user and be closed to others. Windows
has no mode bits to check: the directory lives under the user profile and inherits its ACL.
"""
from __future__ import annotations

import json
import os
import stat
import sys
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

if sys.platform == "win32":
    import msvcrt
else:
    import fcntl

DEFAULT_DIR = Path.home() / ".local" / "share" / "myblog-translate"
DEFAULT_MODEL = "claude-sonnet-5-6"
DEFAULT_INVALID_PAUSE = 5  # unusable outputs before the worker pauses (owner, 2026-12-24)
# daily_cap None means "no cap" (owner, 2026-12-23).
DEFAULT_SETTINGS = {"enabled": False, "model": DEFAULT_MODEL, "daily_cap": None, "pause_reason": None,
                    "invalid_pause": DEFAULT_INVALID_PAUSE}
_NOFOLLOW = getattr(os, "O_NOFOLLOW", 0)
_POLL_SECONDS = 0.1
# Windows refuses to replace or open a file while another process is reading or replacing it.
_SHARING_RETRIES = 50


class StateError(RuntimeError):
    """The state directory or a state file is not safe to use."""


def is_link(path: Path) -> bool:
    """A symlink, or a Windows junction (which ``is_symlink`` does not report)."""
    junction = getattr(os.path, "isjunction", None)
    return path.is_symlink() or bool(junction and junction(path))


def _require_private(info, message):
    if sys.platform != "win32" and (info.st_uid != os.getuid() or info.st_mode & 0o077):
        raise StateError(message)


def _retry_sharing(operation):
    for attempt in range(_SHARING_RETRIES):
        try:
            return operation()
        except PermissionError:
            if sys.platform != "win32" or attempt == _SHARING_RETRIES - 1:
                raise
            time.sleep(_POLL_SECONDS)


def _lock(descriptor, blocking):
    """Own the lock on ``descriptor``, or raise BlockingIOError when not ``blocking``."""
    if sys.platform != "win32":
        fcntl.flock(descriptor, fcntl.LOCK_EX | (0 if blocking else fcntl.LOCK_NB))
        return
    # ``msvcrt.LK_LOCK`` gives up after about 10 seconds, so poll the non-blocking form.
    # The lock covers byte 0.
    while True:
        os.lseek(descriptor, 0, os.SEEK_SET)
        try:
            msvcrt.locking(descriptor, msvcrt.LK_NBLCK, 1)
            return
        except PermissionError:
            if not blocking:
                raise BlockingIOError("lock is held") from None
            time.sleep(_POLL_SECONDS)


def _unlock(descriptor):
    # POSIX releases on close. Windows documents that release on close may be delayed.
    if sys.platform == "win32":
        os.lseek(descriptor, 0, os.SEEK_SET)
        msvcrt.locking(descriptor, msvcrt.LK_UNLCK, 1)


class LocalState:
    def __init__(self, directory: Path = DEFAULT_DIR):
        self.directory = Path(directory)
        if is_link(self.directory):
            raise StateError("Unsafe state directory")
        self.directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        _require_private(self.directory.stat(), "State directory must be private (0700)")

    def _path(self, name):
        if not name.replace("-", "").replace(".", "").isalnum():
            raise ValueError("Invalid state filename")
        path = self.directory / name
        if is_link(path):
            raise StateError("Unsafe state file")
        return path

    def read(self, name, default=None):
        path = self._path(name)
        try:
            descriptor = _retry_sharing(lambda: os.open(path, os.O_RDONLY | _NOFOLLOW))
        except FileNotFoundError:
            return default
        with os.fdopen(descriptor, encoding="utf-8") as handle:
            info = os.fstat(handle.fileno())
            if not stat.S_ISREG(info.st_mode):
                raise StateError("State file must be a regular file")
            _require_private(info, "State file must be private (0600)")
            return json.load(handle)

    def write(self, name, value):
        path = self._path(name)
        descriptor, temporary = tempfile.mkstemp(prefix=".write-", dir=self.directory)
        try:
            with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
                if sys.platform != "win32":
                    os.fchmod(handle.fileno(), 0o600)
                json.dump(value, handle, ensure_ascii=False)
                handle.flush()
                os.fsync(handle.fileno())
            _retry_sharing(lambda: os.replace(temporary, path))
        finally:
            Path(temporary).unlink(missing_ok=True)

    @contextmanager
    def lock(self, name, blocking=True):
        descriptor = os.open(self._path(name), os.O_CREAT | os.O_RDWR | _NOFOLLOW, 0o600)
        try:
            info = os.fstat(descriptor)
            if not stat.S_ISREG(info.st_mode):
                raise StateError("Lock file must be a regular file")
            _require_private(info, "Lock file must be private")
            _lock(descriptor, blocking)
            try:
                yield
            finally:
                _unlock(descriptor)
        finally:
            os.close(descriptor)

    def settings(self):
        return {**DEFAULT_SETTINGS, **self.read("settings.json", {})}

    def update_settings(self, **changes):
        """Read-modify-write under ``control.lock``, shared by the worker and the control CLI."""
        with self.lock("control.lock"):
            settings = self.settings()
            settings.update(changes)
            self.write("settings.json", settings)
        return settings
