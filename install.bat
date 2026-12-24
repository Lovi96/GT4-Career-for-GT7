@echo off
setlocal EnableExtensions
title GT4 Career for Gran Turismo 7 - Installer
cd /d "%~dp0"

set "PYCMD="
py -3 -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>&1
if not errorlevel 1 set "PYCMD=py -3"
if not defined PYCMD (
    python -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>&1
    if not errorlevel 1 set "PYCMD=python"
)
if not defined PYCMD (
    python3 -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>&1
    if not errorlevel 1 set "PYCMD=python3"
)
if not defined PYCMD (
    echo.
    echo [ERROR] Python 3.10 or newer was not found on your PC.
    echo.
    echo   1. Download Python from: https://www.python.org/downloads/
    echo   2. Check the box "Add python.exe to PATH" during setup.
    echo   3. Re-run this script!
    echo.
    pause
    exit /b 1
)

%PYCMD% -c "from gt4gt7._zstd import ensure_zstd_available; ensure_zstd_available()" >nul 2>&1
if errorlevel 1 (
    echo Installing zstandard ^(one-time helper for Python ^< 3.14^)...
    %PYCMD% -m pip install --user zstandard
    if errorlevel 1 (
        echo.
        echo [ERROR] Failed to install the zstandard Python package.
        echo         Try running: %PYCMD% -m pip install zstandard
        echo.
        pause
        exit /b 1
    )
)

%PYCMD% -m gt4gt7 install %*
echo.
pause
