# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller-спецификация Chat Hub Setup.app для macOS.

Собирается installers/macos/build_macos.command после Chat Hub.app.
Payload (`Chat Hub.app`) копируется в Contents/Resources/payload уже после
сборки, чтобы PyInstaller не обходил тысячи файлов QtWebEngine.
"""

import os

APP_NAME = "Chat Hub Setup"
_SPEC_PATH = os.path.abspath(SPECPATH)
SPEC_DIR = (
    _SPEC_PATH if os.path.isdir(_SPEC_PATH) else os.path.dirname(_SPEC_PATH)
)
ROOT = os.path.abspath(os.path.join(SPEC_DIR, "..", ".."))

VERSION = "unknown"
version_path = os.path.join(ROOT, "VERSION")
try:
    with open(version_path, "r", encoding="utf-8") as version_file:
        VERSION = version_file.read().strip() or "unknown"
except OSError:
    pass

icon_path = os.path.join(ROOT, "build", "chathub.icns")
icon_arg = icon_path if os.path.exists(icon_path) else None

AUI = os.path.join(SPEC_DIR, "installer_macos.py")

a = Analysis(
    [AUI],
    pathex=[SPEC_DIR],
    binaries=[],
    datas=[
        (version_path, "."),
        (os.path.join(ROOT, "build", "GUIDE.md"), "."),
        (os.path.join(ROOT, "assets", "chathub.png"), "."),
    ],
    hiddenimports=["installer_gui"],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["PySide6", "PyQt6.QtWebEngineWidgets", "PyQt6.QtWebEngineCore"],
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
    bundle_identifier="ru.chathub.setup",
    info_plist={
        "CFBundleDisplayName": APP_NAME,
        "CFBundleShortVersionString": VERSION,
        "CFBundleVersion": VERSION,
        "LSMinimumSystemVersion": "12.0",
        "NSHighResolutionCapable": True,
    },
)
