#!/usr/bin/env python3

from __future__ import annotations

import os
import re
import shutil
import subprocess
from dataclasses import dataclass


_VER_RE = re.compile(r"(?<!\d)(\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.\-]+)?)")


@dataclass(frozen=True)
class PathFingerprint:
    path: str
    inode: int
    size: int
    mtime_ns: int
    link_target: str | None = None
    link_target_inode: int | None = None
    link_target_size: int | None = None
    link_target_mtime_ns: int | None = None


def read_cached_version(path: str) -> str | None:
    try:
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            s = (f.read() or "").strip()
        return s or None
    except Exception:
        return None


def write_cached_version(path: str, version: str | None) -> None:
    s = (version or "").strip()
    try:
        # Ensure parent exists (useful for /var/tmp or custom paths).
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    except Exception:
        pass
    try:
        with open(path, "w", encoding="utf-8") as f:
            f.write(s + ("\n" if s else ""))
    except Exception:
        # Cache failures should never crash the app.
        return


def parse_openclaw_version(text: str) -> str | None:
    """
    Extract a version-like token from `openclaw --version` output.
    Accepts:
    - 2026.2.6-3
    - 0.4.12
    - 0.4.12+build.7
    """
    m = _VER_RE.search(text or "")
    if not m:
        return None
    return m.group(1)


def detect_openclaw_bin() -> str | None:
    """
    Return the best-effort path to the installed OpenClaw CLI binary.
    """
    if shutil.which("openclaw"):
        return "openclaw"
    for p in ("~/.npm-global/bin/openclaw", "~/.local/bin/openclaw", "~/.bun/bin/openclaw"):
        fp = os.path.expanduser(p)
        if os.path.exists(fp) and os.access(fp, os.X_OK):
            return fp
    return None


def fingerprint_path(path: str) -> PathFingerprint | None:
    """
    Lightweight fingerprint of a path. If it's a symlink, also fingerprints the target.
    Used to detect "openclaw was upgraded" without re-running `openclaw --version`.
    """
    try:
        st = os.stat(path, follow_symlinks=False)
    except Exception:
        return None

    link_target = None
    tgt_st = None
    try:
        if os.path.islink(path):
            link_target = os.readlink(path)
            # Make relative symlink targets comparable and fingerprint-able.
            if not os.path.isabs(link_target):
                link_target = os.path.normpath(os.path.join(os.path.dirname(path), link_target))
            tgt_st = os.stat(link_target, follow_symlinks=True)
    except Exception:
        link_target = link_target or None
        tgt_st = None

    if tgt_st is None:
        return PathFingerprint(path=path, inode=int(st.st_ino), size=int(st.st_size), mtime_ns=int(st.st_mtime_ns))

    return PathFingerprint(
        path=path,
        inode=int(st.st_ino),
        size=int(st.st_size),
        mtime_ns=int(st.st_mtime_ns),
        link_target=link_target,
        link_target_inode=int(tgt_st.st_ino),
        link_target_size=int(tgt_st.st_size),
        link_target_mtime_ns=int(tgt_st.st_mtime_ns),
    )


def detect_openclaw_version(*, timeout_s: float = 1.5) -> str | None:
    """
    Detect the *installed* OpenClaw CLI version on the current machine.

    We intentionally do not rely on repo files; this is for showing what the Pi
    actually has installed.
    """
    b = detect_openclaw_bin()
    candidates: list[list[str]] = []
    if b:
        candidates.append([b, "--version"])
        candidates.append([b, "version"])
    for cmd in candidates:
        try:
            cp = subprocess.run(
                cmd,
                check=False,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                timeout=timeout_s,
            )
            out = (cp.stdout or "").strip()
            v = parse_openclaw_version(out)
            if v:
                return v
        except Exception:
            continue

    # Fallbacks when openclaw exists but doesn't support version printing, or
    # when it's a python module installed without a CLI. Best-effort only.
    try:
        cp = subprocess.run(
            ["python3", "-m", "pip", "show", "openclaw"],
            check=False,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=timeout_s,
        )
        for line in (cp.stdout or "").splitlines():
            if line.lower().startswith("version:"):
                v = parse_openclaw_version(line.split(":", 1)[1].strip())
                if v:
                    return v
    except Exception:
        pass

    return None
