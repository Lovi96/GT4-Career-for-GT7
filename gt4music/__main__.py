"""GT4 Music Converter: GT4's music in the menus and races of GT7, made from the player's own GT4."""

from __future__ import annotations

import argparse
from pathlib import Path

from gt4tools.common import (EXE_NAME, Settings, app_data, clean_path, convert_or_remove, gt4_folder, is_interactive,
                             keep_console_running, rygt_folder)
from gt4tools.exe import ExeMod

from . import __version__
from .convert import SONGS, Found, convert, look, remove


def _find(folder: Path) -> tuple[str, str, Found] | None:
    """(folder with GT4's files, folder with music files, what is in them); one of the folders is ""."""
    if found := look(folder):
        return str(folder), "", found
    if found := look("", folder):
        return "", str(folder), found
    return None


def _ask_songs(gt4: str, last: str) -> str:
    """The folder with the songs as music files, "" = none."""
    print("Do you also have GT4's songs as FLAC or MP3 files? (optional)")
    print("  The PS2 plays its menu music from notes. The recordings of the soundtrack CD sound better and are used")
    print("  instead. Drop the folder with your files on this window, or just press Enter.")
    if last:
        print(f"  Press Enter to use the last one: {last}")
        print("  Type - to use none.")
    while True:
        ans = clean_path(input("Music files folder: ")) or last
        if ans in ("", "-"):
            print()
            return ""
        folder = Path(ans).expanduser()
        if not folder.is_dir():
            print("  [!] That folder does not exist.\n")
        elif found := look("", folder):
            print(f"  Found {found}.\n")
            return str(folder.resolve())
        else:
            print("  [!] There are no songs of GT4 in that folder.\n")
        last = ""


def _explain(gt4: bool, songs: bool) -> None:
    """Why this takes minutes."""
    print("WHAT HAPPENS NOW, AND WHY IT TAKES A FEW MINUTES")
    if gt4:
        print("""
  GT4's menu songs are not on the disc as recordings. To save space, GT4 has only their notes, much like MIDI
  files: which instrument plays which note, when, and how loud. Beside them are short sound samples of the
  instruments. The PS2 plays every song live from these while you are in the menus. GT7 can't do that, it
  only plays finished recordings. So this converter plays the songs itself, note by note as the PS2 does, and
  records them.

  GT4's race songs are recordings, but in the PS2's own format, which GT7 can't read. They are unpacked first.""")
    if songs:
        print("""
  Your music files are used where they fit GT4's songs. The CD's songs fade out at the end, but in GT4's
  menus they go round without a break. So the fade is undone and the place to jump back to is looked for.""")
    print("""
  Then every song
    - is made as loud as GT7's own music in the same menu or in the races,""")
    print("""    - gets the marks where GT4 lets it go round, if it is a menu song,
    - is packed into ATRAC9, the format of GT7's own music. This takes most of the time: the program looks for
      the best way to pack each of the many thousand small pieces of a song.

  It is only this slow once. The finished songs stay in your RyGT folder, and the game just plays them. If you
  run this again, only songs that are new or changed are converted.
""")


def main() -> int:
    ap = argparse.ArgumentParser(prog="gt4music", description="GT4's music in the menus and races of GT7")
    ap.add_argument("--rygt", help="your RyGT folder")
    ap.add_argument("--gt4", help="the folder of your decrypted GT4, or one with GT4's songs as FLAC or MP3 files")
    ap.add_argument("--songs", help="with --gt4: a folder with GT4's songs as FLAC or MP3 files, too")
    ap.add_argument("--remove", action="store_true", help="put GT7's own music back")
    args = ap.parse_args()
    print("=" * 72)
    print(f"  GT4 MUSIC CONVERTER  (v{__version__})")
    print("  Gran Turismo 4's music in the menus and races of Gran Turismo 7")
    print("=" * 72 + "\n")

    interactive = is_interactive()
    settings = Settings("gt4_music_converter.json")
    rygt = rygt_folder(settings, args.rygt, interactive)
    print(f"RyGT folder: {rygt}\n")
    settings.set(rygt_dir=str(rygt))
    exe = rygt / EXE_NAME
    data_dir = Path(__file__).parent / "data"
    mod = ExeMod(data_dir / "gt4_music_173.json", data_dir / "gt4_music_171.json")
    state = mod.state(exe)
    if state == "unsupported":
        mod.install(exe)  # says why not
    data = app_data(rygt)

    if args.remove or (state == "installed" and args.gt4 is None and convert_or_remove(interactive) == "remove"):
        mod.remove(exe)
        remove(data)
        print("Removed. GT7 plays its own music again.")
        return 0

    if interactive and args.gt4 is None:
        print("No PS2 copy? A folder with GT4's songs as FLAC or MP3 files works here, too. Songs you don't have stay GT7's.\n")
    folder, (gt4, songs, found) = gt4_folder(settings, args.gt4, interactive, _find,
                                             r"music of GT4 (music\us with the menus' and bgm\us with the races')")
    print(f"Found {found}.\n")
    if gt4:
        if args.songs is not None:
            songs = clean_path(args.songs)
            if songs and not look("", songs):
                raise RuntimeError(f"There are no songs of GT4 in {songs}")
        elif interactive and args.gt4 is None:
            songs = _ask_songs(gt4, settings.get("songs_dir"))
        elif args.gt4 is None:
            songs = settings.get("songs_dir")
        if songs:
            print(f"Together: {look(gt4, songs)}.\n")
        settings.set(songs_dir=songs)
    settings.set(gt4_dir=str(folder))
    keep_console_running()  # no more questions from here on

    _explain(bool(gt4), bool(songs))
    print("[1/2] Converting the songs ...")
    if unread := convert(data, gt4, songs):
        print(f"  [!] {len(unread)} could not be read. GT7's own music plays there.")
    print(f"[2/2] Adding them to {EXE_NAME} ...")
    mod.install(exe)
    print("\nDone! Start GT7 as usual. Where a song of GT4 was not found, GT7's own music plays.")
    print(f"The list of songs: {data / SONGS / 'found.txt'}")
    print("To put GT7's own music back, run this again and choose \"Remove it\".")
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
