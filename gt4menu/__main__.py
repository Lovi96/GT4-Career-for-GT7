"""GT4 Menu Converter: GT4's map on GT7's World Map and GT4's cursor in its menus, made from the player's own GT4."""

from __future__ import annotations

import argparse
from pathlib import Path
import struct
from typing import Callable, TypeVar

from gt4tools.common import (EXE_NAME, Settings, app_data, convert_or_remove, find_files, gt4_folder, is_interactive,
                             keep_console_running, rygt_folder)
from gt4tools.exe import ExeMod

from . import __version__
from .cursor_picture import make_cursors
from .map_picture import make_png

PICTURE = "gt4_world_map.png"
MAP_FILE = "projects/gtmode/*/TopRoot.gpb"
CURSORS = {"cursor": "gt4_cursor.png", "wait": "gt4_cursor_wait.png"}  # GT4's name: ours
CURSOR_FILE = "projects/cursor/*/CursorRoot.gpb"
T = TypeVar("T")


def _read(what: str, make: Callable[[], T]) -> T:
    try:
        return make()
    except (ValueError, KeyError, IndexError, struct.error) as e:
        raise RuntimeError(f"GT4's {what} could not be read: {e}") from e


def main() -> int:
    ap = argparse.ArgumentParser(prog="gt4menu", description="GT4's map and cursor in the menus of GT7")
    ap.add_argument("--rygt", help="your RyGT folder")
    ap.add_argument("--gt4", help="the folder of your decrypted GT4")
    ap.add_argument("--remove", action="store_true", help="put GT7's own map and cursor back")
    args = ap.parse_args()
    print("=" * 72)
    print(f"  GT4 MENU CONVERTER  (v{__version__})")
    print("  Gran Turismo 4's map and cursor in the menus of Gran Turismo 7")
    print("=" * 72 + "\n")

    interactive = is_interactive()
    settings = Settings("gt4_menu_converter.json")
    rygt = rygt_folder(settings, args.rygt, interactive)
    print(f"RyGT folder: {rygt}\n")
    settings.set(rygt_dir=str(rygt))
    exe = rygt / EXE_NAME
    data_dir = Path(__file__).parent / "data"
    mod = ExeMod(data_dir / "gt4_map_173.json", data_dir / "gt4_map_171.json")
    state = mod.state(exe)
    if state == "unsupported":
        mod.install(exe)  # says why not
    data = app_data(rygt)

    if args.remove or (state == "installed" and args.gt4 is None and convert_or_remove(interactive) == "remove"):
        mod.remove(exe)
        for name in (PICTURE, *CURSORS.values()):
            (data / name).unlink(missing_ok=True)
        print("Removed. The World Map and the cursor are GT7's own again.")
        return 0

    folder, files = gt4_folder(settings, args.gt4, interactive, lambda f: find_files(f, MAP_FILE),
                               r"map of GT4 (projects\gtmode\...\TopRoot.gpb)")
    settings.set(gt4_dir=str(folder))
    keep_console_running()  # no more questions from here on
    print(f"[1/3] Converting GT4's map from {files[0]} ...")
    pictures = {PICTURE: _read("map", lambda: make_png(files[0].read_bytes()))}
    cursor = find_files(folder, CURSOR_FILE)
    if cursor:
        print(f"[2/3] Converting GT4's cursor from {cursor[0]} ...")
        made = _read("cursor", lambda: make_cursors(cursor[0].read_bytes(), tuple(CURSORS)))
        pictures |= {CURSORS[name]: png for name, png in made.items()}
    else:
        print(r"[2/3] No cursor of GT4 (projects\cursor\...\CursorRoot.gpb) in that folder, GT7 keeps its own.")
    print(f"[3/3] Adding them to {EXE_NAME} ...")
    mod.install(exe)
    for name in (PICTURE, *CURSORS.values()):
        if name in pictures:
            (data / name).write_bytes(pictures[name])
        else:
            (data / name).unlink(missing_ok=True)
    print("\nDone! Start GT7 as usual and open the World Map.")
    print("To put GT7's own map and cursor back, run this again and choose \"Remove it\".")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (KeyboardInterrupt, EOFError):
        print("\nCancelled.")
        raise SystemExit(130)
    except (RuntimeError, OSError) as error:
        print(f"\n[ERROR] {error}")
        raise SystemExit(1)
