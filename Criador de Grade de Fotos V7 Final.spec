# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path
from PyInstaller.utils.hooks import collect_all

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "Cria a Grade de Fotos V7 Final.py"

datas = []
for filename in ("Icone.ico", "Icone.png", "credentials.json"):
    path = ROOT / filename
    if path.is_file():
        datas.append((str(path), "."))

binaries = []
hiddenimports = []
for package in (
    "ttkbootstrap",
    "reportlab",
    "google_auth_oauthlib",
    "googleapiclient",
    "google.auth",
    "google_auth_httplib2",
):
    tmp_ret = collect_all(package)
    datas += tmp_ret[0]
    binaries += tmp_ret[1]
    hiddenimports += tmp_ret[2]

a = Analysis(
    [str(SOURCE)], pathex=[str(ROOT)], binaries=binaries, datas=datas,
    hiddenimports=hiddenimports, hookspath=[], hooksconfig={}, runtime_hooks=[],
    excludes=[], noarchive=False, optimize=0,
)
pyz = PYZ(a.pure)
icon_path = ROOT / "Icone.ico"
exe = EXE(
    pyz, a.scripts, a.binaries, a.datas, [],
    name="Criador de Grade de Fotos V7 Final",
    debug=False, bootloader_ignore_signals=False, strip=False, upx=False,
    upx_exclude=[], runtime_tmpdir=None, console=False,
    disable_windowed_traceback=False, argv_emulation=False, target_arch=None,
    codesign_identity=None, entitlements_file=None,
    icon=str(icon_path) if icon_path.is_file() else None,
)