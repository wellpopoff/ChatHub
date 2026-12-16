@echo off
setlocal EnableExtensions
title Chat Hub — удаление

set "EXTRA="
if /i "%~1"=="--remove-data" set "EXTRA=-RemoveData"

powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0uninstall_windows.ps1" -Target "%~dp0" %EXTRA%
if errorlevel 1 (
    echo.
    echo Не удалось удалить Chat Hub. Подробности выше.
    pause
)
exit /b %errorlevel%
