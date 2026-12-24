"""Cross-version Zstandard helper (Python 3.14 stdlib compression.zstd OR pip zstandard)."""

from __future__ import annotations

try:
    from compression import zstd as _stdlib_zstd  # Python 3.14+
except ImportError:
    _stdlib_zstd = None

try:
    import zstandard as _pkg_zstd  # Python 3.10-3.13 (pip install zstandard)
except ImportError:
    _pkg_zstd = None


def zstd_backend() -> str | None:
    if _stdlib_zstd is not None:
        return "compression.zstd"
    if _pkg_zstd is not None:
        return "zstandard"
    return None


def ensure_zstd_available() -> str:
    backend = zstd_backend()
    if backend is None:
        raise RuntimeError(
            "Zstandard support is required (Python 3.14+ includes it automatically).\n"
            "On Python 3.10-3.13, install it once with:\n"
            "    python -m pip install zstandard"
        )
    return backend


def compress(data: bytes, level: int = 3) -> bytes:
    if _stdlib_zstd is not None:
        return _stdlib_zstd.compress(data, level=level)
    if _pkg_zstd is not None:
        return _pkg_zstd.ZstdCompressor(level=level).compress(data)
    ensure_zstd_available()
    raise AssertionError("unreachable")


def decompress(data: bytes) -> bytes:
    if _stdlib_zstd is not None:
        return _stdlib_zstd.decompress(data)
    if _pkg_zstd is not None:
        dctx = _pkg_zstd.ZstdDecompressor()
        try:
            return dctx.decompress(data)
        except Exception:
            # Handle frames without content size in header
            with dctx.stream_reader(data) as reader:
                return reader.read()
    ensure_zstd_available()
    raise AssertionError("unreachable")
