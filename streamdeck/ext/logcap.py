"""Keep the launchd log small.

launchd appends the app's output to ~/Library/Logs/streamdeck-xl.log forever,
and the app logs a line for every key it redraws: 527 MB in four and a half
months, three quarters of it "Updating key". So `install()` wraps the console's
`log`, the one path every message takes:

  - "Updating key N for ..." is dropped. Everything else is still logged.
  - At startup, and hourly as messages come in, a log over MAX_BYTES is cut
    down to its newest KEEP_BYTES.

The cut happens in place, not by renaming: launchd opened the file and nothing
reopens it, so a renamed log would just keep growing under its new name. It is
done from `log` itself, on the thread that writes, so no line is lost between
reading the tail and truncating. Append mode makes the next write land at the
new end of the file.
"""
from __future__ import annotations

import fcntl
import os
import stat
import sys
import time
from typing import Any

MAX_BYTES = 20 * 1024 * 1024
KEEP_BYTES = 5 * 1024 * 1024
CHECK_EVERY = 3600.0

NOISE = "Updating key "


def trim(fd: int, max_bytes: int = MAX_BYTES, keep_bytes: int = KEEP_BYTES) -> bool:
    """Cut the file behind `fd` to its newest `keep_bytes` if it is too big.

    Only a regular file open for reading AND appending, which is how launchd
    opens it. A terminal, a pipe or a shell redirect (write-only) is not ours to
    cut. Never raises: a log that can't be trimmed must not stop the deck.
    """
    try:
        info = os.fstat(fd)
        flags = fcntl.fcntl(fd, fcntl.F_GETFL)
        ours = (
            stat.S_ISREG(info.st_mode)
            and flags & os.O_ACCMODE == os.O_RDWR
            and flags & os.O_APPEND
        )
        if not ours or info.st_size <= max_bytes:
            return False
        tail = os.pread(fd, keep_bytes, info.st_size - keep_bytes)
        tail = tail[tail.find(b"\n") + 1 :]  # start on a whole line
        os.ftruncate(fd, 0)
        view = memoryview(tail)
        while view:
            view = view[os.write(fd, view) :]
    except OSError:
        return False
    return True


def _trim_stdout() -> None:
    try:
        sys.stdout.flush()
        fd = sys.stdout.fileno()
    except (OSError, ValueError, AttributeError):
        return  # no real stdout (closed, or captured by a test)
    trim(fd)


def install(console: Any) -> None:
    """Wrap `console.log`. Idempotent, like `wrap.install()`."""
    if getattr(console.log, "_logcap", False):
        return
    original = console.log
    _trim_stdout()
    next_check = time.monotonic() + CHECK_EVERY

    def log(*objects: Any, _stack_offset: int = 1, **kwargs: Any) -> None:
        nonlocal next_check
        if not (objects and isinstance(objects[0], str) and objects[0].startswith(NOISE)):
            # +1: the file:line column must name the caller, not this wrapper.
            original(*objects, _stack_offset=_stack_offset + 1, **kwargs)
        now = time.monotonic()
        if now >= next_check:
            next_check = now + CHECK_EVERY
            _trim_stdout()

    log._logcap = True  # type: ignore[attr-defined]
    console.log = log