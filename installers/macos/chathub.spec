# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller-спецификация Chat Hub для macOS (.app + .dmg).

Сборка выполняется только на macOS: installers/macos/build_macos.command.
"""

import os

APP_NAME = "Chat Hub"
# В PyInstaller 6 SPECPATH — это каталог спецификации, но в старых версиях
# это был путь к файлу .spec. Поддерживаем оба варианта.
_SPEC_PATH = os.path.abspath(SPECPATH)
SPEC_DIR = (
    _SPEC_PATH if os.path.isdir(_SPEC_PATH) else os.path.dirname(_SPEC_PATH)
)
ROOT = os.path.abspath(os.path.join(SPEC_DIR, "..", ".."))
SRC = os.path.join(ROOT, "src")
ASSETS = os.path.join(ROOT, "assets")

VERSION = "unknown"
version_path = os.path.join(ROOT, "VERSION")
try:
    with open(version_path, "r", encoding="utf-8") as version_file:
        VERSION = version_file.read().strip() or "unknown"
except OSError:
    pass

icon_path = os.path.join(ROOT, "build", "chathub.icns")
icon_arg = icon_path if os.path.exists(icon_path) else None

hidden_imports = [
    "ui_kde",
    "ui_desktop",
    "updater",
    "autostart",
]

datas = [
    (version_path, "."),
    (os.path.join(ASSETS, "chathub.png"), "."),
    (os.path.join(ROOT, "build", "GUIDE.md"), "."),
]

a = Analysis(
    [os.path.join(SRC, "app.py")],
    pathex=[SRC],
    binaries=[],
    datas=datas,
    hiddenimports=hidden_imports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["PySide6"],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name=APP_NAME,
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch="arm64",
    codesign_identity=None,
    entitlements_file=None,
    icon=icon_arg,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name=APP_NAME,
)

app = BUNDLE(
    coll,
    name=APP_NAME + ".app",
    icon=icon_arg,
    bundle_identifier="ru.chathub.desktop",
    info_plist={
        "CFBundleDisplayName": APP_NAME,
        "CFBundleShortVersionString": VERSION,
        "CFBundleVersion": VERSION,
        "NSMicrophoneUsageDescription": "Chat Hub использует микрофон для звонков в Телемосте и MAX.",
        "NSCameraUsageDescription": "Chat Hub использует камеру для видеозвонков в Телемосте и MAX.",
        "NSScreenCaptureUsageDescription": "Chat Hub использует демонстрацию экрана в звонках.",
        "LSMinimumSystemVersion": "12.0",
        "NSHighResolutionCapable": True,
    },
)
