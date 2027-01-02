"""Installer, status tool and uninstaller for GT4 Career for Gran Turismo 7."""

from __future__ import annotations

import argparse
import atexit
import os
from pathlib import Path
import shutil
import struct
import sys

from . import __version__, ai_paints, pictures
from ._zstd import ensure_zstd_available, zstd_backend
from .build_mod import build_and_write_bundle
from .extractor import dump_vanilla_tables, read_pictures
from .patch_exe import (
    REQUIREMENT,
    apply_exe_patch,
    ensure_exe_backup,
    exe_status,
    game_version,
    restore_exe,
)
from .paths import (
    CONFIG_PATH,
    EXE_FILENAME,
    RygtPaths,
    detect_rygt_dir,
    load_config,
    save_config,
    validate_rygt_dir,
)
from .shop import day_to_week, describe_week

GT4_CAL_MAGIC = 0x43345447  # "GT4C"
GT4_CAL_VER = 2
GT4_CAL_V1_STRUCT = struct.Struct("<8I")
GT4_CAL_V2_STRUCT = struct.Struct("<12I")

BANNER = f"""
========================================================================
   GT4 CAREER FOR GRAN TURISMO 7  (v{__version__})
   The Gran Turismo 4 career, rebuilt in GT7 under RyGT
========================================================================
"""


def _clean_user_path(raw: str) -> str:
    s = raw.strip()
    if len(s) >= 2 and s[0] == s[-1] and s[0] in ('"', "'"):
        s = s[1:-1]
    return s.strip()


def _prompt_rygt_dir(initial_hint: Path | None = None) -> Path:
    print("Where is your RyGT folder? (the folder containing 'Gran Turismo 7.exe')")
    if initial_hint is not None:
        print(f"Detected: {initial_hint}")
        ans = input("Press Enter to use this folder, or paste/drag-and-drop another path: ").strip()
        if not ans:
            return initial_hint
        cleaned = _clean_user_path(ans)
        ok, msg = validate_rygt_dir(cleaned)
        if ok:
            return Path(cleaned).expanduser().resolve()
        print(f"  [!] {msg}\n")

    while True:
        print("Tip: On Windows, you can drag and drop your RyGT folder straight onto this window.")
        raw = input("RyGT folder path (or 'q' to quit): ")
        if raw.strip().lower() in ("q", "quit", "exit"):
            raise SystemExit(0)
        cleaned = _clean_user_path(raw)
        if not cleaned:
            continue
        ok, msg = validate_rygt_dir(cleaned)
        if ok:
            return Path(cleaned).expanduser().resolve()
        print(f"  [!] {msg}\n")


def resolve_rygt_paths(
    explicit_dir: str | Path | None,
    *,
    interactive: bool = True,
    confirm_detected: bool = False,
) -> RygtPaths:
    if explicit_dir:
        cleaned = _clean_user_path(str(explicit_dir))
        ok, msg = validate_rygt_dir(cleaned)
        if not ok:
            raise RuntimeError(msg)
        return RygtPaths.from_root(cleaned)

    detected = detect_rygt_dir()
    if detected is not None:
        if interactive and confirm_detected:
            chosen = _prompt_rygt_dir(initial_hint=detected)
            return RygtPaths.from_root(chosen)
        return RygtPaths.from_root(detected)

    if not interactive:
        raise RuntimeError(
            "Could not locate your RyGT folder automatically.\n"
            "Pass --rygt \"C:\\path\\to\\RyGT\" (or run install interactively)."
        )
    chosen = _prompt_rygt_dir(initial_hint=None)
    return RygtPaths.from_root(chosen)


def _ensure_shop_backup(paths: RygtPaths) -> bool:
    if paths.shop_bak.exists():
        return False
    if not paths.shop_catalog.exists():
        raise RuntimeError(f"Missing {paths.shop_catalog}")
    shutil.copy2(paths.shop_catalog, paths.shop_bak)
    return True


def read_native_calendar(cal_path: Path) -> dict[str, int] | None:
    if not cal_path.exists():
        return None
    raw = cal_path.read_bytes()
    if len(raw) < GT4_CAL_V1_STRUCT.size:
        return None
    magic, ver, day, ev_cnt, ev_sum, garage, credits, ev_hash = GT4_CAL_V1_STRUCT.unpack_from(raw, 0)
    if magic != GT4_CAL_MAGIC or ver not in (1, GT4_CAL_VER) or day < 1:
        return None
    a_spec_total = last_aspec = last_bonus_pct = last_bonus_cr = 0
    if ver == GT4_CAL_VER and len(raw) >= GT4_CAL_V2_STRUCT.size:
        _, _, _, _, _, _, _, _, a_spec_total, last_aspec, last_bonus_pct, last_bonus_cr = (
            GT4_CAL_V2_STRUCT.unpack_from(raw, 0)
        )
    return {
        "version": ver,
        "game_day": day,
        "week": day_to_week(day),
        "prev_ev_count": ev_cnt,
        "prev_ev_state_sum": ev_sum,
        "prev_garage": garage,
        "prev_credits": credits,
        "prev_ev_hash": ev_hash,
        "a_spec_total": a_spec_total,
        "last_aspec": last_aspec,
        "last_bonus_pct": last_bonus_pct,
        "last_bonus_cr": last_bonus_cr,
    }


def write_native_calendar_day(cal_path: Path, game_day: int) -> dict[str, int]:
    game_day = max(1, int(game_day))
    cur = read_native_calendar(cal_path) or {
        "prev_ev_count": 0,
        "prev_ev_state_sum": 0,
        "prev_garage": 0,
        "prev_credits": 0,
        "prev_ev_hash": 0,
        "a_spec_total": 0,
        "last_aspec": 0,
        "last_bonus_pct": 0,
        "last_bonus_cr": 0,
    }
    blob = GT4_CAL_V2_STRUCT.pack(
        GT4_CAL_MAGIC,
        GT4_CAL_VER,
        game_day,
        cur["prev_ev_count"],
        cur["prev_ev_state_sum"],
        cur["prev_garage"],
        cur["prev_credits"],
        cur["prev_ev_hash"],
        cur["a_spec_total"],
        cur["last_aspec"],
        cur["last_bonus_pct"],
        cur["last_bonus_cr"],
    )
    cal_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = cal_path.with_suffix(".tmp")
    tmp.write_bytes(blob)
    tmp.replace(cal_path)
    return read_native_calendar(cal_path) or {"game_day": game_day, "week": day_to_week(game_day)}


def cmd_install(args: argparse.Namespace) -> int:
    print(BANNER)
    ensure_zstd_available()

    interactive = not args.non_interactive and sys.stdin.isatty()
    paths = resolve_rygt_paths(
        args.rygt,
        interactive=interactive,
        confirm_detected=(args.rygt is None and not CONFIG_PATH.exists()),
    )

    cfg = load_config()
    wine_prefix = args.wine_prefix or cfg.get("wine_prefix")
    wine_cmd = args.wine_cmd or cfg.get("wine_cmd")

    print(f"Target RyGT folder : {paths.root}")
    print(f"Detected Title ID  : {paths.title_id}")
    print(f"GT7 version        : {game_version(paths.exe) or 'unknown'}")
    print(f"Zstandard backend  : {zstd_backend()}\n")

    # Step 1: Verify executable compatibility
    st = exe_status(paths.exe)
    if st not in ("vanilla", "patched", "patched_older"):
        print(f"[ERROR] Unsupported '{EXE_FILENAME}' binary (state={st}).")
        print(f"        {REQUIREMENT}")
        print("        No files were modified.")
        return 1

    # Step 2: Create safe .vanilla.bak backups (never overwriting existing backups!)
    print("[1/4] Checking vanilla backups...")
    if st == "vanilla":
        created_exe_bak = ensure_exe_backup(paths.exe, paths.exe_bak)
        print(
            f"  EXE backup  : {'Created' if created_exe_bak else 'Already exists'} -> {paths.exe_bak.name}"
        )
    else:
        print(
            f"  EXE backup  : {'Already exists' if paths.exe_bak.exists() else 'Preserving existing install'}"
        )
    created_shop_bak = _ensure_shop_backup(paths)
    print(
        f"  Shop backup : {'Created' if created_shop_bak else 'Already exists'} -> {paths.shop_bak.name}"
    )

    campaign = _choose_campaign(args, cfg, interactive)
    skip_chores = False  # the GT4 career has no chore books
    prize_seed = _choose_prize_seed(args, cfg, interactive)
    hide_prizes = _choose_hide_prizes(args, cfg, interactive)
    no_tickets = _choose_no_tickets(args, cfg, interactive)
    used_seed = _choose_used_seed(args, cfg, interactive, prize_seed)
    used_day1 = used_seed is not None and _choose_used_day1(args, cfg, interactive)
    save_config(
        paths.root,
        wine_prefix=wine_prefix,
        wine_cmd=wine_cmd,
        campaign=campaign,
        skip_chores=skip_chores,
        used_random=used_seed is not None,
        used_seed=used_seed,
        used_day1=used_day1,
        prize_random=prize_seed is not None,
        prize_seed=prize_seed,
        hide_prizes=hide_prizes,
        no_tickets=no_tickets,
    )

    _keep_console_running()  # no more questions from here on

    # Step 3: Extract vanilla DMS + GP tables once (cached under the cache folder)
    print("\n[2/4] Preparing vanilla game tables...")
    if paths.has_full_vanilla_cache() and not args.redump:
        print(f"  Using cached vanilla tables in {paths.cache_dir.name}/vanilla/ (pass --redump to re-extract).")
        if not pictures.have_sources(paths) and not pictures.collect(paths):
            try:
                read_pictures(paths, timeout_sec=args.timeout, wine_prefix=wine_prefix, wine_cmd=wine_cmd)
            except Exception as e:  # the career works without them; build_and_write_bundle says what is missing
                print(f"  [!] GT7's car pictures could not be read: {e}")
    else:
        dump_vanilla_tables(
            paths,
            timeout_sec=args.timeout,
            wine_prefix=wine_prefix,
            wine_cmd=wine_cmd,
        )

    # Step 4: Build the career archives + all 100 weekly shop lots
    print("\n[3/4] Building the GT4 career & 100 weeks of dealerships...")
    day = args.day or 1
    res = build_and_write_bundle(
        paths,
        game_day=day,
        campaign=campaign,
        skip_chores=skip_chores,
        used_seed=used_seed,
        used_day1=used_day1,
        prize_seed=prize_seed,
        hide_prizes=hide_prizes,
        no_tickets=no_tickets,
    )
    dms_s = res["dms_stats"]
    gp_s = res["gp_stats"] or {}
    wk_s = res.get("weeks_info") or {}
    print(
        f"  Built gt4_dmsdata.gpb ({res['dms_size']:,} bytes) — "
        f"{dms_s.get('total_tables', 0)} tables"
    )
    print(
        f"  Built gt4_gp.gpb      ({res['gp_size']:,} bytes) — "
        f"{gp_s.get('total', 0)} race files"
    )
    print(
        f"  Built 100-Week Lots   ({wk_s.get('weeks', 100)} weekly lots in gt4_weeks/, "
        f"{wk_s.get('lcd_pool', 0)} Legend Cars)"
    )
    txt_s = res.get("text_stats") or {}
    if txt_s:
        print(
            f"  Built gt4_text.bin    ({txt_s.get('file_bytes', 0):,} bytes) — "
            f"{txt_s.get('text_entries', 0)} texts, "
            f"{txt_s.get('event_pp_entries', 0)} A-Spec targets"
        )

    # Step 5: Apply reversible EXE patches (GPB redirect + native in-game calendar & HUD hook)
    print("\n[4/4] Enabling the career in Gran Turismo 7.exe...")
    patch_res = apply_exe_patch(paths.exe, paths.exe_bak, no_tickets=no_tickets)
    print(f"  Executable status: {patch_res}")

    print("\n" + "=" * 72)
    print(f"  INSTALL COMPLETE! GT4 Career v{__version__} is ready.")
    print("=" * 72)
    print("  How to play:")
    print("    - Just launch 'Gran Turismo 7.exe' (or 'RyGTLauncher.exe') normally!")
    print("  Want a fresh Day-1 career? (recommended)")
    print("    - Back up and move this file before launching, for the 10,000 Cr start:")
    print(f"      {paths.save_bin}")
    print("  Want to go back to vanilla GT7?")
    print("    - Run 'uninstall.bat' (or './uninstall.sh') anytime.")
    print()
    if prize_seed is not None and used_seed == prize_seed:
        print(f"Seed used (prize cars + Used Car Dealer + Legend Cars): {prize_seed}")
        print()
    else:
        if prize_seed is not None:
            print(f"Prize car seed used: {prize_seed}")
        if used_seed is not None:
            print(f"Used Car Dealer + Legend Cars seed used: {used_seed}")
        if prize_seed is not None or used_seed is not None:
            print()
    print("Special thanks to Ric for providing a solid foundation to build upon!")
    return 0


def _choose_campaign(args: argparse.Namespace, cfg: dict, interactive: bool) -> str:
    # GT4 career fork: every hall is open from the first boot; licences gate the events.
    return "freeroam"
    prev = cfg.get("campaign", "menubook")
    if not interactive:
        return prev
    print("Campaign style:")
    print("  1) Menu Book driven - event folders open as you progress through the Cafe (default)")
    print("  2) Free roam        - everything opens when you take the first Cafe menu book;")
    print("                        gated only by licenses, menu books still pay out their rewards")
    default = "2" if prev == "freeroam" else "1"
    ans = input(f"Choose 1 or 2 [{default}]: ").strip() or default
    print()
    return "freeroam" if ans == "2" else "menubook"


def _choose_skip_chores(args: argparse.Namespace, cfg: dict, interactive: bool) -> bool:
    if args.skip_chores is not None:
        return args.skip_chores
    prev = bool(cfg.get("skip_chores"))
    if not interactive:
        return prev
    print("Skip chore menu books? (license try, car wash, photo, mission, GT wing, tuning tasks...)")
    print("  Their rewards move to the next menu book, so nothing is lost.")
    default = "y" if prev else "n"
    ans = (input(f"Skip chores? y/n [{default}]: ").strip().lower() or default)
    print()
    return ans.startswith("y")


def _read_key() -> str:
    """One key press without echo; "" for arrow and function keys."""
    try:
        import msvcrt
    except ImportError:  # Linux/macOS
        import select
        import termios
        import tty

        fd = sys.stdin.fileno()
        old = termios.tcgetattr(fd)
        try:
            tty.setcbreak(fd)
            raw = os.read(fd, 1)
            if raw == b"\x1b" and select.select([fd], [], [], 0.05)[0]:
                if os.read(fd, 1) in b"[O":  # the sequence ends with a letter or ~
                    while not b"@" <= os.read(fd, 1) <= b"~":
                        pass
                return ""
            if raw[:1] >= b"\xc0":  # the rest of a UTF-8 character
                raw += os.read(fd, 1 if raw < b"\xe0" else 2 if raw < b"\xf0" else 3)
            return raw.decode("utf-8", "ignore")
        finally:
            termios.tcsetattr(fd, termios.TCSANOW, old)
    ch = msvcrt.getwch()
    if ch in "\x00\xe0":
        msvcrt.getwch()
        return ""
    return ch


def _input_prefilled(prompt: str, text: str) -> str:
    """input() with `text` already typed in, ready to be edited or deleted."""
    if not text:
        return input(prompt)
    buf = list(text)
    print(prompt + text, end="", flush=True)
    while True:
        ch = _read_key()
        if ch in ("\r", "\n"):
            print()
            return "".join(buf)
        if ch == "\x03":  # Ctrl+C (Windows)
            print()
            raise KeyboardInterrupt
        if ch in ("\b", "\x7f", "\x1b"):  # Backspace; Esc clears the line
            n = min(len(buf), len(buf) if ch == "\x1b" else 1)
            del buf[len(buf) - n:]
            print("\b \b" * n, end="", flush=True)
        elif ch and ch.isprintable():
            buf.append(ch)
            print(ch, end="", flush=True)


def _ask_seed(last: str | None) -> str:
    """The last install's seed is filled in, so updating the mod doesn't change a running career."""
    if last:
        print("  Your last seed is filled in: press Enter to keep it, or delete it to type another.")
    print("  Leave it empty for a random seed.")
    seed = _input_prefilled("Seed: ", last or "").strip()
    print()
    return seed or _random_seed()


def _choose_prize_seed(args: argparse.Namespace, cfg: dict, interactive: bool) -> str | None:
    """None = the GT4 prize cars; otherwise the seed for random prize cars."""
    if args.prize_seed is not None:
        return args.prize_seed or _random_seed()
    if args.random_prizes is False:
        return None
    if args.random_prizes is True:
        return cfg.get("prize_seed") or _random_seed()
    prev_random = bool(cfg.get("prize_random"))
    if not interactive:
        return (cfg.get("prize_seed") or _random_seed()) if prev_random else None
    print("Randomize the prize cars?")
    print("  Every Cafe book and licence pays a random car from the whole car list, in a random colour,")
    print("  instead of its usual prize. No car is given twice. Some come tuned, with a racing livery.")
    default = "y" if prev_random else "n"
    ans = input(f"Randomize prize cars? y/n [{default}]: ").strip().lower() or default
    print()
    if not ans.startswith("y"):
        return None
    prev_seed = cfg.get("prize_seed")
    print("Seed (any text, e.g. your name). The same seed always gives the same prize cars,")
    print("  and the Used Car Dealer uses it too if you randomize it.")
    return _ask_seed(prev_seed)


def _choose_hide_prizes(args: argparse.Namespace, cfg: dict, interactive: bool) -> bool:
    if args.hide_prizes is not None:
        return args.hide_prizes
    prev = bool(cfg.get("hide_prizes"))
    if not interactive:
        return prev
    print("Hide the prize cars from the race and book descriptions? (no spoilers)")
    print("  You find out which car you won when the Cafe hands it over.")
    default = "y" if prev else "n"
    ans = input(f"Hide prize cars? y/n [{default}]: ").strip().lower() or default
    print()
    return ans.startswith("y")


def _choose_no_tickets(args: argparse.Namespace, cfg: dict, interactive: bool) -> bool:
    if args.roulette_tickets is not None:
        return not args.roulette_tickets
    prev = bool(cfg.get("no_tickets", True))
    if not interactive:
        return prev
    print("Turn off roulette tickets?")
    print("  The daily workout gives no ticket any more, and the Cafe's Extra Menus pay 10,000 Cr")
    print("  instead of theirs. Tickets you already have stay in your garage.")
    default = "y" if prev else "n"
    ans = input(f"Turn off roulette tickets? y/n [{default}]: ").strip().lower() or default
    print()
    return ans.startswith("y")


def _choose_used_seed(args: argparse.Namespace, cfg: dict, interactive: bool,
                      prize_seed: str | None = None) -> str | None:
    """None = standard used car rotation; otherwise the seed for a reproducible shuffle.

    With random prize cars the dealer reuses that seed instead of asking for another one."""
    if args.used_seed is not None:
        return args.used_seed or _random_seed()
    if args.random_used is False:
        return None
    if args.random_used is True:
        return prize_seed or cfg.get("used_seed") or _random_seed()
    prev_random = bool(cfg.get("used_random"))
    if not interactive:
        return (prize_seed or cfg.get("used_seed") or _random_seed()) if prev_random else None
    print("Randomize the Used Car Dealer?")
    print("  Every car still shows up as many times as in the standard rotation, but in different")
    print("  weeks and with different mileage, condition and colours. The Day-1 starter lot and the")
    print("  cars that are always on sale stay the same cars, only their colours change.")
    print("  The Legend Cars are randomized too: same cars and prices, in a different order and")
    print("  with different colours.")
    default = "y" if prev_random else "n"
    ans = input(f"Randomize? y/n [{default}]: ").strip().lower() or default
    print()
    if not ans.startswith("y"):
        return None
    if prize_seed is not None:
        return prize_seed
    prev_seed = cfg.get("used_seed")
    print("Seed for the randomized Used Car Dealer (any text, e.g. your name).")
    print("  The same seed always gives the same dealer.")
    return _ask_seed(prev_seed)


def _choose_used_day1(args: argparse.Namespace, cfg: dict, interactive: bool) -> bool:
    if args.random_day1 is not None:
        return args.random_day1
    prev = bool(cfg.get("used_day1"))
    if not interactive:
        return prev
    print("Also randomize the Day-1 used cars?")
    print("  Still 51 cars, 33 of them for 10,000 Cr or less, with every drivetrain, but which")
    print("  cars they are changes. The Beat, MR2 and Copen have no alternative and always stay.")
    print("  Every car still appears as many weeks.")
    default = "y" if prev else "n"
    ans = input(f"Randomize Day 1? y/n [{default}]: ").strip().lower() or default
    print()
    return ans.startswith("y")


def _random_seed() -> str:
    import secrets

    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    return "".join(secrets.choice(alphabet) for _ in range(8))


def cmd_rebuild(args: argparse.Namespace) -> int:
    ensure_zstd_available()
    paths = resolve_rygt_paths(args.rygt, interactive=False)
    if not paths.has_full_vanilla_cache():
        print("[ERROR] Vanilla cache not found yet. Run 'install' first.")
        return 1
    day = args.day or 1
    cfg = load_config()
    res = build_and_write_bundle(
        paths,
        game_day=day,
        campaign="freeroam",
        skip_chores=False,
        used_seed=cfg.get("used_seed") if cfg.get("used_random") else None,
        used_day1=bool(cfg.get("used_random") and cfg.get("used_day1")),
        prize_seed=cfg.get("prize_seed") if cfg.get("prize_random") else None,
        hide_prizes=bool(cfg.get("hide_prizes")),
        no_tickets=bool(cfg.get("no_tickets", True)),
    )
    print(
        f"Rebuilt gt4_dmsdata.gpb ({res['dms_size']:,} B), "
        f"gt4_gp.gpb ({res['gp_size']:,} B), and 100 weekly shop lots."
    )
    return 0


def cmd_uninstall(args: argparse.Namespace) -> int:
    print(BANNER)
    interactive = not args.non_interactive and sys.stdin.isatty()
    paths = resolve_rygt_paths(args.rygt, interactive=interactive, confirm_detected=False)

    print(f"Restoring vanilla GT7 in: {paths.root}\n")
    exe_res = restore_exe(paths.exe, paths.exe_bak)
    print(f"  [1/3] Gran Turismo 7.exe    : {exe_res} (status={exe_status(paths.exe)})")

    if paths.shop_bak.exists():
        shutil.copy2(paths.shop_bak, paths.shop_catalog)
        print("  [2/3] shop_catalog_1710.json: restored from .vanilla.bak")
    else:
        print("  [2/3] shop_catalog_1710.json: no .vanilla.bak found (left untouched)")

    removed = []
    for artifact in (paths.dms_gpb, paths.gp_gpb, paths.text_bin, paths.mystery_car_png, *paths.book_cups):
        if artifact.exists():
            artifact.unlink()
            removed.append(artifact.name)
    pictures.forget(paths)
    photos = paths.used_photos
    for photo in photos:
        photo.unlink()
    if photos:
        removed.append("gt4_used_*.jpg")
    if ai_paints.remove_styles(paths.app_data_dir):
        removed.append("livery/style/ (GT4 Career's paints)")
    if paths.weeks_dir.exists():
        shutil.rmtree(paths.weeks_dir)
        removed.append("gt4_weeks/")
    print(
        f"  [3/3] Mod files             : {'removed ' + ', '.join(removed) if removed else 'none present'}"
    )

    if args.purge_cache and paths.cache_dir.exists():
        shutil.rmtree(paths.cache_dir)
        print(f"        Removed cache folder  : {paths.cache_dir.name}/")

    print("\nDone! Your save file was left untouched.")
    print("Gran Turismo 7 is back to vanilla.\n")
    return 0


def _print_calendar_summary(paths: RygtPaths) -> None:
    cal = read_native_calendar(paths.native_calendar_bin)
    day = cal["game_day"] if cal else 1
    week = day_to_week(day)
    diw = ((day - 1) % 7) + 1
    cfg = load_config()
    info = describe_week(
        week,
        is_173=paths.is_173,
        seed=cfg.get("used_seed") if cfg.get("used_random") else None,
        day1=bool(cfg.get("used_random") and cfg.get("used_day1")),
    )
    print("=== Native In-Game GT4 Calendar ===")
    print(
        f"Calendar   : Day {day} | Week {week}/100 (Day {diw}/7 of week; next rotation in {8 - diw}d)"
    )
    if cal:
        aspec = cal.get("a_spec_total", 0)
        last_a = cal.get("last_aspec", 0)
        last_b = cal.get("last_bonus_pct", 0)
        extra = f" (last race: +{last_a} pts, +{last_b}% Underdog Cr)" if last_a else ""
        print(f"A-Spec Pts : {aspec:,} pts{extra}")
    print(
        f"State file : {paths.native_calendar_bin} "
        f"({'active' if cal else 'will initialize on first launch'})"
    )
    if info.get("special_event"):
        print(f"Milestone  : *** {info['special_event']} ***")
    if info.get("rare_drops"):
        print("Rare Drops : " + ", ".join(c["name"] for c in info["rare_drops"]))
    if info.get("low_mileage_gems"):
        print("10 km Gems : " + ", ".join(f"{c['name']} ({c['price']:,} Cr)" for c in info["low_mileage_gems"]))


def cmd_status(args: argparse.Namespace) -> int:
    paths = resolve_rygt_paths(args.rygt, interactive=False)
    wk_count = len(list(paths.weeks_dir.glob("w*.json"))) if paths.weeks_dir.exists() else 0
    print(f"RyGT Folder       : {paths.root}")
    print(f"Title ID          : {paths.title_id}")
    print(f"EXE Status        : {exe_status(paths.exe)} (backup={'yes' if paths.exe_bak.exists() else 'no'})")
    print(f"Shop Backup       : {'yes' if paths.shop_bak.exists() else 'no'}")
    print(f"Weekly Lots       : {wk_count}/100 in {paths.weeks_dir.name}/")
    print(
        f"gt4_dmsdata.gpb   : "
        f"{f'{paths.dms_gpb.stat().st_size:,} bytes' if paths.dms_gpb.exists() else 'not installed'}"
    )
    print(
        f"gt4_gp.gpb        : "
        f"{f'{paths.gp_gpb.stat().st_size:,} bytes' if paths.gp_gpb.exists() else 'not installed'}"
    )
    print(
        f"gt4_text.bin      : "
        f"{f'{paths.text_bin.stat().st_size:,} bytes' if paths.text_bin.exists() else 'not installed'}"
    )
    print(
        f"Vanilla Cache     : "
        f"{'ready' if paths.has_full_vanilla_cache() else 'not extracted yet'}"
    )
    print()
    _print_calendar_summary(paths)
    return 0


def cmd_calendar(args: argparse.Namespace) -> int:
    paths = resolve_rygt_paths(args.rygt, interactive=False)
    if args.set_week is not None:
        w = ((args.set_week - 1) % 100) + 1
        d = (w - 1) * 7 + 1
        write_native_calendar_day(paths.native_calendar_bin, d)
        print(f"Updated native calendar -> Week {w} (Day {d}).")
    elif args.set_day is not None:
        d = max(1, int(args.set_day))
        write_native_calendar_day(paths.native_calendar_bin, d)
        print(f"Updated native calendar -> Day {d} (Week {day_to_week(d)}).")
    _print_calendar_summary(paths)
    return 0


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="gt4gt7",
        description=f"GT4 Career for Gran Turismo 7 v{__version__} installer",
    )
    sub = ap.add_subparsers(dest="command", required=True)

    p_inst = sub.add_parser("install", help="Install GT4 Career into your RyGT folder")
    p_inst.add_argument("--rygt", type=str, default=None, help="Path to your RyGT folder")
    p_inst.add_argument("--day", type=int, default=None, help="Initial fallback shop day (default: 1)")
    p_inst.add_argument("--redump", action="store_true", help="Force re-extracting vanilla tables from GT7")
    p_inst.add_argument("--timeout", type=float, default=120.0, help="Extraction timeout in seconds (default: 120)")
    p_inst.add_argument("--non-interactive", action="store_true", help="Never prompt on stdin")
    p_inst.add_argument("--wine-prefix", type=str, default=None, help="(Linux) Custom WINEPREFIX")
    p_inst.add_argument("--wine-cmd", type=str, default=None, help="(Linux) Custom wine binary")
    p_inst.add_argument("--campaign", choices=("menubook", "freeroam"), default=None,
                        help="Menu Book driven progression or every folder open from the start")
    p_inst.add_argument("--skip-chores", action=argparse.BooleanOptionalAction, default=None,
                        help="(free roam) Skip task menu books; their rewards move to the next book")
    p_inst.add_argument("--random-prizes", action=argparse.BooleanOptionalAction, default=None,
                        help="Random prize cars from the whole car list (no duplicates)")
    p_inst.add_argument("--prize-seed", type=str, default=None,
                        help="Seed for --random-prizes (also used by --random-used; empty = random)")
    p_inst.add_argument("--hide-prizes", action=argparse.BooleanOptionalAction, default=None,
                        help="Keep prize cars out of race and book descriptions")
    p_inst.add_argument("--roulette-tickets", action=argparse.BooleanOptionalAction, default=None,
                        help="Keep GT7's roulette tickets, or --no-roulette-tickets to turn them off (default)")
    p_inst.add_argument("--random-used", action=argparse.BooleanOptionalAction, default=None,
                        help="Randomize the Used Car Dealer (weeks, mileage, condition, colours) and the Legend Cars (order, colours)")
    p_inst.add_argument("--used-seed", type=str, default=None,
                        help="Seed for --random-used (same seed = same dealer; empty = random)")
    p_inst.add_argument("--random-day1", action=argparse.BooleanOptionalAction, default=None,
                        help="With --random-used: also swap the Day-1 cars for same-tier ones")
    p_inst.set_defaults(func=cmd_install)

    p_reb = sub.add_parser("rebuild", help="Fast offline rebuild of mod archives from cached vanilla tables")
    p_reb.add_argument("--rygt", type=str, default=None, help="Path to your RyGT folder")
    p_reb.add_argument("--day", type=int, default=None, help="Fallback shop day")
    p_reb.set_defaults(func=cmd_rebuild)

    p_un = sub.add_parser("uninstall", help="Restore vanilla Gran Turismo 7.exe and shop catalog")
    p_un.add_argument("--rygt", type=str, default=None, help="Path to your RyGT folder")
    p_un.add_argument("--purge-cache", action="store_true", help="Also delete the table cache folder")
    p_un.add_argument("--non-interactive", action="store_true", help="Never prompt on stdin")
    p_un.set_defaults(func=cmd_uninstall)

    p_st = sub.add_parser("status", help="Show the install state, calendar and A-Spec points")
    p_st.add_argument("--rygt", type=str, default=None, help="Path to your RyGT folder")
    p_st.set_defaults(func=cmd_status)

    p_cal = sub.add_parser("calendar", help="Inspect or set the native in-game GT4 calendar day/week")
    p_cal.add_argument("--rygt", type=str, default=None, help="Path to your RyGT folder")
    p_cal.add_argument("--set-week", type=int, default=None, help="Jump native calendar to Week W (1..100)")
    p_cal.add_argument("--set-day", type=int, default=None, help="Jump native calendar to Day D (>= 1)")
    p_cal.set_defaults(func=cmd_calendar)

    return ap


def _keep_console_running() -> None:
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


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except KeyboardInterrupt:
        print("\nCancelled.")
        return 130
    except Exception as exc:
        print(f"\n[ERROR] {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
