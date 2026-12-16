@echo off
setlocal EnableExtensions
title ChatHub Package Builder

rem Корень проекта: на два уровня выше installers\windows.
for %%I in ("%~dp0..\..") do set "ROOT=%%~fI"
pushd "%ROOT%"
if errorlevel 1 (
    echo ERROR: cannot open the ChatHub project folder.
    pause
    exit /b 1
)

if not exist "VERSION" (
    echo ERROR: VERSION file not found in %ROOT%.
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

set "SRC=%ROOT%\src"
set "ASSETS=%ROOT%\assets"
set "DOCS=%ROOT%\docs"
set "WIN=%ROOT%\installers\windows"
set "RUNTIME_BUNDLE=%ROOT%\build\windows-runtime\runtime.zip"
set "PKG=%ROOT%\dist\chathub-%VERSION%-windows"
set "ZIP=%ROOT%\dist\chathub-%VERSION%-windows.zip"

call "%WIN%\build_windows_runtime.bat"
if errorlevel 1 (
    echo ERROR: failed to prepare bundled runtime for offline ZIP.
    pause
    exit /b 1
)

if not exist "%SRC%\app.py"       goto :missing
if not exist "%SRC%\ui_kde.py"    goto :missing
if not exist "%SRC%\ui_desktop.py" goto :missing
if not exist "%SRC%\updater.py" goto :missing
if not exist "%SRC%\autostart.py" goto :missing
if not exist "%ASSETS%\chathub.png" goto :missing
if not exist "%ASSETS%\chathub.ico" goto :missing
if not exist "%WIN%\setup_windows.bat" goto :missing
if not exist "%WIN%\start_windows.bat" goto :missing
if not exist "%RUNTIME_BUNDLE%" goto :missing
if not exist "%DOCS%\README_WINDOWS.md" goto :missing
if not exist "%DOCS%\FUNCTIONALITY.md" goto :missing
if not exist "%DOCS%\USER_GUIDE.md" goto :missing
if not exist "%DOCS%\guides\WINDOWS.md" goto :missing

if exist "%PKG%" (
    rmdir /s /q "%PKG%"
    if exist "%PKG%" (
        echo ERROR: cannot clean %PKG%.
        pause
        exit /b 1
    )
)
mkdir "%PKG%" >nul 2>&1
if not exist "%PKG%" (
    echo ERROR: cannot create %PKG%.
    pause
    exit /b 1
)

copy /y "%SRC%\app.py"        "%PKG%\" >nul || goto :copy_error
copy /y "%SRC%\ui_kde.py"     "%PKG%\" >nul || goto :copy_error
copy /y "%SRC%\ui_desktop.py" "%PKG%\" >nul || goto :copy_error
copy /y "%SRC%\updater.py"     "%PKG%\" >nul || goto :copy_error
copy /y "%SRC%\autostart.py"  "%PKG%\" >nul || goto :copy_error
copy /y "%ASSETS%\chathub.png" "%PKG%\" >nul || goto :copy_error
copy /y "%ASSETS%\chathub.ico" "%PKG%\" >nul || goto :copy_error
copy /y "%ROOT%\VERSION"       "%PKG%\" >nul || goto :copy_error
copy /y "%WIN%\setup_windows.bat" "%PKG%\" >nul || goto :copy_error
copy /y "%WIN%\start_windows.bat" "%PKG%\" >nul || goto :copy_error
copy /y "%RUNTIME_BUNDLE%" "%PKG%\runtime.zip" >nul || goto :copy_error
copy /y "%DOCS%\README_WINDOWS.md" "%PKG%\" >nul || goto :copy_error
copy /y "%DOCS%\FUNCTIONALITY.md"  "%PKG%\" >nul || goto :copy_error
copy /y "%DOCS%\USER_GUIDE.md"     "%PKG%\" >nul || goto :copy_error
copy /y "%DOCS%\guides\WINDOWS.md" "%PKG%\GUIDE.md" >nul || goto :copy_error

if exist "%ZIP%" del /q "%ZIP%"

set "CHATHUB_PKG=%PKG%"
set "CHATHUB_ZIP=%ZIP%"

rem Build the archive explicitly: top-level folder chathub-<version>-windows
rem and forward slashes in entry names, same as the Linux package.
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference='Stop'; Add-Type -AssemblyName System.IO.Compression.FileSystem; $src = $env:CHATHUB_PKG.TrimEnd('\'); $dst = $env:CHATHUB_ZIP; if (Test-Path $dst) { Remove-Item -LiteralPath $dst -Force }; $base = Split-Path -Leaf $src; $zip = [IO.Compression.ZipFile]::Open($dst, 'Create'); try { Get-ChildItem -LiteralPath $src -Recurse -File | ForEach-Object { $rel = $_.FullName.Substring($src.Length + 1).Replace('\','/'); [void][IO.Compression.ZipFileExtensions]::CreateEntryFromFile($zip, $_.FullName, ($base + '/' + $rel), [IO.Compression.CompressionLevel]::Optimal) } } finally { $zip.Dispose() }"
if errorlevel 1 goto :zip_error
if not exist "%ZIP%" goto :zip_error

powershell -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference='Stop'; $h = (Get-FileHash -LiteralPath $env:CHATHUB_ZIP -Algorithm SHA256).Hash.ToLower(); Set-Content -LiteralPath ($env:CHATHUB_ZIP + '.sha256') -Value ($h + '  ' + (Split-Path -Leaf $env:CHATHUB_ZIP)) -Encoding ASCII"
if errorlevel 1 (
    echo [WARN] Could not write the SHA-256 checksum.
)

echo.
echo Portable package created:
echo   %ZIP%
echo.
echo On the target PC: unzip, then run setup_windows.bat.
echo.
pause
popd
exit /b 0

:missing
echo ERROR: required project file is missing.
echo   src\app.py, src\ui_kde.py, src\ui_desktop.py,
echo   assets\chathub.png, assets\chathub.ico,
echo   installers\windows\setup_windows.bat, start_windows.bat,
echo   build\windows-runtime\runtime.zip (offline Python/PyQt6/codecs),
echo   docs\README_WINDOWS.md, FUNCTIONALITY.md, USER_GUIDE.md, guides\WINDOWS.md
pause
popd
exit /b 1

:copy_error
echo ERROR: cannot copy files into the package folder.
pause
popd
exit /b 1

:zip_error
echo.
echo ERROR: failed to create the ZIP package.
echo.
pause
popd
exit /b 1
