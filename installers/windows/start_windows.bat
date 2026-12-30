@echo off
setlocal EnableExtensions EnableDelayedExpansion

rem pushd also works for UNC paths.
pushd "%~dp0"
if errorlevel 1 (
    echo ERROR: cannot open the ChatHub folder.
    pause
    exit /b 1
)

rem Keep foreign Qt/Python variables from breaking the portable launch.
set "QT_PLUGIN_PATH="
set "QT_QPA_PLATFORM="
set "QT_QPA_PLATFORM_PLUGIN_PATH="
set "QML2_IMPORT_PATH="
set "PYTHONHOME="
set "PYTHONPATH="

set "HTTP_PROXY="
set "HTTPS_PROXY="
set "ALL_PROXY="
set "http_proxy="
set "https_proxy="
set "all_proxy="

if not exist "runtime\pythonw.exe" (
    echo Chat Hub is not installed yet.
    echo Run setup_windows.bat first.
    echo.
    pause
    popd
    exit /b 1
)

if exist "ChatHub.exe" (
    start "" "ChatHub.exe"
) else (
    start "" "runtime\pythonw.exe" "app.py"
)

rem Old update helper starts this bat via "cmd /K"; close that console
rem window after launching Chat Hub so it does not stay open.
set "CHATHUB_CMDLINE=!CMDCMDLINE!"
echo(!CHATHUB_CMDLINE!| find /i "/K" >nul 2>&1
if not errorlevel 1 (
    popd
    endlocal
    exit 0
)

popd
exit /b 0
