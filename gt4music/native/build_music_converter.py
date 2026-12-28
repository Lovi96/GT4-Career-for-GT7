#!/usr/bin/env python3
"""Build gt4music/native/converter into the converter the installer runs: gt4music/data/gt4music.exe (Windows) and gt4music (Linux).

Needs Zig, which compiles for both from anywhere: pip install ziglang
    python3 gt4music/native/build_music_converter.py
"""
from __future__ import annotations

from pathlib import Path
import subprocess
import sys
import tempfile

SRC = Path(__file__).resolve().parent / "converter"
OUT = SRC.parent.parent / "data"
TARGETS = {
    "gt4music.exe": ("x86_64-windows-gnu", ["-lmfplat", "-lmfreadwrite", "-lmfuuid", "-lole32", "-lshell32"]),
    "gt4music": ("x86_64-linux-musl", ["-static"]),
}


def main() -> int:
    for name, (target, libs) in TARGETS.items():
        with tempfile.TemporaryDirectory() as td:
            objs, jobs = [], []
            for src in [*SRC.glob("*.cpp"), *SRC.glob("*.c"), *(SRC / "libatrac9").glob("*.c")]:
                objs.append(str(Path(td) / f"{src.stem}.o"))
                lang = ["c++", "-std=c++20"] if src.suffix == ".cpp" else ["cc"]
                jobs.append(subprocess.Popen([sys.executable, "-m", "ziglang", *lang, "-target", target, "-mcpu=x86_64_v3", "-O2",
                                              "-DNDEBUG", "-fno-sanitize=undefined", "-I", str(SRC / "libatrac9"), "-c", str(src), "-o", objs[-1]]))
            if any([job.wait() for job in jobs]):
                return 1
            subprocess.run([sys.executable, "-m", "ziglang", "c++", "-target", target, "-s", *objs, *libs, "-o", str(OUT / name)], check=True)
        for extra in OUT.glob("gt4music*.pdb"):
            extra.unlink()
        print(f"{name}: {(OUT / name).stat().st_size:,} bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
