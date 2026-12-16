@echo off
setlocal EnableExtensions

rem Собирает build\windows-runtime\runtime.zip (Python+PyQt6+кодеки) для
rem офлайн-установщика и portable ZIP. Нужен интернет на сборочной машине.
rem Повторно использовать кэш: без переменной CHATHUB_REBUILD_RUNTIME.
rem Принудительно пересобрать: set CHATHUB_REBUILD_RUNTIME=1

for %%I in ("%~dp0..\..") do set "ROOT=%%~fI"
set "OUT=%ROOT%\build\windows-runtime\runtime.zip"
set "SCRIPT=%ROOT%\installers\windows\build_windows_runtime.py"

if not exist "%ROOT%\VERSION" (
    echo ERROR: VERSION not found in %ROOT%.
    exit /b 1
)

if exist "%OUT%" if not defined CHATHUB_REBUILD_RUNTIME (
    echo [OK] Using existing runtime bundle: %OUT%
    exit /b 0
)

set "PY="
if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" (
    set "PY=%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
)
if not defined PY (
    for /f "delims=" %%P in ('where python 2^>nul') do (
        echo %%P | find /i "WindowsApps" >nul
        if errorlevel 1 if not defined PY set "PY=%%P"
    )
)
if not defined PY (
    where py >nul 2>&1
    if not errorlevel 1 (
        for /f "delims=" %%P in ('py -3.12 -c "import sys; print(sys.executable)" 2^>nul') do (
            if not defined PY set "PY=%%P"
        )
    )
)
if not defined PY (
    echo ERROR: Python not found to build the runtime bundle.
    echo Install Python 3.12+ or add python.exe to PATH.
    exit /b 1
)

echo Building offline runtime bundle with: %PY%
"%PY%" "%SCRIPT%" --output "%OUT%"
if errorlevel 1 (
    echo ERROR: failed to build runtime bundle.
    exit /b 1
)
exit /b 0
