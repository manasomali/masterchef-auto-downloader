# Receita do PyInstaller para gerar dist\MasterChef\MasterChef.exe.
# Use instalador\build.ps1, que também baixa o ffmpeg e o Deno e monta o instalador.
import os
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_submodules

ROOT = Path(SPECPATH).parent
BUILD = ROOT / "build"

a = Analysis(
    [str(ROOT / "masterchef.pyw")],
    pathex=[str(ROOT)],
    datas=collect_data_files("customtkinter") + collect_data_files("yt_dlp_ejs"),
    hiddenimports=["pystray._win32", *collect_submodules("yt_dlp_ejs")],
    excludes=["pytest", "unittest", "pydoc_data", "test"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="MasterChef",
    console=bool(os.environ.get("MASTERCHEF_CONSOLE")),  # para depurar
    icon=str(BUILD / "icone.ico"),
    version=str(BUILD / "versao.txt"),
    upx=False,
)
coll = COLLECT(exe, a.binaries, a.datas, name="MasterChef", upx=False)
