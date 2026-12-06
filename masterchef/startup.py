"""Integração com o Windows: iniciar junto com o sistema (HKCU\\...\\Run) e atalho na
área de trabalho."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from .core import APP_DIR, NO_WINDOW
from .paths import FROZEN

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
VALUE_NAME = "MasterChefAutoDownloader"
SHORTCUT_NAME = "MasterChef Auto Downloader.lnk"


def _pythonw() -> Path:
    """pythonw.exe abre o programa sem janela de console."""
    exe = Path(sys.executable)
    pythonw = exe.with_name("pythonw.exe")
    return pythonw if pythonw.exists() else exe


def launch_target() -> tuple[Path, str]:
    """Programa a abrir e seus argumentos: o executável, ou o pythonw.exe com o script."""
    if FROZEN:
        return Path(sys.executable), ""
    return _pythonw(), '"' + str(APP_DIR / "masterchef.pyw") + '"'


def _command() -> str:
    exe, args = launch_target()
    return " ".join(x for x in (f'"{exe}"', args, "--minimizado") if x)


def is_enabled() -> bool:
    if sys.platform != "win32":
        return False
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            winreg.QueryValueEx(k, VALUE_NAME)
            return True
    except OSError:
        return False


def set_enabled(enabled: bool) -> None:
    if sys.platform != "win32":
        raise OSError("Disponível apenas no Windows")
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
        if enabled:
            winreg.SetValueEx(k, VALUE_NAME, 0, winreg.REG_SZ, _command())
        else:
            try:
                winreg.DeleteValue(k, VALUE_NAME)
            except FileNotFoundError:
                pass


def _ps_quote(value) -> str:
    return "'" + str(value).replace("'", "''") + "'"


def create_desktop_shortcut(icon: Path | None = None) -> Path:
    """Cria (ou atualiza) o atalho do programa na área de trabalho do usuário.
    Usa a pasta real da área de trabalho, que pode estar no OneDrive."""
    if sys.platform != "win32":
        raise OSError("Disponível apenas no Windows")
    target, arguments = launch_target()
    icon_location = f"{icon},0"
    lines = [
        "[Console]::OutputEncoding = [Text.Encoding]::UTF8",
        "$desk = [Environment]::GetFolderPath('Desktop')",
        f"$path = Join-Path $desk {_ps_quote(SHORTCUT_NAME)}",
        "$lnk = (New-Object -ComObject WScript.Shell).CreateShortcut($path)",
        f"$lnk.TargetPath = {_ps_quote(target)}",
        f"$lnk.Arguments = {_ps_quote(arguments)}",
        f"$lnk.WorkingDirectory = {_ps_quote(APP_DIR)}",
        "$lnk.Description = 'Baixa automaticamente os episódios do MasterChef do YouTube'",
    ]
    if icon and Path(icon).exists():
        lines.append(f"$lnk.IconLocation = {_ps_quote(icon_location)}")
    lines += ["$lnk.Save()", "Write-Output $path"]
    r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", "; ".join(lines)],
                       capture_output=True, encoding="utf-8", errors="replace",
                       creationflags=NO_WINDOW)
    if r.returncode != 0:
        raise OSError((r.stderr or r.stdout).strip() or "falha ao criar o atalho")
    return Path(r.stdout.strip().splitlines()[-1])
