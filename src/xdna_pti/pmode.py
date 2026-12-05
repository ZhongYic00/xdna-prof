"""Power-mode control for counters (pkexec-authorized).

Setting pmode needs ``DRM_IOCTL_AMDXDNA_SET_STATE``, which is root-only.  The tool
never assumes it can: it asks ``pkexec`` for exactly this one command, records
whether it worked, and restores the previous mode in ``finally``.  If the
authorization is denied the measurement still runs (with ``W_PMODE``), because a
gated count is a lower bound, not a failure.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from contextlib import contextmanager
from dataclasses import dataclass

DEFAULT_BDF = os.environ.get("XDNA_BDF", "0000:66:00.1")
XRTSMI = os.environ.get("XDNA_XRTSMI", "/opt/xilinx/xrt/bin/xrt-smi")


@dataclass
class Result:
    requested: str
    rc: int
    output: str
    used_pkexec: bool

    @property
    def ok(self) -> bool:
        return self.rc == 0 and "is set to" in self.output


def configure(mode: str, *, bdf: str = DEFAULT_BDF, timeout: float = 60.0,
              use_pkexec: bool = True) -> Result:
    if mode not in ("default", "powersaver", "balanced", "performance", "turbo"):
        raise ValueError(f"unknown pmode {mode!r}")
    cmd = [XRTSMI, "configure", "-d", bdf, "--pmode", mode]
    used = False
    if use_pkexec and os.geteuid() != 0 and shutil.which("pkexec"):
        cmd = ["pkexec", *cmd]
        used = True
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return Result(mode, p.returncode, (p.stdout + p.stderr).strip(), used)
    except subprocess.TimeoutExpired:
        return Result(mode, 124, "pkexec/xrt-smi timed out (authorization?)", used)


@contextmanager
def turbo(*, bdf: str = DEFAULT_BDF, restore_to: str = "default",
          use_pkexec: bool = True, timeout: float = 60.0):
    """Set turbo, yield the set-result, restore in ``finally``."""
    set_result = configure("turbo", bdf=bdf, timeout=timeout, use_pkexec=use_pkexec)
    holder: dict = {}
    try:
        yield set_result, holder
    finally:
        holder["restore"] = configure(restore_to, bdf=bdf, timeout=timeout, use_pkexec=use_pkexec)
