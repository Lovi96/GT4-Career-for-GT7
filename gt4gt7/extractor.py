"""Single-launch cross-platform vanilla table extractor (DMS + GP in one boot).

Launches the user's own vanilla Gran Turismo 7.exe briefly (~15-30s), reads the
unpacked DMSCache (.dmsb tables) and /game_parameter/gp.gpb (.zgp race files)
from process memory, writes them to <rygt_dir>/gt4_career_cache/vanilla/,
terminates GT7 cleanly, and restores the temporary preload hook.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import time
from typing import Any

from ._proc_mem import ProcessMemoryReader, read_pe_elf0_info
from ._zstd import decompress as zstd_decompress, ensure_zstd_available
from . import pictures
from .patch_exe import (
    REQUIREMENT,
    ensure_exe_backup,
    exe_status,
    restore_exe,
    temporary_gp_preload_hook,
)
from .paths import RygtPaths

DATA_DIR = Path(__file__).resolve().parent / "data"
SCHEMA_PATH = DATA_DIR / "dms_schema_171.json"
QUESTS_BSS_VA = 0x6DB0C30
GP_HOLDER_BSS_VA = 0x6357840
DMS_HASH = "1e683cc48de38d7cea055f5801c54a505170ff28607b3cf81cd24e29b5254ea0"


def _use_173() -> None:
    """Switch the module to GT7 1.73 table addresses (data/gt4_native_hook_173.json)."""
    global SCHEMA_PATH, QUESTS_BSS_VA, GP_HOLDER_BSS_VA, DMS_HASH
    from .patch_exe import data

    j = data("1.73")
    SCHEMA_PATH = DATA_DIR / "dms_schema_173.json"
    QUESTS_BSS_VA = j["quests_bss_va"]
    GP_HOLDER_BSS_VA = j["gp_holder_bss_va"]
    DMS_HASH = j["dms_hash"]


def _infer_str_offsets(rows_blob: bytes, rows: int, row_size: int, sptr: int) -> list[int]:
    """String fields of a table not in the schema: 8-aligned u64s that point into the string pool in every row."""
    if not sptr or not rows:
        return []
    out = []
    for off in range(0, row_size - 7, 8):
        if all(
            sptr <= struct.unpack_from("<Q", rows_blob, r * row_size + off)[0] < sptr + 64 * 1024 * 1024
            for r in range(rows)
        ):
            out.append(off)
    return out


def _detect_linux_wine_env(wine_prefix: str | None = None) -> dict[str, str]:
    env = os.environ.copy()
    if wine_prefix:
        env["WINEPREFIX"] = str(Path(wine_prefix).expanduser())
    elif "WINEPREFIX" not in env:
        default_pfx = Path.home() / ".local" / "share" / "wine-rygt"
        if default_pfx.is_dir():
            env["WINEPREFIX"] = str(default_pfx)
    env.setdefault("WINEDEBUG", "-all")
    env.setdefault("RYGT_DEFER_UNMAP", "0")
    env.setdefault("RYGT_BATCHMAP_MERGE", "0")
    return env


def launch_gt7_process(
    paths: RygtPaths,
    *,
    wine_prefix: str | None = None,
    wine_cmd: str | None = None,
    quiet: bool = True,
) -> tuple[subprocess.Popen[bytes], dict[str, str]]:
    """Launch Gran Turismo 7.exe natively on Windows, or via Wine on Linux."""
    stdout = subprocess.DEVNULL if quiet else None
    stderr = subprocess.DEVNULL if quiet else None

    if os.name == "nt":
        env = os.environ.copy()
        proc = subprocess.Popen(
            [str(paths.exe)],
            cwd=str(paths.root),
            env=env,
            stdout=stdout,
            stderr=stderr,
        )
        return proc, env

    env = _detect_linux_wine_env(wine_prefix)
    wine = wine_cmd or shutil.which("wine") or "wine"
    proc = subprocess.Popen(
        [wine, paths.exe.name],
        cwd=str(paths.root),
        env=env,
        stdout=stdout,
        stderr=stderr,
    )
    return proc, env


def terminate_gt7_process(proc: subprocess.Popen[bytes], env: dict[str, str]) -> None:
    """Terminate GT7 cleanly and wait until the OS releases the executable file lock."""
    if proc.poll() is None:
        try:
            proc.terminate()
            proc.wait(timeout=6)
        except Exception:
            try:
                proc.kill()
                proc.wait(timeout=6)
            except Exception:
                pass
    if os.name != "nt":
        wineserver = shutil.which("wineserver")
        if wineserver:
            subprocess.run(
                [wineserver, "-k"],
                env=env,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
    else:
        # Give Windows a brief moment to release the mapped PE image lock
        time.sleep(0.6)


def _dump_dms_part(
    mem: ProcessMemoryReader,
    exe_base: int,
    elf0_va: int,
    table: dict[str, Any],
    part_idx: int,
    out_dir: Path,
) -> dict[str, Any] | None:
    bss_va = table.get("bss_va")
    if not bss_va:
        return None
    vec_addr = exe_base + elf0_va + bss_va + part_idx * 32
    vec_hdr = mem.read(vec_addr, 32)
    if not vec_hdr or len(vec_hdr) < 24:
        return None
    _, begin, end, _ = struct.unpack("<4Q", vec_hdr)
    if begin == 0 or end <= begin or (end - begin) % 16 != 0:
        return {"name": table["names"][part_idx], "status": "empty", "rows": 0}
    count = (end - begin) // 16
    if count > 500_000:
        return {"name": table["names"][part_idx], "status": f"bad_count_{count}"}

    idx_bytes = mem.read(begin, count * 16)
    if not idx_bytes or len(idx_bytes) != count * 16:
        return {"name": table["names"][part_idx], "status": "idx_read_fail"}

    # Index entries are 16 bytes: (key, row pointer) for every table seen so far, but try the
    # other half too in case a table stores them the other way round.
    row_ptrs: list[int] = []
    for field_off in (8, 0):
        ptrs = sorted({struct.unpack_from("<Q", idx_bytes, i * 16 + field_off)[0] for i in range(count)})
        if ptrs and ptrs[0] > 0x100000:
            row_ptrs = ptrs
            break
    if not row_ptrs:
        # Not a (key, row) index: the schema points at the wrong vector.
        return {"name": table["names"][part_idx], "status": "bad_index", "rows": count,
                "vec": [begin, end]}
    rows_ptr = row_ptrs[0]
    row_size = table.get("row_size")

    base = None
    hdr = None
    # Header: "dmsb", u32 version 1, u32 rows, u32, u64 rows_ptr (= header + 0x30 in every table
    # seen), u64 strings_ptr. The lowest indexed row is usually row 0, but need not be, so search
    # back for the header whose rows contain it.
    for look in (0x1000, 0x10000, 0x100000):
        back = mem.read(rows_ptr - look, look + 0x20)
        if not back or len(back) != look + 0x20:
            break  # unreadable further back
        pos = look
        while base is None:
            pos = back.rfind(b"dmsb\x01\x00\x00\x00", 0, pos + 8)
            if pos < 0:
                break
            h_u0, h_ver, h_rows, h_u3, h_rptr, h_sptr = struct.unpack_from("<IIIIQQ", back, pos)
            cand = rows_ptr - look + pos
            if h_rptr in (cand + 0x30, cand + 0x20) and h_rptr <= rows_ptr:
                base = cand
                hdr = (h_u0, h_ver, h_rows, h_u3, h_rptr, h_sptr)
            pos -= 1
        if base is not None:
            break
    if base is not None:
        # The header is the truth: the string pool starts right after the rows. A game update can
        # grow a row (1.73 added 8 bytes to the Brands tables and StyleList), and then the old
        # string offsets are wrong too, so they are inferred again from the rows.
        h_rows, h_rptr, h_sptr = hdr[2], hdr[4], hdr[5]
        hdr_size = None
        if h_sptr and h_rows and (h_sptr - h_rptr) % h_rows == 0:
            hdr_size = (h_sptr - h_rptr) // h_rows
        elif len(row_ptrs) >= 2:
            gap = min(b - a for a, b in zip(row_ptrs, row_ptrs[1:]))
            if row_size is None or gap < row_size:
                hdr_size = gap
        if hdr_size and hdr_size != row_size and (row_size is None or hdr_size % 8 == 0):
            if row_size is not None:
                table = {**table, "str_offsets": None}
            row_size = hdr_size
    if base is not None and row_size is None:
        return {"name": table["names"][part_idx], "status": "unknown_row_size", "rows": count}

    if base is None or hdr is None:
        near = mem.read(rows_ptr - 0x40, 0x80) or b""
        return {"name": table["names"][part_idx], "status": "hdr_not_found", "rows": count,
                "idx_head": idx_bytes[:64].hex(), "rows_ptr": hex(rows_ptr), "near": near.hex()}

    return _dump_from_header(mem, base, hdr, row_size, table, part_idx, out_dir)


def _dump_from_header(
    mem: ProcessMemoryReader,
    base: int,
    hdr: tuple[int, int, int, int, int, int],
    row_size: int,
    table: dict[str, Any],
    part_idx: int,
    out_dir: Path,
) -> dict[str, Any]:
    h_u0, h_ver, h_rows, h_u3, h_rptr, h_sptr = hdr
    rows_off = h_rptr - base
    rows_end = h_rptr + h_rows * row_size
    buf_end = rows_end

    rows_blob = mem.read(h_rptr, h_rows * row_size)
    if not rows_blob or len(rows_blob) != h_rows * row_size:
        return {"name": table["names"][part_idx], "status": "rows_read_fail", "rows": h_rows}
    str_offsets: list[int] = table.get("str_offsets")
    if str_offsets is None:
        str_offsets = _infer_str_offsets(rows_blob, h_rows, row_size, h_sptr)

    if h_sptr != 0:
        if h_sptr > buf_end:
            buf_end = h_sptr
        max_str_end = h_sptr + 1
        seen_sptrs: set[int] = set()
        for r in range(h_rows):
            row_base = r * row_size
            for soff in str_offsets:
                if soff + 8 > row_size:
                    continue
                sp = struct.unpack_from("<Q", rows_blob, row_base + soff)[0]
                if sp < h_sptr or sp > h_sptr + 64 * 1024 * 1024:
                    continue
                if sp in seen_sptrs:
                    continue
                seen_sptrs.add(sp)
                sb = mem.read_cstr_bytes(sp)
                if sb is not None:
                    end_p = sp + len(sb) + 1
                    if end_p > max_str_end:
                        max_str_end = end_p
        if max_str_end > buf_end:
            buf_end = max_str_end

    total_size = buf_end - base
    raw = mem.read(base, total_size)
    if not raw or len(raw) != total_size:
        return {"name": table["names"][part_idx], "status": "full_read_fail", "size": total_size}

    # Un-relocate live memory pointers back to disk-relative offsets
    out = bytearray(raw)
    struct.pack_into("<Q", out, 0x10, h_rptr - base)
    if h_sptr != 0:
        struct.pack_into("<Q", out, 0x18, h_sptr - base)
        for r in range(h_rows):
            row_base = rows_off + r * row_size
            for soff in str_offsets:
                if soff + 8 > row_size:
                    continue
                sp = struct.unpack_from("<Q", out, row_base + soff)[0]
                if sp >= h_sptr:
                    struct.pack_into("<Q", out, row_base + soff, sp - h_sptr)

    name = table["names"][part_idx]
    (out_dir / name).write_bytes(out)
    return {
        "name": name,
        "tid": table["tid"],
        "status": "ok",
        "hdr_u0": h_u0,
        "version": h_ver,
        "rows": h_rows,
        "row_size": row_size,
        "str_offsets": str_offsets,
        "rows_off": rows_off,
        "strpool_off": (h_sptr - base) if h_sptr else 0,
        "size": total_size,
        "base": base,
    }


def _check_gp_ready(mem: ProcessMemoryReader, exe_base: int, elf0_va: int) -> int | None:
    ptr_bytes = mem.read(exe_base + elf0_va + GP_HOLDER_BSS_VA, 8)
    if not ptr_bytes or len(ptr_bytes) < 8:
        return None
    holder = struct.unpack("<Q", ptr_bytes)[0]
    if holder < 0x10000:
        return None
    hbytes = mem.read(holder, 0x30)
    if not hbytes or len(hbytes) < 0x28:
        return None
    gpb_obj, _, _, loaded, _use_gpb = struct.unpack_from("<QQQBB", hbytes, 0)
    if not loaded or gpb_obj < 0x10000:
        return None
    gpb_ptr_b = mem.read(gpb_obj, 8)
    if not gpb_ptr_b or len(gpb_ptr_b) < 8:
        return None
    gpb_addr = struct.unpack("<Q", gpb_ptr_b)[0]
    if gpb_addr < 0x10000:
        return None
    hdr = mem.read(gpb_addr, 32)
    if not hdr or hdr[:4] != b"4bpg":
        return None
    return gpb_addr


def _dump_gp_archive(mem: ProcessMemoryReader, gpb_addr: int, out_dir: Path) -> tuple[int, int]:
    hdr = mem.read(gpb_addr, 32)
    if not hdr or hdr[:4] != b"4bpg":
        raise RuntimeError("GPB4 header vanished before dump completed")
    _magic, _flags, base_addr, count = struct.unpack_from("<4sIQI", hdr, 0)
    if not (1 <= count <= 50_000):
        raise RuntimeError(f"Unexpected gp.gpb entry count: {count}")

    table = mem.read(gpb_addr + 32, count * 32)
    if not table or len(table) < count * 32:
        raise RuntimeError("Failed reading gp.gpb entry table from memory")

    out_dir.mkdir(parents=True, exist_ok=True)
    raw_dir = out_dir / "_zgp"
    raw_dir.mkdir(exist_ok=True)
    json_dir = out_dir / "json"
    json_dir.mkdir(exist_ok=True)

    manifest: list[dict[str, Any]] = []
    ok_raw = 0
    ok_json = 0
    for i in range(count):
        n_ptr, d_ptr, _, d_size = struct.unpack_from("<4Q", table, i * 32)
        name_addr = n_ptr if base_addr == gpb_addr else gpb_addr + n_ptr
        data_addr = d_ptr if base_addr == gpb_addr else gpb_addr + d_ptr
        name = mem.read_cstr(name_addr)
        if not name or d_size == 0 or d_size > 16 * 1024 * 1024:
            continue
        blob = mem.read(data_addr, d_size)
        if not blob or len(blob) != d_size:
            continue

        stem = Path(name).stem
        (raw_dir / f"{stem}.zgp").write_bytes(blob)
        ok_raw += 1

        decoded: bytes | None = None
        if blob[:4] == b"\x28\xb5\x2f\xfd":
            try:
                decoded = zstd_decompress(blob)
            except Exception:
                decoded = None
        elif blob[:1] in (b"{", b"["):
            decoded = blob

        if decoded is not None:
            (json_dir / f"{stem}.json").write_bytes(decoded)
            ok_json += 1

        manifest.append(
            {
                "key": name,
                "stem": stem,
                "zgp_size": d_size,
                "json_size": len(decoded) if decoded else 0,
            }
        )

    (out_dir / "_manifest.json").write_text(
        json.dumps(
            {
                "gpb_addr": hex(gpb_addr),
                "count": count,
                "ok_raw": ok_raw,
                "ok_json": ok_json,
                "entries": manifest,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    return ok_raw, ok_json


def _to_vanilla(paths: RygtPaths) -> None:
    """Nothing is read from a GT7 that the mod has changed."""
    st = exe_status(paths.exe)
    if st in ("patched", "patched_older"):
        print("  Existing career mod detected; temporarily switching to vanilla for clean extraction...")
        restore_exe(paths.exe, paths.exe_bak)
    elif st == "vanilla":
        ensure_exe_backup(paths.exe, paths.exe_bak)
    else:
        raise RuntimeError(
            f"Unsupported Gran Turismo 7.exe binary (state={st}).\n{REQUIREMENT}"
        )


def _wait_for_pictures(paths: RygtPaths, proc: subprocess.Popen[bytes], timeout_sec: float) -> bool:
    t0 = last_log = grew = time.monotonic()
    size = pictures.bytes_read(paths)
    while not pictures.all_read(paths):
        now = time.monotonic()
        if pictures.bytes_read(paths) != size:
            size, grew = pictures.bytes_read(paths), now
        if proc.poll() is not None or now - t0 >= timeout_sec or (size and now - grew >= 20):  # it froze on a picture
            return False
        if now - last_log >= 10.0:
            last_log = now
            print(f"  [t={now - t0:4.1f}s] Waiting for GT7's car pictures...", flush=True)
        time.sleep(0.4)
    return True


def read_pictures(
    paths: RygtPaths,
    *,
    timeout_sec: float = 120.0,
    wine_prefix: str | None = None,
    wine_cmd: str | None = None,
) -> bool:
    """Start GT7 briefly and let it read the pictures of pictures.wanted (dump_vanilla_tables does the same on the way)."""
    _to_vanilla(paths)
    print("  Starting GT7 briefly to read its pictures of the cars. The mod makes its own ones from them...")
    print("  (A GT7 window may flash briefly — please let it close automatically!)")
    pictures.forget(paths)
    with temporary_gp_preload_hook(paths.exe, pictures.wanted(paths)):
        proc, env = launch_gt7_process(paths, wine_prefix=wine_prefix, wine_cmd=wine_cmd, quiet=True)
        try:
            ok = _wait_for_pictures(paths, proc, timeout_sec)
        finally:
            terminate_gt7_process(proc, env)
    return ok and pictures.collect(paths)


def dump_vanilla_tables(
    paths: RygtPaths,
    *,
    timeout_sec: float = 120.0,
    wine_prefix: str | None = None,
    wine_cmd: str | None = None,
) -> dict[str, int]:
    """Extract all 311 vanilla .dmsb tables and 1,352 race .zgp/.json files in ONE boot."""
    ensure_zstd_available()
    if paths.is_173:
        _use_173()
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    tables = schema["tables"]

    _to_vanilla(paths)
    pictures.forget(paths)

    _raw_base, elf0_va = read_pe_elf0_info(paths.exe)
    paths.vanilla_dms_dir.mkdir(parents=True, exist_ok=True)
    paths.vanilla_gp_dir.mkdir(parents=True, exist_ok=True)

    print("  Starting GT7 briefly (~15-30 seconds) to extract your game's vanilla tables...")
    print("  (A GT7 window may flash briefly — please let it close automatically!)")

    with temporary_gp_preload_hook(paths.exe, pictures.wanted(paths)):
        proc, env = launch_gt7_process(
            paths, wine_prefix=wine_prefix, wine_cmd=wine_cmd, quiet=True
        )
        try:
            with ProcessMemoryReader(proc.pid) as mem:
                exe_base: int | None = None
                dms_ready = False
                gp_addr: int | None = None
                t0 = time.monotonic()
                last_log = 0.0

                while time.monotonic() - t0 < timeout_sec:
                    if proc.poll() is not None:
                        raise RuntimeError(
                            f"Gran Turismo 7 exited unexpectedly during table extraction (exit code {proc.returncode})."
                        )
                    if exe_base is None:
                        exe_base = mem.find_module_base(paths.exe.name)
                    if exe_base is not None:
                        if not dms_ready:
                            vec = mem.read(exe_base + elf0_va + QUESTS_BSS_VA, 32)
                            if vec and len(vec) >= 24:
                                _, b, e, _ = struct.unpack("<4Q", vec)
                                if b != 0 and e > b:
                                    dms_ready = True
                                    print(
                                        f"  [t={time.monotonic() - t0:4.1f}s] Game database loaded in memory...",
                                        flush=True,
                                    )
                        if gp_addr is None:
                            gp_addr = _check_gp_ready(mem, exe_base, elf0_va)
                            if gp_addr is not None:
                                print(
                                    f"  [t={time.monotonic() - t0:4.1f}s] Race parameter archive loaded in memory...",
                                    flush=True,
                                )
                        if dms_ready and gp_addr is not None:
                            time.sleep(2.0)  # Let remaining DMS tables finish settling
                            break

                    elapsed = time.monotonic() - t0
                    if elapsed - last_log >= 10.0:
                        last_log = elapsed
                        print(f"  [t={elapsed:4.1f}s] Waiting for GT7 startup...", flush=True)
                    time.sleep(0.4)

                if exe_base is None or not dms_ready or gp_addr is None:
                    raise TimeoutError(
                        f"Timed out after {timeout_sec:.0f}s waiting for GT7 to load its tables "
                        f"(exe_base={'ok' if exe_base else 'none'}, dms={dms_ready}, gp={gp_addr is not None}).\n"
                        "Tip: Launch GT7 normally once so initial shaders compile, close it, then re-run install."
                    )

                # Dump all DMSB tables
                results: list[dict[str, Any] | None] = []
                ok_dms = 0
                empty_dms = 0
                err_dms = 0
                for t in tables:
                    for k in range(len(t["names"])):
                        res = _dump_dms_part(mem, exe_base, elf0_va, t, k, paths.vanilla_dms_dir)
                        results.append(res)
                        if res and res.get("status") == "ok":
                            ok_dms += 1
                        elif res and res.get("status") == "empty":
                            empty_dms += 1
                        else:
                            err_dms += 1

                (paths.vanilla_dms_dir / "_manifest.json").write_text(
                    json.dumps(
                        {
                            "exe_base": hex(exe_base),
                            "dms_hash": DMS_HASH,
                            "dump_format": 2,
                            "ok": ok_dms,
                            "empty": empty_dms,
                            "err": err_dms,
                            "tables": results,
                        },
                        indent=2,
                    )
                    + "\n",
                    encoding="utf-8",
                )

                # Dump all GP race JSONs
                ok_raw, ok_json = _dump_gp_archive(mem, gp_addr, paths.vanilla_gp_dir)
            _wait_for_pictures(paths, proc, 60.0)
        finally:
            # MUST stop GT7 and release Windows PE lock BEFORE temporary_gp_preload_hook restores exe!
            terminate_gt7_process(proc, env)

    pictures.collect(paths)
    failed = [r.get("name") for r in results if r and r.get("status") not in ("ok", "empty")]
    if failed:
        raise RuntimeError(
            "These game tables could not be read, and GT7 will not start without them: "
            + ", ".join(str(n) for n in failed)
            + ". The mod was not installed, so GT7 stays unmodded. Please report this."
        )
    if ok_dms < 250 or ok_json < 1000:
        raise RuntimeError(
            f"Incomplete extraction (dms={ok_dms}, gp_raw={ok_raw}, gp_json={ok_json}). "
            "Please retry with --redump."
        )

    print(
        f"  Extracted {ok_dms} database tables + {ok_json} race configs cleanly -> {paths.cache_dir.name}/vanilla/",
        flush=True,
    )
    return {"dms_tables": ok_dms, "gp_raw": ok_raw, "gp_json": ok_json}
