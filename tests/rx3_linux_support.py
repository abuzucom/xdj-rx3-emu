"""Locate a Linux system that can run the RX3 session scripts."""

import os
import shutil
import subprocess
import sys


def linux_python() -> list[str] | None:
    """Return a command for Python on Linux, or None without a Linux system."""
    if sys.platform.startswith("linux"):
        return [sys.executable]
    if os.name != "nt" or shutil.which("wsl") is None:
        return None
    probe = subprocess.run(["wsl", "python3", "-c", "pass"], capture_output=True, check=False)
    return ["wsl", "python3"] if probe.returncode == 0 else None
