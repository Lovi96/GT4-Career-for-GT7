"""Folders and questions of the GT4 converters."""

from __future__ import annotations

import atexit
import json
import os
from pathlib import Path
import sys
from typing import Callable, Iterator

ROOT = Path(__file__).resolve().parent.parent
EXE_NAME = "Gran Turismo 7.exe"


class Settings:
    """A converter's own little settings file, beside its .bat."""

    def __init__(self, name: str):
        self.path = ROOT / name
        try:
            self.values = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self.values = {}
        if not isinstance(self.values, dict):
            self.values = {}

    def get(self, key: str) -> str:
        return str(self.values.get(key) or "")

    def set(self, **values: str) -> None:
        self.values |= values
        self.path.write_text(json.dumps(self.values, indent=2) + "\n", encoding="utf-8")


def clean_path(raw: str) -> str:
    """A typed path, or one dropped on the window (in quotes, or with backslashes before spaces on Linux)."""
    s = raw.strip().removeprefix("& ").strip()
    if len(s) >= 2 and s[0] == s[-1] and s[0] in "\"'":
        return s[1:-1].strip()
    if os.name != "nt" and "\\" in s and not Path(s).exists():
        import shlex

        try:
            return " ".join(shlex.split(s))
        except ValueError:
            pass
    return s


def _ask(prompt: str) -> str:
    ans = input(prompt)
    if ans.strip().lower() in ("q", "quit", "exit"):
        raise SystemExit(0)
    return clean_path(ans)


def _is_rygt(folder: str | Path) -> bool:
    return (Path(folder).expanduser() / EXE_NAME).is_file()


def _nearby() -> Iterator[Path]:
    for base in (Path.cwd(), ROOT, ROOT.parent):
        yield base
        try:
            yield from sorted(c for c in base.iterdir() if c.is_dir() and "rygt" in c.name.lower())
        except OSError:
            pass


def rygt_folder(settings: Settings, given: str | None, interactive: bool) -> Path:
    if given is not None:
        folder = Path(clean_path(given)).expanduser()
        if not _is_rygt(folder):
            raise RuntimeError(f"There is no '{EXE_NAME}' in {folder}")
        return folder.resolve()
    last = settings.get("rygt_dir")
    if last and _is_rygt(last):
        return Path(last)
    found = next(filter(_is_rygt, _nearby()), None)
    if not interactive:
        if found is None:
            raise RuntimeError('Your RyGT folder was not found. Name it with --rygt "<folder>".')
        return found.resolve()
    print(f"Where is your RyGT folder? (the one with '{EXE_NAME}' in it)")
    if found:
        print(f"  Found: {found}")
        print("  Press Enter to use it, or drop another folder on this window.")
    else:
        print("  Drop the folder on this window, or type its path, and press Enter.")
    while True:
        ans = _ask("RyGT folder: ")
        if not ans and found:
            print()
            return found.resolve()
        if ans and _is_rygt(ans):
            print()
            return Path(ans).expanduser().resolve()
        if ans:
            print(f"  [!] There is no '{EXE_NAME}' in that folder.\n")


def gt4_folder(settings: Settings, given: str | None, interactive: bool, find: Callable[[Path], object], wanted: str):
    """Asks for the folder of the decrypted GT4 and searches it: find(folder) returns what the converter needs, or
    something false. Returns (folder, what was found). wanted names it in the message when there is none."""
    def search(raw: str):
        folder = Path(raw).expanduser()
        if folder.is_file():
            return folder, None, "That is a file. " + (packed if folder.suffix.lower() in (".vol", ".iso") else "Drop the folder instead.")
        if not folder.is_dir():
            return folder, None, "That folder does not exist."
        print("  Searching...")
        if (found := find(folder)) or not any(f.suffix.lower() in (".vol", ".iso") for f in folder.iterdir()):
            return folder, found, f"No {wanted} in that folder. It has to be the unpacked GT4, not the disc or its GT4.VOL."
        return folder, None, "GT4 is still packed in there. " + packed

    packed = "Unpack its GT4.VOL first, then give me the folder with the unpacked files."
    last = settings.get("gt4_dir")
    if given is not None or not interactive:
        if not (given or last):
            raise RuntimeError('Name the folder of your decrypted GT4 with --gt4 "<folder>".')
        folder, found, problem = search(clean_path(given) if given is not None else last)
        if not found:
            raise RuntimeError(f"{folder}: {problem}")
        return folder.resolve(), found
    print("Where is your decrypted Gran Turismo 4? (the folder with the unpacked files of its GT4.VOL)")
    print("  Why unpacked? The GT4 disc holds the game's files in one huge archive, GT4.VOL. They are compressed in there")
    print("  and the archive is encrypted, so this converter can't find anything in the disc image or in GT4.VOL itself.")
    print("  Unpack GT4.VOL with a GT4 VOL extractor first: then every file lies in a normal folder and can be read.")
    print("  You need to do that only once: both GT4 converters use the same folder.")
    print("  Your GT4 files are only read, never changed.\n")
    print("  Drop the folder on this window, or type its path, and press Enter.")
    if last:
        print(f"  Press Enter alone to use the last one: {last}")
    while True:
        ans = _ask("GT4 folder: ") or last
        if not ans:
            continue
        folder, found, problem = search(ans)
        if found:
            print()
            return folder.resolve(), found
        print(f"  [!] {problem}\n")


def find_files(folder: Path, pattern: str, levels_up: int = 3) -> list[Path]:
    """Files like "projects/gtmode/*/TopRoot.gpb": in the folder or its "extracted", in one a few levels above (when a folder
    inside GT4 was given), or else anywhere below."""
    folder = folder.resolve()
    for up in (folder, *list(folder.parents)[:levels_up]):
        for root in (up, up / "extracted"):
            if files := sorted(root.glob(pattern)):
                return files
    return sorted(folder.rglob(pattern))


def app_data(rygt: Path) -> Path:
    """The folder the game sees as /APP_DATA."""
    saves = rygt / "user" / "savedata"
    ids = [p.parent.parent.name for p in sorted(saves.glob("CUSA*/download0/APP_DATA"))]
    ids += [p.name.split(".", 1)[0] for p in sorted(rygt.glob("CUSA*.RyGT.ini"))]
    folder = saves / (ids[0] if ids else "CUSA24769") / "download0" / "APP_DATA"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def convert_or_remove(interactive: bool) -> str:
    """The question when it is installed already: "convert" or "remove"."""
    if not interactive:
        return "convert"
    print("This is installed already.")
    print("  1) Convert again")
    print("  2) Remove it")
    ans = _ask("Choose 1 or 2 [1]: ")
    print()
    return "remove" if ans == "2" else "convert"


def is_interactive() -> bool:
    return sys.stdin.isatty()


def keep_console_running() -> None:
    """Windows: a click in the console window selects text and freezes the program until Esc. Turn that off until exit."""
    if os.name != "nt":
        return
    import ctypes

    kernel32 = ctypes.WinDLL("kernel32")
    kernel32.GetStdHandle.restype = ctypes.c_void_p
    handle = ctypes.c_void_p(kernel32.GetStdHandle(-10))  # STD_INPUT_HANDLE
    mode = ctypes.c_uint32()
    if not kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
        return  # not a console (redirected input)
    extended_flags, quick_edit = 0x80, 0x40
    if kernel32.SetConsoleMode(handle, (mode.value & ~quick_edit) | extended_flags):
        atexit.register(kernel32.SetConsoleMode, handle, mode.value | extended_flags)
