"""The mod's own car pictures, made on the player's PC from the pictures in their GT7. None of them come with the mod.

- the used car dealer's photos of the cars with a racing livery (liveries.RARE_USED_CARS): GT7 has no used car photo of
  them, only a cut-out picture of the livery. It is put on the yard of GT7's own used car photos.
- the icons of the AI cars' own paints (ai_paints.py), from GT7's icon of the car in white.

GT7 reads the pictures from its files itself while the installer has it open (extractor.py, native/read_pictures.c), and
data/gt4pictures(.exe) makes ours (source: native/pictures). What it makes is kept in the cache folder.
"""

from __future__ import annotations

import base64
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import zlib

from . import ai_paints
from .dmsb import DmsbTable
from .liveries import NOT_IN_171, RARE_USED_CARS
from .paths import RygtPaths

DATA_DIR = Path(__file__).resolve().parent / "data"
# region -> {"photos": GT7's used car photos taken there, "recipe": which part of which of them shows the empty yard}, and
# "cars": the region of every car
YARDS = json.loads((DATA_DIR / "used_photo_yards.json").read_text(encoding="utf-8"))
REGIONS = ("jp", "eu", "us")  # in the order of native/pictures/main.cpp

LIVERIES = {style: f"/livery/style/10000000/{style}/thumb_2.img" for _, style, _ in RARE_USED_CARS}


def wanted(paths: RygtPaths) -> tuple[str, ...]:
    """The files GT7 is asked for. Only ones that this version has: it freezes on any other so early in its start."""
    return (*(p for style, p in LIVERIES.items() if paths.is_173 or style not in NOT_IN_171),
            *(p for r in REGIONS for p in YARDS[r]["photos"]), *(icon for icon, *_ in ai_paints.WHITE_ICONS.values()))


def _read_by_gt7(paths: RygtPaths) -> Path:
    return paths.shop_dir / "gt4_pictures.bin"


def _source(paths: RygtPaths, gt7_path: str) -> Path:
    return paths.pictures_dir / "gt7" / gt7_path.strip("/").replace("/", "_")


def bytes_read(paths: RygtPaths) -> int:
    try:
        return _read_by_gt7(paths).stat().st_size
    except OSError:
        return 0


def _split(d: bytes) -> list[bytes]:
    """The pictures that are there completely."""
    out, at = [], 0
    while at + 4 <= len(d):
        size = struct.unpack_from("<I", d, at)[0]
        if size == 0xFFFFFFFF or at + 4 + size > len(d):
            break
        out.append(d[at + 4:at + 4 + size])
        at += 4 + size
    return out


def all_read(paths: RygtPaths) -> bool:
    """Has GT7 written the last picture?"""
    try:
        return len(_split(_read_by_gt7(paths).read_bytes())) >= len(wanted(paths))
    except OSError:
        return False


def forget(paths: RygtPaths) -> None:
    _read_by_gt7(paths).unlink(missing_ok=True)


def collect(paths: RygtPaths) -> bool:
    """Take the file GT7 has written apart."""
    ok = all_read(paths)
    if ok:
        (paths.pictures_dir / "gt7").mkdir(parents=True, exist_ok=True)
        for path, data in zip(wanted(paths), _split(_read_by_gt7(paths).read_bytes())):
            _source(paths, path).write_bytes(data)  # empty: this version of GT7 doesn't have it
        (paths.pictures_dir / "gt7.json").write_text(json.dumps(wanted(paths)), encoding="utf-8")
    forget(paths)
    return ok


def have_sources(paths: RygtPaths) -> bool:
    try:
        return json.loads((paths.pictures_dir / "gt7.json").read_text(encoding="utf-8")) == list(wanted(paths))
    except (OSError, ValueError):
        return False


def _program() -> Path:
    program = DATA_DIR / ("gt4pictures.exe" if os.name == "nt" else "gt4pictures")
    if not program.is_file():
        raise OSError(f"{program.name} is missing")
    if os.name != "nt" and not os.access(program, os.X_OK):
        program.chmod(0o755)  # a zip does not keep that
    return program


def _linear(c: float) -> float:
    c /= 255
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _colours(paths: RygtPaths) -> dict[int, list[tuple[float, float, float, float]]]:
    """GT7's paints: (angle, red, green, blue), linear; more than one for a paint that changes with the angle."""
    d = paths.vanilla_dms_dir
    meta = next(t for t in json.loads((d / "_manifest.json").read_text(encoding="utf-8"))["tables"]
                if t and t["name"] == "PAINTCOLOR_SP.dmsb")
    table = DmsbTable.from_bytes(meta["name"], (d / meta["name"]).read_bytes(), meta["row_size"], meta["str_offsets"])
    out = {}
    for row in table.rows:
        at, *rgb = (struct.unpack_from("<20d", row, o) for o in (168, 328, 488, 648))
        if row[828] == 4 and rgb[0][0] > 0:
            n = sum(a >= 0 for a in at)
            out[struct.unpack_from("<i", row, 0)[0]] = list(zip(at[:n], *(c[:n] for c in rgb)))
        else:
            out[struct.unpack_from("<i", row, 0)[0]] = [(0.0, *(_linear(row[o]) for o in (812, 816, 820)))]
    return out


def make(paths: RygtPaths) -> tuple[dict[int, Path], dict[int, Path], str]:
    """Make all pictures: (photos, icons, what went wrong), the pictures by livery or style number.

    Where ours can't be made, GT7's own picture takes its place: GT7 tells a picture's format by its content."""
    photos: dict[int, Path] = {}
    icons: dict[int, Path] = {}
    if not have_sources(paths):
        return photos, icons, "GT7 has not handed out its pictures"
    folder = paths.pictures_dir

    def source(gt7_path: str) -> str:
        """Its name in the job, "" if this version of GT7 doesn't have it."""
        p = _source(paths, gt7_path)
        return p.relative_to(folder).as_posix() if p.exists() and p.stat().st_size else ""

    shutil.rmtree(folder / "made", ignore_errors=True)
    (folder / "made").mkdir(parents=True, exist_ok=True)
    region_of = {car: r for r in REGIONS for car in YARDS[r]["cars"]}
    photo_job, icon_job, wrong = [], [], ""
    for k, region in enumerate(REGIONS):
        yard = [source(p) for p in YARDS[region]["photos"]]
        cars = [(style, source(LIVERIES[style])) for car, style, _ in RARE_USED_CARS if region_of[car] == region]
        cars = [(style, picture) for style, picture in cars if picture]
        photos.update((style, folder / picture) for style, picture in cars)
        if not all(yard):
            wrong = "GT7 has not handed out all of its used car photos"
            continue
        recipe = folder / "made" / f"{region}.recipe"
        recipe.write_bytes(zlib.decompress(base64.b64decode(YARDS[region]["recipe"])))
        photo_job.append(f"ground {k} made/{recipe.name} {' '.join(yard)}")
        photo_job += [f"car {picture} {style} made/{style}.jpg" for style, picture in cars]
    paints = _colours(paths)
    for car, (icon, white, bare, painted) in ai_paints.WHITE_ICONS.items():
        stock = source(icon)
        ours = [(n, colour) for n, label, colour in ai_paints.style_numbers() if label == car]
        if not stock:
            wrong = "GT7 has not handed out its RX-8 icon"
            continue
        icons.update((n, folder / stock) for n, _ in ours)
        icon_job.append("base " + " ".join(f"{_linear(c):.6f}" for c in white) + f" {stock}")
        icon_job += [f"bare {' '.join(map(str, o))}" for o in bare] + [f"painted {' '.join(map(str, o))}" for o in painted]
        for n, colour in ours:
            ramp = [(0.0, *map(_linear, colour))] if isinstance(colour, tuple) else paints.get(colour)
            if ramp:
                icon_job.append(f"paint made/{n}.png " + " ".join(f"{v:.6f}" for step in ramp for v in step))
    for name, job in (("photos", photo_job), ("icons", icon_job)):
        (folder / "made" / f"{name}.txt").write_text("\n".join(job) + "\n", encoding="utf-8")
        try:
            run = subprocess.run([str(_program()), f"made/{name}.txt"], cwd=folder, capture_output=True, text=True,
                                 errors="replace", timeout=300)
            if run.returncode:
                wrong = run.stderr.strip() or f"gt4pictures stopped (code {run.returncode & 0xFFFFFFFF:#x})"
        except (OSError, subprocess.SubprocessError) as e:
            wrong = f"{e}. If your antivirus blocks gt4pictures, allow it there"
    for ready, suffix in ((photos, "jpg"), (icons, "png")):
        for n in ready:
            ours_now = folder / "made" / f"{n}.{suffix}"
            if ours_now.exists() and ours_now.stat().st_size:
                ready[n] = ours_now
    return photos, icons, wrong
