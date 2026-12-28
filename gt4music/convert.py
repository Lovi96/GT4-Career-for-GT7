"""Runs the converter (data/gt4music.exe or gt4music, source: native/converter) and tells how far it is.

It writes gt4_music.bin and the folder gt4_music into the folder the game knows as /APP_DATA, where the code in the exe
(native/gt4_music.c) reads them.
"""

from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path
import shutil
import subprocess
import sys

DATA_DIR = Path(__file__).resolve().parent / "data"
TABLE, SONGS = "gt4_music.bin", "gt4_music"
NEEDS_BYTES = 700 * 1024 * 1024  # about what all of GT4's music takes


MADE = {
    "notes": "played from the PS2's notes",
    "disc": "PS2 recording converted",
    "file": "your music file converted",
    "kept": "ready from the last time",
    "unreadable": "can't be read, GT7's own music plays there",
}


@dataclass(frozen=True)
class Found:
    menu: int = 0
    menu_all: int = 18
    race: int = 0
    race_all: int = 50

    def __bool__(self) -> bool:
        return self.menu + self.race > 0

    def __str__(self) -> str:
        return f"{self.menu} of GT4's {self.menu_all} menu tunes and {self.race} of its {self.race_all} race songs"


def _program() -> str:
    program = DATA_DIR / ("gt4music.exe" if os.name == "nt" else "gt4music")
    if not program.is_file():
        raise RuntimeError(f"{program.name} is missing in {DATA_DIR}. If your antivirus removed it, allow it there and unpack the zip again.")
    if os.name != "nt" and not os.access(program, os.X_OK):
        program.chmod(0o755)  # a zip does not keep that
    return str(program)


def _run(out: str, gt4: str, songs: str):
    """The program's lines, split into words. Fails if it does."""
    try:
        process = subprocess.Popen([_program(), out, gt4, songs], stdout=subprocess.PIPE, text=True, encoding="utf-8", errors="replace")
    except OSError as e:
        raise RuntimeError(f"The converter could not be started ({e}). If your antivirus blocks gt4music.exe, allow it there.") from e
    try:
        with process.stdout:
            for line in process.stdout:
                yield line.split()
    finally:
        if process.poll() is None and sys.exc_info()[0] is not None:
            process.kill()
        code = process.wait()
    if code:
        raise RuntimeError("The songs could not be written. Is the disk full?" if code == 1 else f"The converter stopped (code {code & 0xFFFFFFFF:#x}).")


def look(gt4: str | Path = "", songs: str | Path = "") -> Found:
    """What there is of GT4's music in a folder with GT4's files, and in one with music files."""
    found = Found()
    for words in _run("", str(gt4), str(songs)):
        if words[:1] == ["found"]:
            found = Found(*map(int, words[1:5]))
    return found


def convert(app_data: Path, gt4: str | Path, songs: str | Path) -> list[str]:
    """Makes GT4's tunes. Those that are there from before are kept. Returns the names of files that can't be read."""
    app_data.mkdir(parents=True, exist_ok=True)
    kept = sum(f.stat().st_size for f in (app_data / SONGS).glob("*.at9"))
    if shutil.disk_usage(app_data).free + kept < NEEDS_BYTES:
        raise RuntimeError("Too little room on the disk with RyGT: the converted music needs up to 700 MB.")
    unread = []
    for words in _run(str(app_data), str(gt4), str(songs)):
        if words[:1] == ["made"]:
            name = " ".join(words[4:])
            if words[3] == "unreadable":
                unread.append(name)
            print(f"  [{words[1]:>{len(words[2])}}/{words[2]}] {name}: {MADE[words[3]]}", flush=True)
    if not (app_data / TABLE).is_file():
        raise RuntimeError("None of the songs could be read.")
    return unread


def remove(app_data: Path) -> None:
    """Deletes what convert() made."""
    (app_data / TABLE).unlink(missing_ok=True)
    folder = app_data / SONGS
    for file in [*folder.glob("*.at9"), *folder.glob("*.inf"), *folder.glob("*.part"), folder / "found.txt"]:
        file.unlink(missing_ok=True)
    if folder.is_dir() and not any(folder.iterdir()):
        folder.rmdir()
