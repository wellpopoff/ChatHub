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

set "VENV=%TEMP%\chathub-build-venv"
if not exist "%VENV%\Scripts\python.exe" (
    echo [1/4] Creating build venv in %VENV% ...
    "%PY%" -m venv "%VENV%"
    if errorlevel 1 goto :venv_error
)
set "VPY=%VENV%\Scripts\python.exe"

echo [2/4] Installing build dependencies ...
"%VPY%" -m pip install --upgrade pip --disable-pip-version-check
if errorlevel 1 goto :pip_error
"%VPY%" -m pip install PyQt6 pyinstaller --disable-pip-version-check
if errorlevel 1 goto :pip_error

echo [3/4] Building ChatHubSetup.exe with PyInstaller ...
set "BUILD_WORK=%TEMP%\chathub-pyinstaller"
if exist "%BUILD_WORK%" rmdir /s /q "%BUILD_WORK%" >nul 2>&1
mkdir "%BUILD_WORK%" >nul 2>&1

rem __pycache__ из py_compile не должен попадать в payload.
if exist "%ROOT%\src\__pycache__" rmdir /s /q "%ROOT%\src\__pycache__"
if exist "%ROOT%\installers\windows\__pycache__" rmdir /s /q "%ROOT%\installers\windows\__pycache__"

"%VPY%" -m PyInstaller --noconfirm --clean --onefile --windowed ^
  --name ChatHubSetup ^
  --icon "%ROOT%\assets\chathub.ico" ^
  --paths "%ROOT%\installers\windows" ^
  --add-data "%ROOT%\src;src" ^
  --add-data "%ROOT%\assets;assets" ^
  --add-data "%ROOT%\docs;docs" ^
  --add-data "%ROOT%\installers\windows;installers\windows" ^
  --add-data "%ROOT%\VERSION;." ^
  --distpath "%ROOT%\dist" ^
  --workpath "%BUILD_WORK%\build" ^
  --specpath "%BUILD_WORK%" ^
  "%ROOT%\installers\windows\installer_gui.py"
if errorlevel 1 goto :build_error

set "EXE=%ROOT%\dist\ChatHubSetup.exe"
if not exist "%EXE%" goto :build_error

echo [4/4] Writing SHA-256 ...
set "CHATHUB_EXE=%EXE%"
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference='Stop'; $h=(Get-FileHash -LiteralPath $env:CHATHUB_EXE -Algorithm SHA256).Hash.ToLower(); Set-Content -LiteralPath ($env:CHATHUB_EXE + '.sha256') -Value ($h + '  ChatHubSetup.exe') -Encoding ASCII"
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
echo Check the internet connection and run the script again.
pause
popd
exit /b 1

:build_error
echo ERROR: PyInstaller failed to build ChatHubSetup.exe.
pause
popd
exit /b 1
