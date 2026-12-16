@echo off
setlocal EnableExtensions
title ChatHub Setup

rem pushd instead of cd /d: also works for UNC paths (\\server\share\...).
pushd "%~dp0"
if errorlevel 1 (
    echo ERROR: cannot open the ChatHub folder.
    pause
    exit /b 1
)

set "APP_DIR=%CD%"
if "%APP_DIR:~-1%"=="\" set "APP_DIR=%APP_DIR:~0,-1%"
set "RUNTIME=%APP_DIR%\runtime"
set "PY_VERSION=3.12.10"
set "PY_TAG=312"
set "PY_URL=https://www.python.org/ftp/python/%PY_VERSION%/python-%PY_VERSION%-embed-amd64.zip"
set "PY_ZIP=%TEMP%\chathub-python-%PY_VERSION%.zip"
set "GET_PIP=%TEMP%\chathub-get-pip.py"
set "CODEC_ZIP=%APP_DIR%\codecs\qt672-codecs.zip"
set "CODEC_DIR=%RUNTIME%\Lib\site-packages\PyQt6\Qt6"
set "CODEC_MARKER=%RUNTIME%\.chathub-codecs"
set "CODEC_ID=qt672-proprietary-1"
set "RUNTIME_BUNDLE=%APP_DIR%\runtime.zip"

rem Pass paths to PowerShell via the environment: quoting them into single
rem quotes breaks when the path contains an apostrophe (C:\Users\O'Brien\...).
set "CHATHUB_APP_DIR=%APP_DIR%"
set "CHATHUB_RUNTIME=%RUNTIME%"
set "CHATHUB_PY_TAG=%PY_TAG%"
set "CHATHUB_PY_URL=%PY_URL%"
set "CHATHUB_PY_ZIP=%PY_ZIP%"
set "CHATHUB_GET_PIP=%GET_PIP%"
set "CHATHUB_CODEC_ZIP=%CODEC_ZIP%"
set "CHATHUB_CODEC_DIR=%CODEC_DIR%"
set "CHATHUB_CODEC_MARKER=%CODEC_MARKER%"
set "CHATHUB_CODEC_ID=%CODEC_ID%"
set "CHATHUB_RUNTIME_BUNDLE=%RUNTIME_BUNDLE%"

echo ========================================================
echo  ChatHub portable setup (Windows)
echo ========================================================
echo  Folder: "%APP_DIR%"
echo.

for %%f in (app.py ui_kde.py ui_desktop.py updater.py autostart.py chathub.png VERSION) do (
    if not exist "%%f" (
        echo ERROR: %%f not found next to setup_windows.bat.
        echo Extract the complete ZIP into one folder and run setup again.
        pause
        exit /b 1
    )
)

rem embed-amd64 does not run on 32-bit Windows.
if /i "%PROCESSOR_ARCHITECTURE%"=="AMD64" goto :arch_ok
if /i "%PROCESSOR_ARCHITEW6432%"=="AMD64" goto :arch_ok
echo ERROR: 64-bit Windows is required.
echo This package includes a 64-bit Python runtime.
pause
exit /b 1
:arch_ok

rem Shortcuts belong to the current user. When run as Administrator they are
rem created for the Administrator profile, not the normal one.
net session >nul 2>&1
if not errorlevel 1 (
    echo [WARN] Setup is running as Administrator.
    echo        Shortcuts will be created for the Administrator profile.
    echo        Prefer running setup_windows.bat normally.
    echo.
)

where powershell >nul 2>&1
if errorlevel 1 goto :no_powershell

tasklist /fi "IMAGENAME eq ChatHub.exe" 2>nul | find /i "ChatHub.exe" >nul
if not errorlevel 1 (
    echo ERROR: Chat Hub is running. Close it and run setup again.
    pause
    exit /b 1
)

if exist "%RUNTIME%\python.exe" (
    "%RUNTIME%\python.exe" -c "import PyQt6.QtWebEngineWidgets; from PyQt6.QtCore import qVersion, PYQT_VERSION_STR; raise SystemExit(0 if qVersion() == '6.7.2' and PYQT_VERSION_STR == '6.7.1' else 3)" >nul 2>&1
    if not errorlevel 1 (
        echo [OK] Portable runtime already installed.
        if exist "%CODEC_MARKER%" goto :shortcuts
        call :apply_codecs
        if errorlevel 1 goto :codec_error
        goto :shortcuts
    )
    echo [INFO] Old or incompatible runtime found; reinstalling...
)

if not exist "%RUNTIME_BUNDLE%" goto :online_runtime

echo [1/2] Installing bundled Python/PyQt6/codecs runtime (offline)...
if exist "%RUNTIME%" (
    rmdir /s /q "%RUNTIME%"
    if exist "%RUNTIME%" (
        echo ERROR: cannot remove the old runtime folder.
        echo Close Chat Hub and any Python windows, then run setup again.
        pause
        exit /b 1
    )
)
mkdir "%RUNTIME%" >nul 2>&1
if not exist "%RUNTIME%" (
    echo ERROR: cannot create the runtime folder.
    pause
    exit /b 1
)
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference='Stop'; Add-Type -AssemblyName System.IO.Compression.FileSystem; [IO.Compression.ZipFile]::ExtractToDirectory($env:CHATHUB_RUNTIME_BUNDLE, $env:CHATHUB_RUNTIME)"
if errorlevel 1 goto :bundle_error
"%RUNTIME%\python.exe" -c "import PyQt6.QtWebEngineWidgets; from PyQt6.QtCore import qVersion, PYQT_VERSION_STR; raise SystemExit(0 if qVersion() == '6.7.2' and PYQT_VERSION_STR == '6.7.1' else 3)" >nul 2>&1
if errorlevel 1 goto :bundle_error
if not exist "%CODEC_MARKER%" goto :bundle_error
echo [2/2] Bundled runtime installed (no internet needed).
goto :shortcuts

:online_runtime
echo [1/4] Downloading Python %PY_VERSION% embeddable...
if exist "%PY_ZIP%" del /q "%PY_ZIP%" >nul 2>&1
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference='Stop'; [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12; Invoke-WebRequest -UseBasicParsing -Uri $env:CHATHUB_PY_URL -OutFile $env:CHATHUB_PY_ZIP"
if errorlevel 1 goto :download_error
if not exist "%PY_ZIP%" goto :download_error
for %%A in ("%PY_ZIP%") do if %%~zA LSS 100000 goto :download_error

echo [2/4] Extracting portable Python into runtime...
if exist "%RUNTIME%" (
    rmdir /s /q "%RUNTIME%"
    if exist "%RUNTIME%" (
        echo ERROR: cannot remove the old runtime folder.
        echo Close Chat Hub and any Python windows, then run setup again.
        pause
        exit /b 1
    )
)
mkdir "%RUNTIME%" >nul 2>&1
if not exist "%RUNTIME%" (
    echo ERROR: cannot create the runtime folder.
    pause
    exit /b 1
)
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference='Stop'; Expand-Archive -LiteralPath $env:CHATHUB_PY_ZIP -DestinationPath $env:CHATHUB_RUNTIME -Force"
if errorlevel 1 goto :unpack_error

echo [3/4] Preparing pip...
rem Enable import site in python312._pth and verify it: without this pip
rem installs packages that Python cannot import.
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference='Stop'; $p = Join-Path $env:CHATHUB_RUNTIME ('python' + $env:CHATHUB_PY_TAG + '._pth'); if (-not (Test-Path $p)) { throw ($p + ' not found') }; $lines = @(Get-Content -LiteralPath $p); $lines = @($lines -replace '^#\s*import site\s*$','import site'); if (-not ($lines -contains 'import site')) { $lines += 'import site' }; Set-Content -LiteralPath $p -Value $lines -Encoding ASCII; if (-not (Select-String -LiteralPath $p -Pattern '^import site$' -Quiet)) { throw 'import site was not enabled' }"
if errorlevel 1 goto :pth_error

powershell -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference='Stop'; [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12; Invoke-WebRequest -UseBasicParsing -Uri 'https://bootstrap.pypa.io/get-pip.py' -OutFile $env:CHATHUB_GET_PIP"
if errorlevel 1 goto :pip_error
if not exist "%GET_PIP%" goto :pip_error
"%RUNTIME%\python.exe" "%GET_PIP%"
if errorlevel 1 goto :pip_error

echo [4/5] Installing PyQt6 and QtWebEngine (large download)...
"%RUNTIME%\python.exe" -m pip install --upgrade pip
if errorlevel 1 goto :pip_error
"%RUNTIME%\python.exe" -m pip install "PyQt6==6.7.1" "PyQt6-Qt6==6.7.2" "PyQt6-WebEngine==6.7.0" "PyQt6-WebEngine-Qt6==6.7.2" --disable-pip-version-check
if errorlevel 1 goto :pip_error
"%RUNTIME%\python.exe" -c "import PyQt6.QtWebEngineWidgets" >nul 2>&1
if errorlevel 1 goto :pip_error

echo [5/5] Applying H.264/AAC codec patch...
call :apply_codecs
if errorlevel 1 goto :codec_error

if not exist "%RUNTIME%\pythonw.exe" (
    echo ERROR: runtime\pythonw.exe was not created.
    echo Delete the runtime folder and run setup again.
    pause
    exit /b 1
)

:shortcuts
echo Creating ChatHub.exe and shortcuts...
"%RUNTIME%\python.exe" app.py --setup-windows
if errorlevel 1 goto :setup_error

del /q "%PY_ZIP%" >nul 2>&1
del /q "%GET_PIP%" >nul 2>&1

echo.
echo ========================================================
echo  Setup finished successfully!
echo  Launch: Chat Hub.lnk or start_windows.bat
echo ========================================================
pause
popd
exit /b 0

:apply_codecs
if not exist "%CODEC_ZIP%" (
    echo ERROR: codecs\qt672-codecs.zip not found next to setup_windows.bat.
    exit /b 1
)
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference='Stop'; if (-not (Test-Path -LiteralPath $env:CHATHUB_CODEC_ZIP)) { throw 'codec archive not found' }; if (-not (Test-Path -LiteralPath (Join-Path $env:CHATHUB_CODEC_DIR 'bin'))) { throw 'PyQt6\Qt6\bin not found' }; Expand-Archive -LiteralPath $env:CHATHUB_CODEC_ZIP -DestinationPath $env:CHATHUB_CODEC_DIR -Force"
if errorlevel 1 exit /b 1
"%RUNTIME%\python.exe" -c "import PyQt6.QtWebEngineWidgets; from PyQt6.QtCore import qVersion, PYQT_VERSION_STR; raise SystemExit(0 if qVersion() == '6.7.2' and PYQT_VERSION_STR == '6.7.1' else 3)" >nul 2>&1
if errorlevel 1 exit /b 1
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference='Stop'; Set-Content -LiteralPath $env:CHATHUB_CODEC_MARKER -Value $env:CHATHUB_CODEC_ID -Encoding ASCII"
if errorlevel 1 exit /b 1
exit /b 0

:no_powershell
echo.
echo ERROR: PowerShell is required to download Python and create shortcuts.
echo Windows 10/11 includes it by default.
echo.
pause
popd
exit /b 1

:download_error
echo.
echo ERROR: failed to download Python.
echo Check your internet connection and run setup_windows.bat again.
echo.
pause
popd
exit /b 1

:unpack_error
echo.
echo ERROR: failed to extract the portable Python archive.
echo Delete the runtime folder and try again.
echo.
pause
popd
exit /b 1

:pth_error
echo.
echo ERROR: failed to enable "import site" in python%PY_TAG%._pth.
echo Delete the runtime folder and run setup_windows.bat again.
echo.
pause
popd
exit /b 1

:pip_error
echo.
echo ERROR: failed to install pip / PyQt6 / QtWebEngine.
echo Check your internet connection and run setup_windows.bat again.
echo.
pause
popd
exit /b 1

:bundle_error
echo.
echo ERROR: failed to install the bundled runtime (runtime.zip).
echo Check free disk space and that runtime.zip is not corrupted, then retry.
echo.
pause
popd
exit /b 1

:codec_error
echo.
echo ERROR: failed to apply the H.264/AAC codec patch.
echo Check that codecs\qt672-codecs.zip is present and run setup again.
echo.
pause
popd
exit /b 1

:setup_error
echo.
echo ERROR: failed to create ChatHub.exe or shortcuts.
echo The runtime is installed, so you can still run start_windows.bat.
echo.
pause
popd
exit /b 1
