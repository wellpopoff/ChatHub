@echo off
setlocal EnableExtensions
title ChatHub Installer Builder

rem Project root is two levels above installers\windows.
for %%I in ("%~dp0..\..") do set "ROOT=%%~fI"
pushd "%ROOT%"
if errorlevel 1 (
    echo ERROR: cannot open the ChatHub project folder.
    pause
    exit /b 1
)

if not exist "VERSION" (
    echo ERROR: VERSION not found in %ROOT%.
    pause
    exit /b 1
)
set "VERSION="
for /f "usebackq delims=" %%v in ("VERSION") do if not defined VERSION set "VERSION=%%v"
if not defined VERSION (
    echo ERROR: VERSION file is empty.
    pause
    exit /b 1
)

rem Locate Python 3.12 installed for the current user (winget default),
rem then fall back to python/py from PATH.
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
    echo ERROR: Python 3.12 not found.
    echo Install it with:
    echo   winget install --id Python.Python.3.12 --scope user
    pause
    exit /b 1
)

echo Using Python: %PY%
"%PY%" -c "import sys; print(sys.version)"
if errorlevel 1 goto :py_error

call "%ROOT%\installers\windows\build_windows_runtime.bat"
if errorlevel 1 goto :build_error
set "RUNTIME_BUNDLE=%ROOT%\build\windows-runtime\runtime.zip"
if not exist "%RUNTIME_BUNDLE%" (
    echo ERROR: runtime bundle not found: %RUNTIME_BUNDLE%
    goto :build_error
)

set "VENV=%TEMP%\chathub-build-venv"
if not exist "%VENV%\Scripts\python.exe" (
    echo [1/4] Creating build venv in %VENV% ...
    "%PY%" -m venv "%VENV%"
    if errorlevel 1 goto :venv_error
)
set "VPY=%VENV%\Scripts\python.exe"

echo [2/5] Installing build dependencies ...
"%VPY%" -m pip install --upgrade pip --disable-pip-version-check
if errorlevel 1 goto :pip_error
"%VPY%" -m pip install PyQt6 pyinstaller --disable-pip-version-check
if errorlevel 1 goto :pip_error

echo [3/5] Adding offline runtime bundle ...
echo   %RUNTIME_BUNDLE%

echo [4/5] Building chathub-%VERSION%-windows-installer.exe with PyInstaller ...
set "BUILD_WORK=%TEMP%\chathub-pyinstaller"
if exist "%BUILD_WORK%" rmdir /s /q "%BUILD_WORK%" >nul 2>&1
mkdir "%BUILD_WORK%" >nul 2>&1

rem __pycache__ из py_compile не должен попадать в payload.
if exist "%ROOT%\src\__pycache__" rmdir /s /q "%ROOT%\src\__pycache__"
if exist "%ROOT%\installers\windows\__pycache__" rmdir /s /q "%ROOT%\installers\windows\__pycache__"

set "APPNAME=chathub-%VERSION%-windows-installer"
set "EXE=%ROOT%\dist\%APPNAME%.exe"

"%VPY%" -m PyInstaller --noconfirm --clean --onefile --windowed ^
  --name "%APPNAME%" ^
  --icon "%ROOT%\assets\chathub.ico" ^
  --paths "%ROOT%\installers\windows" ^
  --add-data "%ROOT%\src;src" ^
  --add-data "%ROOT%\assets;assets" ^
  --add-data "%ROOT%\docs;docs" ^
  --add-data "%ROOT%\installers\windows\setup_windows.bat;installers\windows" ^
  --add-data "%ROOT%\installers\windows\start_windows.bat;installers\windows" ^
  --add-data "%ROOT%\installers\windows\uninstall_windows.bat;installers\windows" ^
  --add-data "%ROOT%\installers\windows\uninstall_windows.ps1;installers\windows" ^
  --add-data "%ROOT%\VERSION;." ^
  --add-data "%RUNTIME_BUNDLE%;runtime" ^
  --distpath "%ROOT%\dist" ^
  --workpath "%BUILD_WORK%\build" ^
  --specpath "%BUILD_WORK%" ^
  "%ROOT%\installers\windows\installer_gui.py"
if errorlevel 1 goto :build_error

if not exist "%EXE%" goto :build_error

echo [5/5] Writing SHA-256 ...
set "CHATHUB_EXE=%EXE%"
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference='Stop'; $h=(Get-FileHash -LiteralPath $env:CHATHUB_EXE -Algorithm SHA256).Hash.ToLower(); $leaf=Split-Path -Leaf $env:CHATHUB_EXE; Set-Content -LiteralPath ($env:CHATHUB_EXE + '.sha256') -Value ($h + '  ' + $leaf) -Encoding ASCII"
if errorlevel 1 (
    echo [WARN] Could not write the SHA-256 checksum.
)

for %%A in ("%EXE%") do echo Size: %%~zA bytes
echo.
echo Installer created:
echo   %EXE%
echo.
pause
popd
exit /b 0

:py_error
echo ERROR: Python is not runnable.
pause
popd
exit /b 1

:venv_error
echo ERROR: cannot create the build venv.
echo Delete %VENV% and run this script again.
pause
popd
exit /b 1

:pip_error
echo ERROR: cannot install PyQt6/pyinstaller.
echo Check the internet connection and run this script again.
pause
popd
exit /b 1

:build_error
echo ERROR: PyInstaller failed to build chathub-%VERSION%-windows-installer.exe.
pause
popd
exit /b 1
