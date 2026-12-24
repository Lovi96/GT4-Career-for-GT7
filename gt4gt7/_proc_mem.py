"""Cross-platform process memory reader (Windows Win32 API + Linux process_vm_readv)
and minimal PE header parser for locating RyGT's .elf0 section offsets."""

from __future__ import annotations

import ctypes
import os
from pathlib import Path
import struct


def read_pe_elf0_info(exe_path: Path) -> tuple[int, int]:
    """Parse PE section headers of Gran Turismo 7.exe and return (elf0_raw_ptr, elf0_va).

    In RyGT builds, the PS4 eboot.elf is embedded starting in section '.elf0'
    (typically RawPtr=0x10000, VirtualAddress=0x10000). Reading it from the PE header
    keeps file offsets and virtual addresses accurate across RyGT builds.
    """
    with Path(exe_path).open("rb") as f:
        mz = f.read(2)
        if mz != b"MZ":
            raise ValueError(f"{exe_path} is not a valid Windows PE executable (missing MZ header)")
        f.seek(0x3C)
        pe_off = struct.unpack("<I", f.read(4))[0]
        f.seek(pe_off)
        sig, _machine, nsec = struct.unpack("<4sHH", f.read(8))
        if sig != b"PE\x00\x00":
            raise ValueError(f"{exe_path} has invalid PE signature: {sig!r}")
        f.seek(pe_off + 20)
        opt_size = struct.unpack("<H", f.read(2))[0]
        f.seek(pe_off + 24 + opt_size)
        for _ in range(nsec):
            sec = f.read(40)
            if len(sec) < 40:
                break
            name_raw, _vsz, vaddr, _rsz, rptr = struct.unpack_from("<8sIIII", sec, 0)
            name = name_raw.split(b"\x00", 1)[0].decode("ascii", "replace")
            if name == ".elf0":
                return rptr, vaddr
    # Fallback to standard RyGT offset if section was renamed
    return 0x10000, 0x10000


if os.name == "nt":
    from ctypes import wintypes

    PROCESS_VM_READ = 0x0010
    PROCESS_QUERY_INFORMATION = 0x0400
    TH32CS_SNAPMODULE = 0x00000008
    TH32CS_SNAPMODULE32 = 0x00000010
    LIST_MODULES_ALL = 0x03
    INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value

    _kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    _kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    _kernel32.OpenProcess.restype = wintypes.HANDLE

    _kernel32.ReadProcessMemory.argtypes = [
        wintypes.HANDLE,
        ctypes.c_void_p,
        ctypes.c_void_p,
        ctypes.c_size_t,
        ctypes.POINTER(ctypes.c_size_t),
    ]
    _kernel32.ReadProcessMemory.restype = wintypes.BOOL

    _kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    _kernel32.CloseHandle.restype = wintypes.BOOL

    _kernel32.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
    _kernel32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE

    class _MODULEENTRY32W(ctypes.Structure):
        _fields_ = [
            ("dwSize", wintypes.DWORD),
            ("th32ModuleID", wintypes.DWORD),
            ("th32ProcessID", wintypes.DWORD),
            ("GlblcntUsage", wintypes.DWORD),
            ("ProccntUsage", wintypes.DWORD),
            ("modBaseAddr", ctypes.c_void_p),
            ("modBaseSize", wintypes.DWORD),
            ("hModule", wintypes.HMODULE),
            ("szModule", ctypes.c_wchar * 256),
            ("szExePath", ctypes.c_wchar * 260),
        ]

    _kernel32.Module32FirstW.argtypes = [wintypes.HANDLE, ctypes.POINTER(_MODULEENTRY32W)]
    _kernel32.Module32FirstW.restype = wintypes.BOOL
    _kernel32.Module32NextW.argtypes = [wintypes.HANDLE, ctypes.POINTER(_MODULEENTRY32W)]
    _kernel32.Module32NextW.restype = wintypes.BOOL

    try:
        _psapi = ctypes.WinDLL("psapi", use_last_error=True)
        _psapi.EnumProcessModulesEx.argtypes = [
            wintypes.HANDLE,
            ctypes.POINTER(wintypes.HMODULE),
            wintypes.DWORD,
            ctypes.POINTER(wintypes.DWORD),
            wintypes.DWORD,
        ]
        _psapi.EnumProcessModulesEx.restype = wintypes.BOOL
    except Exception:
        _psapi = None

    class ProcessMemoryReader:
        """Win32 ReadProcessMemory wrapper with ASLR-safe module base lookup."""

        def __init__(self, pid: int) -> None:
            self.pid = int(pid)
            self._handle = _kernel32.OpenProcess(
                PROCESS_VM_READ | PROCESS_QUERY_INFORMATION, False, self.pid
            )
            if not self._handle:
                err = ctypes.get_last_error()
                raise PermissionError(
                    f"OpenProcess(pid={self.pid}) failed (WinError {err}). "
                    "Try running the installer from a normal prompt (or as Administrator if GT7 runs elevated)."
                )

        def close(self) -> None:
            if self._handle:
                _kernel32.CloseHandle(self._handle)
                self._handle = None

        def __enter__(self) -> "ProcessMemoryReader":
            return self

        def __exit__(self, *_exc: object) -> None:
            self.close()

        def read(self, addr: int, size: int) -> bytes | None:
            if not self._handle or size <= 0 or addr <= 0:
                return None
            buf = ctypes.create_string_buffer(size)
            nread = ctypes.c_size_t(0)
            ok = _kernel32.ReadProcessMemory(
                self._handle,
                ctypes.c_void_p(addr),
                buf,
                ctypes.c_size_t(size),
                ctypes.byref(nread),
            )
            if not ok or nread.value == 0:
                return None
            return buf.raw[: nread.value]

        def find_module_base(self, exe_name: str = "Gran Turismo 7.exe") -> int | None:
            # 1. EnumProcessModulesEx: hmods[0] is always the main executable image base
            if _psapi is not None and self._handle:
                hmods = (wintypes.HMODULE * 32)()
                needed = wintypes.DWORD(0)
                if _psapi.EnumProcessModulesEx(
                    self._handle,
                    hmods,
                    ctypes.sizeof(hmods),
                    ctypes.byref(needed),
                    LIST_MODULES_ALL,
                ):
                    if needed.value >= ctypes.sizeof(wintypes.HMODULE) and hmods[0]:
                        base = int(hmods[0])
                        if self.read(base, 2) == b"MZ":
                            return base

            # 2. Toolhelp32 module snapshot fallback
            snap = _kernel32.CreateToolhelp32Snapshot(
                TH32CS_SNAPMODULE | TH32CS_SNAPMODULE32, self.pid
            )
            if snap and snap != INVALID_HANDLE_VALUE:
                try:
                    entry = _MODULEENTRY32W()
                    entry.dwSize = ctypes.sizeof(_MODULEENTRY32W)
                    target = exe_name.lower()
                    if _kernel32.Module32FirstW(snap, ctypes.byref(entry)):
                        first_base = int(entry.modBaseAddr or 0)
                        while True:
                            if entry.szModule.lower() == target and entry.modBaseAddr:
                                return int(entry.modBaseAddr)
                            if not _kernel32.Module32NextW(snap, ctypes.byref(entry)):
                                break
                        if first_base and self.read(first_base, 2) == b"MZ":
                            return first_base
                finally:
                    _kernel32.CloseHandle(snap)

            # 3. Default PE ImageBase fallback (verified by MZ signature)
            if self.read(0x140000000, 2) == b"MZ":
                return 0x140000000
            return None

        def read_cstr_bytes(self, addr: int, max_len: int = 8192) -> bytes | None:
            return _read_cstr_bytes_impl(self, addr, max_len)

        def read_cstr(self, addr: int, max_len: int = 256) -> str | None:
            return _read_cstr_impl(self, addr, max_len)

else:

    class _Iovec(ctypes.Structure):
        _fields_ = [("iov_base", ctypes.c_void_p), ("iov_len", ctypes.c_size_t)]

    _libc = ctypes.CDLL("libc.so.6", use_errno=True)

    class ProcessMemoryReader:
        """Linux process_vm_readv wrapper for Wine/Proton GT7 processes."""

        def __init__(self, pid: int) -> None:
            self.pid = int(pid)

        def close(self) -> None:
            pass

        def __enter__(self) -> "ProcessMemoryReader":
            return self

        def __exit__(self, *_exc: object) -> None:
            self.close()

        def read(self, addr: int, size: int) -> bytes | None:
            if size <= 0 or addr <= 0:
                return None
            buf = ctypes.create_string_buffer(size)
            local = _Iovec(ctypes.addressof(buf), size)
            remote = _Iovec(addr, size)
            n = _libc.process_vm_readv(
                self.pid, ctypes.byref(local), 1, ctypes.byref(remote), 1, 0
            )
            if n <= 0:
                return None
            return buf.raw[:n]

        def find_module_base(self, exe_name: str = "Gran Turismo 7.exe") -> int | None:
            try:
                maps = Path(f"/proc/{self.pid}/maps").read_text(encoding="utf-8", errors="replace").splitlines()
            except OSError:
                return None
            for line in maps:
                if exe_name in line:
                    return int(line.split("-", 1)[0], 16)
            for line in maps:
                if line.startswith("140000000-"):
                    return 0x140000000
            return None

        def read_cstr_bytes(self, addr: int, max_len: int = 8192) -> bytes | None:
            return _read_cstr_bytes_impl(self, addr, max_len)

        def read_cstr(self, addr: int, max_len: int = 256) -> str | None:
            return _read_cstr_impl(self, addr, max_len)


def _read_cstr_bytes_impl(reader: ProcessMemoryReader, addr: int, max_len: int = 8192) -> bytes | None:
    out = bytearray()
    cur = addr
    while len(out) < max_len:
        chunk = reader.read(cur, min(256, max_len - len(out)))
        if not chunk:
            return None if not out else bytes(out)
        nul = chunk.find(b"\x00")
        if nul != -1:
            out.extend(chunk[:nul])
            return bytes(out)
        out.extend(chunk)
        cur += len(chunk)
    return bytes(out)


def _read_cstr_impl(reader: ProcessMemoryReader, addr: int, max_len: int = 256) -> str | None:
    raw = reader.read(addr, max_len)
    if not raw:
        return None
    nul = raw.find(b"\x00")
    if nul <= 0:
        return None
    return raw[:nul].decode("utf-8", "replace")
