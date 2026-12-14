"""Test shim for the receiver process of #710, loaded through PYTHONPATH.

Inactive unless its variables are set (Linux only, it reads /proc/self/fd):
- RECEIVER_TEST_FULL_DIR: files under this folder take RECEIVER_TEST_FULL_AFTER
  bytes each, then every write fails with ENOSPC, as on a full volume.
- RECEIVER_TEST_SYNC_LOG: os.fsync, os.fdatasync, os.replace, os.rename and
  os.link append one line each to this file: "fsync <path>" or
  "replace <src> <dst>" (a link into place counts as a replace).
"""

import _io
import builtins
import errno
import io
import os

FULL_DIR = os.environ.get("RECEIVER_TEST_FULL_DIR")
FULL_AFTER = int(os.environ.get("RECEIVER_TEST_FULL_AFTER", "0"))
SYNC_LOG = os.environ.get("RECEIVER_TEST_SYNC_LOG")
real_open = io.open
written = {}  # real path -> bytes this process wrote to it


def fd_path(fd):
    try:
        return os.readlink(f"/proc/self/fd/{fd}")
    except OSError:
        return ""


def real(path):
    return os.path.realpath(os.fspath(path))


def is_full(path):
    return bool(path) and real(path).startswith(real(FULL_DIR) + os.sep)


def take(path, size):
    """How many of size bytes still fit in path, or ENOSPC when none do."""
    room = FULL_AFTER - written.get(path, 0)
    if room <= 0:
        raise OSError(errno.ENOSPC, os.strerror(errno.ENOSPC), path)
    part = min(room, size)
    written[path] = written.get(path, 0) + part
    return part


class FullFile:
    """A writable file object on the full volume."""

    def __init__(self, file, path):
        self._file = file
        self._path = path

    def write(self, data):
        part = take(self._path, len(data))
        self._file.write(data[:part])
        self._file.flush()
        if part < len(data):
            raise OSError(errno.ENOSPC, os.strerror(errno.ENOSPC), self._path)
        return len(data)

    def writelines(self, lines):
        for line in lines:
            self.write(line)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return self._file.__exit__(*exc)

    def __iter__(self):
        return iter(self._file)

    def __getattr__(self, name):
        return getattr(self._file, name)


if FULL_DIR:
    real_write = os.write

    def write(fd, data):
        path = fd_path(fd)
        if not is_full(path):
            return real_write(fd, data)
        return real_write(fd, bytes(data[: take(real(path), len(data))]))

    def open_full(file, mode="r", *args, **kwargs):
        opened = real_open(file, mode, *args, **kwargs)
        path = fd_path(file) if isinstance(file, int) else file
        if any(flag in mode for flag in "wax+") and is_full(path):
            return FullFile(opened, real(path))
        return opened

    os.write = write
    io.open = builtins.open = _io.open = open_full


if SYNC_LOG:

    def log(*parts):
        with real_open(SYNC_LOG, "a", encoding="utf-8") as f:
            f.write(" ".join(parts) + "\n")

    def synced(sync):
        def wrapper(fd):
            sync(fd)
            log("fsync", fd_path(fd if isinstance(fd, int) else fd.fileno()))

        return wrapper

    def moved(move):
        def wrapper(src, dst, *args, **kwargs):
            move(src, dst, *args, **kwargs)
            log("replace", real(src), real(dst))

        return wrapper

    os.fsync = synced(os.fsync)
    if hasattr(os, "fdatasync"):
        os.fdatasync = synced(os.fdatasync)
    os.replace = moved(os.replace)
    os.rename = moved(os.rename)
    os.link = moved(os.link)
