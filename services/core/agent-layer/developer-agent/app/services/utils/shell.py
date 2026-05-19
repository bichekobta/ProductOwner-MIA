from __future__ import annotations

import subprocess
from typing import List, Tuple


def run_cmd(
    args: List[str], cwd: str | None = None, timeout: int = 600
) -> Tuple[int, str, str]:
    proc = subprocess.Popen(
        args, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True
    )
    out, err = proc.communicate(timeout=timeout)
    return proc.returncode, out, err
