"""Cover cleanup of every process that a supervised session starts."""

import os
import subprocess
import sys
import unittest
from pathlib import Path

WSL_DIR = Path(__file__).resolve().parents[1] / "wsl"
DRIVER_TIMEOUT_SECONDS = 30

# The driver runs beside the supervisor because process state lives in Linux.
# It closes the watched pipe after the player reports its PID. It then reports
# whether that PID still runs after the supervisor returns.
DRIVER = """
import os, subprocess, sys, time
session, command = sys.argv[1:]
code = (
    "import sys; sys.path.insert(0, sys.argv[1]); from rx3_session import supervise;"
    "sys.exit(supervise([['bash', '-c', sys.argv[2]]], True))"
)
supervisor = subprocess.Popen(
    [sys.executable, "-c", code, session, command],
    stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True,
)
output = []
for line in supervisor.stdout:
    output.append(line)
    if line.startswith("PLAYER "):
        player = line.split()[1]
        break
supervisor.stdin.close()
supervisor.wait()

def is_running(pid):
    try:
        with open(f"/proc/{pid}/stat", encoding="utf-8", errors="replace") as stat:
            return stat.read().rpartition(")")[2].split()[0] not in "ZX"
    except (FileNotFoundError, ProcessLookupError):
        return False

deadline = time.monotonic() + 1
while is_running(player) and time.monotonic() < deadline:
    time.sleep(0.05)
if is_running(player):
    # A surviving player holds the output pipe open, so stop it before reading.
    os.kill(int(player), 9)
    output.append("PLAYER LEFT RUNNING\\n")
output.append(supervisor.stdout.read())
print("".join(output))
"""


def _run_session(command: str) -> str:
    """Run one shell session, close its console pipe, and return its output."""
    prefix = [sys.executable]
    session = str(WSL_DIR)
    if os.name == "nt":
        translated = subprocess.run(
            ["wsl", "wslpath", "-a", WSL_DIR.as_posix()], capture_output=True, text=True, check=True
        )
        prefix = ["wsl", "python3"]
        session = translated.stdout.strip()
    result = subprocess.run(
        [*prefix, "-", session, command],
        input=DRIVER,
        capture_output=True,
        text=True,
        check=True,
        timeout=DRIVER_TIMEOUT_SECONDS,
    )
    return result.stdout


class SessionCleanupTest(unittest.TestCase):
    def test_close_stops_player_started_by_timeout(self):
        output = _run_session("timeout 60 bash -c 'echo PLAYER $$; exec sleep 60' & wait")
        self.assertIn("OWNED CHILDREN REAPED", output)
        self.assertNotIn("PLAYER LEFT RUNNING", output)

    def test_close_lets_player_finish_its_shutdown(self):
        player = 'trap "sleep 0.5; echo SAVED; exit 0" TERM; echo PLAYER $$; while :; do sleep 0.1; done'
        output = _run_session(f"bash -c '{player}' & wait")
        self.assertIn("SAVED", output)
        self.assertNotIn("PLAYER LEFT RUNNING", output)

    def test_close_kills_player_that_ignores_shutdown(self):
        player = 'trap "" TERM; echo PLAYER $$; while :; do sleep 0.1; done'
        output = _run_session(f"timeout 60 bash -c '{player}' & wait")
        self.assertNotIn("PLAYER LEFT RUNNING", output)


if __name__ == "__main__":
    unittest.main()
