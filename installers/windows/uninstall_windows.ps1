param(
    [string]$Target = "",
    [switch]$RemoveData,
    [switch]$Quiet
)

$ErrorActionPreference = "Stop"

if ([string]::IsNullOrWhiteSpace($Target)) {
    $Target = Split-Path -Parent $PSCommandPath
}
$Target = [IO.Path]::GetFullPath($Target).TrimEnd('\')

# Скрипт лежит внутри удаляемого каталога: копируем себя во TEMP,
# иначе Windows не даст удалить папку вместе с запущенным файлом.
$scriptFull = [IO.Path]::GetFullPath($PSCommandPath)
if ($scriptFull.StartsWith($Target + '\', [StringComparison]::OrdinalIgnoreCase)) {
    $tempScript = Join-Path $env:TEMP ("chathub-uninstall-" + [guid]::NewGuid().ToString("N") + ".ps1")
    Copy-Item -LiteralPath $scriptFull -Destination $tempScript -Force
    $argLine = "-NoProfile -ExecutionPolicy Bypass -File `"$tempScript`" -Target `"$Target`""
    if ($RemoveData) { $argLine += " -RemoveData" }
    if ($Quiet) { $argLine += " -Quiet" }
    Start-Process -FilePath "powershell.exe" -ArgumentList $argLine -Wait -WindowStyle Hidden
    Remove-Item -LiteralPath $tempScript -Force -ErrorAction SilentlyContinue
    exit 0
}

function Show-Message([string]$Text, [string]$Icon = "Information") {
    if ($Quiet) { return }
    Add-Type -AssemblyName System.Windows.Forms
    [System.Windows.Forms.MessageBox]::Show(
        $Text, "Chat Hub", [System.Windows.Forms.MessageBoxButtons]::OK,
        [System.Windows.Forms.MessageBoxIcon]::$Icon
    ) | Out-Null
}

try {
    # Закрываем только процессы из этого каталога.
    $processes = Get-CimInstance Win32_Process `
        -Filter "Name='ChatHub.exe' or Name='pythonw.exe' or Name='QtWebEngineProcess.exe'" `
        -ErrorAction SilentlyContinue
    foreach ($process in $processes) {
        $path = [string]$process.ExecutablePath
        $cmd = [string]$process.CommandLine
        if (($path -and $path.StartsWith($Target, [StringComparison]::OrdinalIgnoreCase)) -or
            ($cmd -and $cmd.IndexOf($Target, [StringComparison]::OrdinalIgnoreCase) -ge 0)) {
            Stop-Process -Id $process.ProcessId -Force -ErrorAction SilentlyContinue
        }
    }
    Start-Sleep -Milliseconds 700

    # Ярлыки.
    $shell = New-Object -ComObject WScript.Shell
    foreach ($dir in @(
        [Environment]::GetFolderPath("Desktop"),
        [Environment]::GetFolderPath("Programs"),
        $Target
    )) {
        if ([string]::IsNullOrWhiteSpace($dir)) { continue }
        $link = Join-Path $dir "Chat Hub.lnk"
        if (-not (Test-Path -LiteralPath $link)) { continue }
        $shortcut = $shell.CreateShortcut($link)
        if ($shortcut.WorkingDirectory -eq $Target -or
            $shortcut.TargetPath.StartsWith($Target, [StringComparison]::OrdinalIgnoreCase)) {
            Remove-Item -LiteralPath $link -Force
        }
    }

    # Автозагрузка (HKCU Run) — удаляем только запись, указывающую на этот каталог.
    $runKey = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Run"
    if (Test-Path $runKey) {
        $runValue = (Get-ItemProperty -Path $runKey -Name "ChatHub" -ErrorAction SilentlyContinue).ChatHub
        if (-not [string]::IsNullOrWhiteSpace($runValue) -and
            $runValue.IndexOf($Target, [StringComparison]::OrdinalIgnoreCase) -ge 0) {
            Remove-ItemProperty -Path $runKey -Name "ChatHub" -ErrorAction SilentlyContinue
        }
    }

    # Запись в «Программах и компонентах».
    $key = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\ChatHub"
    if (Test-Path $key) {
        $location = (Get-ItemProperty -Path $key -Name InstallLocation -ErrorAction SilentlyContinue).InstallLocation
        if ([string]::IsNullOrWhiteSpace($location) -or
            ([IO.Path]::GetFullPath($location).TrimEnd('\') -eq $Target)) {
            Remove-Item -Path $key -Recurse -Force
        }
    }

    # Файлы.
    if (Test-Path -LiteralPath $Target) {
        if ($RemoveData) {
            Remove-Item -LiteralPath $Target -Recurse -Force
        } else {
            $keep = @("UserData", "config", "chathub.log", "chathub.log.1", ".portable")
            Get-ChildItem -LiteralPath $Target -Force | ForEach-Object {
                if ($keep -notcontains $_.Name) {
                    Remove-Item -LiteralPath $_.FullName -Recurse -Force -ErrorAction SilentlyContinue
                }
            }
        }
    }

    if ($RemoveData) {
        Show-Message "Chat Hub удалён вместе с профилями и настройками."
    } else {
        Show-Message ("Chat Hub удалён.`n`nПрофили и настройки сохранены в:`n" + $Target)
    }
    exit 0
} catch {
    Show-Message ("Не удалось удалить Chat Hub:`n" + $_.Exception.Message) "Error"
    exit 1
}
