# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller-Spec fuer das macOS .app-Bundle (SSHCnfgr.app).

Buendelt Python, PySide6/Qt6 und Textual/Click in ein eigenstaendiges macOS-Bundle:
- Doppelklick auf SSHCnfgr.app startet die Qt6-GUI.
- CLI & TUI stehen ueber SSHCnfgr.app/Contents/MacOS/SSHCnfgr (oder Symlink `sshcnfgr`) bereit.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_submodules

ROOT_DIR = Path(SPECPATH).resolve().parent.parent
SRC_DIR = ROOT_DIR / "src"
ASSETS_DIR = SRC_DIR / "sshcnfgr" / "assets"
ICON_STAGE_DIR = ROOT_DIR / "build" / "macos" / "icons"

sys.path.insert(0, str(SRC_DIR))
from sshcnfgr import __version__ as APP_VERSION  # noqa: E402

ICNS_FILE = ICON_STAGE_DIR / "sshcnfgr.icns"
PNG_FILE = ICON_STAGE_DIR / "sshcnfgr.png"
SVG_FILE = ASSETS_DIR / "sshcnfgr.svg"

datas: list[tuple[str, str]] = [
    (str(SRC_DIR / "sshcnfgr" / "tui.tcss"), "sshcnfgr"),
    (str(SVG_FILE), "sshcnfgr/assets"),
]
if PNG_FILE.exists():
    datas.append((str(PNG_FILE), "sshcnfgr/assets"))

hiddenimports = collect_submodules("sshcnfgr")
icon_arg = str(ICNS_FILE) if ICNS_FILE.exists() else None
codesign_identity = os.environ.get("CODESIGN_IDENTITY") or None
entitlements_file = (
    str(ROOT_DIR / "packaging" / "macos" / "entitlements.plist")
    if codesign_identity
    else None
)

a = Analysis(
    [str(ROOT_DIR / "packaging" / "macos" / "entry.py")],
    pathex=[str(SRC_DIR)],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="SSHCnfgr",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=codesign_identity,
    entitlements_file=entitlements_file,
    icon=icon_arg,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="SSHCnfgr",
)
app = BUNDLE(
    coll,
    name="SSHCnfgr.app",
    icon=icon_arg,
    bundle_identifier="de.tbaer.sshcnfgr",
    version=APP_VERSION,
    info_plist={
        "CFBundleName": "SSHCnfgr",
        "CFBundleDisplayName": "SSHCnfgr",
        "CFBundleIdentifier": "de.tbaer.sshcnfgr",
        "CFBundleShortVersionString": APP_VERSION,
        "CFBundleVersion": APP_VERSION,
        "LSApplicationCategoryType": "public.app-category.developer-tools",
        "LSMinimumSystemVersion": "12.0",
        "NSHighResolutionCapable": True,
        "NSPrincipalClass": "NSApplication",
    },
)
