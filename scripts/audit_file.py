"""Bounded read-only input for local audits; no network or publication."""

from __future__ import annotations

import os
from pathlib import Path
import stat


def read_bounded(path: Path, *, max_bytes: int, private: bool = False) -> bytes:
    """Reject non-regular, replaced, growing or changing files.

    Only the final path component is protected from symlinks. The caller must
    select a trusted parent directory; this is not a filesystem sandbox.
    Private inputs must belong to the effective user and have no group or
    other permissions. Empty inputs are left to the format-specific parser.
    """
    before = path.lstat()
    if not stat.S_ISREG(before.st_mode) or before.st_size > max_bytes:
        raise ValueError("invalid bounded input")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        opened = os.fstat(stream.fileno())
        if identity(before) != identity(opened):
            raise ValueError("input replaced before open")
        if private and (opened.st_uid != os.geteuid() or opened.st_mode & 0o077):
            raise ValueError("input is not private")
        data = stream.read(max_bytes + 1)
        after = os.fstat(stream.fileno())
    if len(data) != opened.st_size or identity(opened) != identity(after):
        raise ValueError("input changed while reading")
    if len(data) > max_bytes:
        raise ValueError("input exceeds limit")
    return data


def identity(info: os.stat_result) -> tuple:
    return (
        info.st_dev,
        info.st_ino,
        info.st_mode,
        info.st_uid,
        info.st_gid,
        info.st_size,
        info.st_mtime_ns,
        info.st_ctime_ns,
    )
