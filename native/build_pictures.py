#!/usr/bin/env python3
"""Build native/pictures into the tool the installer makes its car pictures with (gt4gt7/pictures.py):
gt4gt7/data/gt4pictures.exe (Windows) and gt4pictures (Linux).

Needs Zig, which compiles for both from anywhere: pip install ziglang
    python3 native/build_pictures.py
"""
from __future__ import annotations

from pathlib import Path
import subprocess
import sys

SRC = Path(__file__).resolve().parent / "pictures"
OUT = SRC.parent.parent / "gt4gt7" / "data"
TARGETS = {"gt4pictures.exe": "x86_64-windows-gnu", "gt4pictures": "x86_64-linux-musl"}


def main() -> int:
    jobs = [subprocess.Popen([sys.executable, "-m", "ziglang", "c++", "-std=c++20", "-target", target, "-mcpu=x86_64_v3", "-O2",
                              "-DNDEBUG", "-fno-sanitize=undefined", "-static", "-s", *map(str, SRC.glob("*.cpp")), "-o", str(OUT / name)])
            for name, target in TARGETS.items()]
    if any([job.wait() for job in jobs]):
        return 1
    for extra in OUT.glob("gt4pictures*.pdb"):
        extra.unlink()
    for name in TARGETS:
        print(f"{name}: {(OUT / name).stat().st_size:,} bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
