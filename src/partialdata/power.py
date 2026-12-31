"""Log whole-machine power on Apple laptops without admin rights.

macOS exposes the measured system load in the battery controller's telemetry. It refreshes
about once a minute, so it supports a mean power per model block, not per-call energy.
"""
from __future__ import annotations

import argparse
import re
import subprocess
import time
from pathlib import Path

POLL_S = 10
_FIELD = re.compile(r'"SystemLoad"=(\d+)')
_UPDATED = re.compile(r'"UpdateTime" = (\d+)')


def parse(text: str) -> tuple[int, float] | None:
    """(sensor timestamp, watts) from `ioreg` output, or None if not available."""
    load, updated = _FIELD.search(text), _UPDATED.search(text)
    if not load or not updated:
        return None
    return int(updated.group(1)), int(load.group(1)) / 1000


def read() -> tuple[int, float] | None:
    out = subprocess.run(["/usr/sbin/ioreg", "-rn", "AppleSmartBattery", "-w0"],
                         capture_output=True, text=True, check=True, timeout=10).stdout
    return parse(out)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--label", required=True, help="what the machine is doing")
    parser.add_argument("--seconds", type=float, default=float("inf"))
    args = parser.parse_args()
    if not args.out.exists():
        args.out.write_text("sensor_time,watts,label\n")
    deadline, last = time.time() + args.seconds, None
    while time.time() < deadline:
        sample = read()
        if sample and sample[0] != last:
            last = sample[0]
            with args.out.open("a") as log:
                log.write(f"{sample[0]},{sample[1]:.3f},{args.label}\n")
        time.sleep(POLL_S)


if __name__ == "__main__":
    main()
