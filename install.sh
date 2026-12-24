#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

PY=""
for cand in python3 python; do
    if command -v "$cand" >/dev/null 2>&1; then
        if "$cand" -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)" 2>/dev/null; then
            PY="$cand"
            break
        fi
    fi
done

if [ -z "$PY" ]; then
    echo "[ERROR] Python 3.10 or newer is required."
    exit 1
fi

if ! "$PY" -c "from gt4gt7._zstd import ensure_zstd_available; ensure_zstd_available()" 2>/dev/null; then
    echo "Installing zstandard (one-time helper for Python < 3.14)..."
    "$PY" -m pip install --user zstandard
fi

exec "$PY" -m gt4gt7 install "$@"
