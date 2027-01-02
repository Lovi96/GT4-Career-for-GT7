"""Portable RyGT path resolution and local installer configuration."""

from __future__ import annotations

from dataclasses import dataclass
import json
import os
from pathlib import Path
from typing import Any

INSTALLER_ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = INSTALLER_ROOT / "gt4_config.json"
DEFAULT_TITLE_ID = "CUSA24769"
EXE_FILENAME = "Gran Turismo 7.exe"
SHOP_FILENAME = "shop_catalog_1710.json"


def _detect_title_id(root: Path) -> str:
    data_dir = root / "data"
    if data_dir.is_dir():
        for child in sorted(data_dir.iterdir()):
            if child.is_dir() and child.name.startswith("CUSA"):
                if (child / "gt7offline" / SHOP_FILENAME).exists() or (
                    child / "gt7offline" / f"{SHOP_FILENAME}.vanilla.bak"
                ).exists():
                    return child.name
        for child in sorted(data_dir.iterdir()):
            if child.is_dir() and child.name.startswith("CUSA"):
                return child.name
    for ini in sorted(root.glob("CUSA*.RyGT.ini")):
        return ini.name.split(".", 1)[0]
    return DEFAULT_TITLE_ID


@dataclass(frozen=True)
class RygtPaths:
    root: Path
    title_id: str

    @classmethod
    def from_root(cls, root: str | Path) -> "RygtPaths":
        p = Path(root).expanduser().resolve()
        return cls(root=p, title_id=_detect_title_id(p))

    @property
    def exe(self) -> Path:
        return self.root / EXE_FILENAME

    @property
    def is_173(self) -> bool:
        from .patch_exe import game_version

        return game_version(self.exe) == "1.73"

    @property
    def exe_bak(self) -> Path:
        return self.root / f"{EXE_FILENAME}.vanilla.bak"

    @property
    def shop_dir(self) -> Path:
        return self.root / "data" / self.title_id / "gt7offline"

    @property
    def shop_catalog(self) -> Path:
        return self.shop_dir / SHOP_FILENAME

    @property
    def shop_bak(self) -> Path:
        return self.shop_dir / f"{SHOP_FILENAME}.vanilla.bak"

    @property
    def weeks_dir(self) -> Path:
        return self.shop_dir / "gt4_weeks"

    @property
    def app_data_dir(self) -> Path:
        return self.root / "user" / "savedata" / self.title_id / "download0" / "APP_DATA"

    @property
    def dms_gpb(self) -> Path:
        return self.app_data_dir / "gt4_dmsdata.gpb"

    @property
    def gp_gpb(self) -> Path:
        return self.app_data_dir / "gt4_gp.gpb"

    @property
    def mystery_car_png(self) -> Path:
        """Question mark the Cafe book page shows for a hidden prize car (native/book_page_173.S)."""
        return self.app_data_dir / "gt4_mystery_car.png"

    @property
    def book_cups(self) -> tuple[Path, Path]:
        """The cup on menu books that are championships, in the Cafe's list and archive (native/book_jumps.c)."""
        return self.app_data_dir / "gt4_book_cup.png", self.app_data_dir / "gt4_book_cup_s.png"

    @property
    def used_photos(self) -> list[Path]:
        """The installed photos of the used dealer's cars with a racing livery (native/used_livery_picture_173.S)."""
        return sorted(self.app_data_dir.glob("gt4_used_*.jpg"))

    @property
    def save_bin(self) -> Path:
        folder = self.root / "user" / "savedata" / self.title_id / "_sd" / "gt7offline"
        old = folder / "gt7s173.bin"  # RyGT's name for the 1.73 save before 2026-12-23
        return old if old.exists() and not (folder / "gt7save.bin").exists() else folder / "gt7save.bin"

    @property
    def native_calendar_bin(self) -> Path:
        return self.shop_dir / "gt4_calendar.bin"

    @property
    def text_bin(self) -> Path:
        return self.shop_dir / "gt4_text.bin"

    @property
    def cache_dir(self) -> Path:
        if not self.is_173:
            return self.root / "gt4_career_cache_171"
        new = self.root / "gt4_career_cache"
        # test versions kept the same tables under this name; reuse them instead of reading them again
        old = self.root / "gt4_classic_cache_173"
        return old if old.exists() and not new.exists() else new

    @property
    def vanilla_dms_dir(self) -> Path:
        return self.cache_dir / "vanilla" / "dmsdata"

    @property
    def vanilla_gp_dir(self) -> Path:
        return self.cache_dir / "vanilla" / "gp"

    @property
    def pictures_dir(self) -> Path:
        """GT7's pictures that ours are made from, and ours (pictures.py)."""
        return self.cache_dir / "pictures"

    @property
    def calendar_state(self) -> Path:
        return self.cache_dir / "calendar_state.json"

    def has_vanilla_dms_cache(self) -> bool:
        m = self.vanilla_dms_dir / "_manifest.json"
        if not (m.exists() and (self.vanilla_dms_dir / "Quests.dmsb").exists()):
            return False
        try:
            # The game needs every table in the archive, so a cache with a failed table is redone.
            man = json.loads(m.read_text(encoding="utf-8"))
        except ValueError:
            return False
        # dump_format 2: 1.73 tables mapped from the game's registry and row sizes from headers.
        return man.get("err", 0) == 0 and (not self.is_173 or man.get("dump_format", 1) >= 2)

    def has_vanilla_gp_cache(self) -> bool:
        return (self.vanilla_gp_dir / "_manifest.json").exists() and (
            self.vanilla_gp_dir / "json"
        ).is_dir()

    def has_full_vanilla_cache(self) -> bool:
        return self.has_vanilla_dms_cache() and self.has_vanilla_gp_cache()


def validate_rygt_dir(path: str | Path) -> tuple[bool, str]:
    p = Path(path).expanduser()
    if not p.exists() or not p.is_dir():
        return False, f"Folder does not exist: {p}"
    paths = RygtPaths.from_root(p)
    if not paths.exe.exists():
        return False, f"'{EXE_FILENAME}' was not found inside {paths.root}"
    if not paths.shop_catalog.exists() and not paths.shop_bak.exists():
        return (
            False,
            f"'{SHOP_FILENAME}' was not found under {paths.shop_dir}.\n"
            "  GT7 creates this file itself, once it runs with RyGT's Offline mode profile:\n"
            "  1. Set GT7 up in RyGTLauncher with the Offline mode profile and press Play.\n"
            "  2. Close the game once it has started.\n"
            "  3. Come back here and enter your RyGT folder again.",
        )
    return True, "ok"


def load_config(config_path: Path = CONFIG_PATH) -> dict[str, Any]:
    if not config_path.exists():
        return {}
    try:
        data = json.loads(config_path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def save_config(
    rygt_dir: str | Path,
    *,
    wine_prefix: str | None = None,
    wine_cmd: str | None = None,
    campaign: str | None = None,
    skip_chores: bool | None = None,
    used_random: bool | None = None,
    used_seed: str | None = None,
    used_day1: bool | None = None,
    prize_random: bool | None = None,
    prize_seed: str | None = None,
    hide_prizes: bool | None = None,
    no_tickets: bool | None = None,
    config_path: Path = CONFIG_PATH,
) -> Path:
    cfg = load_config(config_path)
    cfg["rygt_dir"] = str(Path(rygt_dir).expanduser().resolve())
    if wine_prefix is not None:
        cfg["wine_prefix"] = wine_prefix
    if wine_cmd is not None:
        cfg["wine_cmd"] = wine_cmd
    if campaign is not None:
        cfg["campaign"] = campaign
    if skip_chores is not None:
        cfg["skip_chores"] = skip_chores
    if used_random is not None:
        cfg["used_random"] = used_random
        cfg["used_seed"] = used_seed if used_random else None
    if used_day1 is not None:
        cfg["used_day1"] = used_day1
    if prize_random is not None:
        cfg["prize_random"] = prize_random
        cfg["prize_seed"] = prize_seed if prize_random else None
    if hide_prizes is not None:
        cfg["hide_prizes"] = hide_prizes
    if no_tickets is not None:
        cfg["no_tickets"] = no_tickets
    config_path.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")
    return config_path


def detect_rygt_dir(explicit: str | Path | None = None) -> Path | None:
    """Locate a valid RyGT folder via explicit arg, env var, saved config, or nearby folders."""
    candidates: list[Path] = []
    if explicit:
        candidates.append(Path(explicit).expanduser())
    env_dir = os.environ.get("GT4_RYGT_DIR")
    if env_dir:
        candidates.append(Path(env_dir).expanduser())
    cfg = load_config()
    if cfg.get("rygt_dir"):
        candidates.append(Path(str(cfg["rygt_dir"])).expanduser())

    # Check working dir, installer dir, parent dir, and immediate siblings/children named *RyGT*
    for base in (Path.cwd(), INSTALLER_ROOT, INSTALLER_ROOT.parent):
        candidates.append(base)
        if base.is_dir():
            try:
                for child in sorted(base.iterdir()):
                    if child.is_dir() and "rygt" in child.name.lower():
                        candidates.append(child)
            except OSError:
                pass

    seen: set[Path] = set()
    for cand in candidates:
        try:
            resolved = cand.resolve()
        except OSError:
            continue
        if resolved in seen:
            continue
        seen.add(resolved)
        ok, _ = validate_rygt_dir(resolved)
        if ok:
            return resolved
    return None


def default_rygt_root() -> Path:
    """Best-effort RyGT path for module-level defaults without hardcoding any machine path."""
    found = detect_rygt_dir()
    if found is not None:
        return found
    return Path.cwd()
