"""Kernel-enforced limits on what bash can touch.

One policy - read anything, write only inside the project, no network - and a
different enforcement mechanism per OS. The idea ports; the mechanism never does.

The macOS profile is adapted from openai/codex (Apache-2.0), simplified.
https://github.com/openai/codex
"""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

PROJECT = Path.cwd().resolve()

PROFILE = f"""(version 1)
(deny default)
(allow process-exec process-fork signal)
(allow file-read*)
(allow sysctl-read)
(deny network*)
(allow file-write* (subpath "{PROJECT}") (literal "/dev/null"))
(deny file-write* (subpath "{PROJECT}/.git"))
"""

_profile_path = None


def wrap(command):
    """Wrap a shell command in an OS sandbox. None means we have no sandbox."""
    global _profile_path
    if sys.platform == "darwin":
        fd, path = tempfile.mkstemp(prefix="neuralcode-", suffix=".sb")
        with os.fdopen(fd, "w") as f:
            f.write(PROFILE)
        _profile_path = path
        return ["sandbox-exec", "-f", str(path), "/bin/sh", "-c", command]

    if sys.platform.startswith("linux") and shutil.which("bwrap"):
        return [
            "bwrap",
            "--ro-bind", "/", "/",
            "--bind", str(PROJECT), str(PROJECT),
            "--dev", "/dev", "--proc", "/proc",
            "--unshare-net", "--die-with-parent",
            "/bin/sh", "-c", command,
        ]

    return None  # Windows, or Linux without bubblewrap


def name():
    if sys.platform == "darwin":
        return "seatbelt"
    if sys.platform.startswith("linux") and shutil.which("bwrap"):
        return "bubblewrap"
    return "none"


def run(command, timeout=60):
    """Run a command, sandboxed when the OS lets us."""
    sandboxed = wrap(command)
    try:
        return subprocess.run(
            sandboxed or command,
            shell=sandboxed is None,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    finally:
        if _profile_path:
            Path(_profile_path).unlink(missing_ok=True)