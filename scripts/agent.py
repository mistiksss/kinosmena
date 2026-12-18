"""Bound OpenCode memory and time even when the provider keeps retrying."""

import os
import signal
import subprocess
import sys
import time
from pathlib import Path

target = Path(sys.argv[1]).resolve()
model = "opencode/deepseek-v4.1-flash-free"
prompt = (
    Path("scripts/prompt.txt").read_text()
    + "\n"
    + Path(".opencode/skills/festival/SKILL.md").read_text()
)
with (
    (target / "answer.md").open("w") as answer,
    (target / "opencode.log").open("w") as log,
):
    p = subprocess.Popen(
        [sys.argv[2], "run", "-m", model, prompt],
        cwd=target,
        stdout=answer,
        stdin=subprocess.DEVNULL,
        stderr=log,
        start_new_session=True,
    )
    deadline = time.monotonic() + 180
    while p.poll() is None:
        try:
            kb = (
                int(Path(f"/proc/{p.pid}/statm").read_text().split()[1])
                * os.sysconf("SC_PAGE_SIZE")
                // 1024
            )
        except (FileNotFoundError, IndexError):
            break
        if kb > 1900000 or time.monotonic() > deadline:
            os.killpg(p.pid, signal.SIGKILL)
            print("OpenCode: memory/time budget exceeded", file=log)
            break
        time.sleep(0.5)
    sys.exit(p.wait())
