"""Onde ficam o programa, os dados e os programas auxiliares (ffmpeg, Deno).

Rodando pelo código-fonte, tudo fica na pasta do projeto (dados em `dados\\`).
Rodando pelo executável (PyInstaller), o programa fica na pasta de instalação e os dados em
%LOCALAPPDATA%\\MasterChef Auto Downloader, que sobrevive a atualizações e desinstalação.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

APP_NAME = "MasterChef Auto Downloader"
FROZEN = bool(getattr(sys, "frozen", False))

if FROZEN:
    APP_DIR = Path(sys.executable).resolve().parent
    DATA_DIR = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local") / APP_NAME
else:
    APP_DIR = Path(__file__).resolve().parent.parent
    DATA_DIR = APP_DIR / "dados"

# ffmpeg, ffprobe e deno que acompanham o executável
BIN_DIR = APP_DIR / "bin"


def bundled(name: str) -> str | None:
    exe = BIN_DIR / (name + (".exe" if sys.platform == "win32" else ""))
    return str(exe) if exe.exists() else None
