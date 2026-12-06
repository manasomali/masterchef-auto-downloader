"""MasterChef Auto Downloader.

Uso:
  masterchef.pyw               abre a interface
  masterchef.pyw --minimizado  abre escondido (bandeja do sistema)
  masterchef.pyw --uma-vez     sem interface: verifica, baixa o que faltar e sai
                               (útil para o Agendador de Tarefas do Windows)
  masterchef.pyw --criar-atalho  cria o atalho do programa na área de trabalho e sai

No executável (MasterChef.exe) as opções são as mesmas.
"""

import os
import socket
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

# impede duas cópias do programa baixando ao mesmo tempo (a variável serve para testes)
LOCK_PORT = int(os.environ.get("MASTERCHEF_LOCK_PORT") or 47653)
# o instalador usa este nome para saber se o programa está aberto antes de atualizá-lo
MUTEX_NAME = "MasterChefAutoDownloader"
_mutex = None


def _single_instance(wait: float = 0):
    """wait: ao reiniciar, espera a cópia anterior terminar de fechar."""
    deadline = time.monotonic() + wait
    while True:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            s.bind(("127.0.0.1", LOCK_PORT))
            s.listen(1)
            break
        except OSError:
            s.close()
            if time.monotonic() >= deadline:
                return None
            time.sleep(0.5)
    if sys.platform == "win32":
        import ctypes
        global _mutex
        _mutex = ctypes.windll.kernel32.CreateMutexW(None, False, MUTEX_NAME)  # type: ignore[attr-defined]
    return s


def run_once() -> int:
    import datetime as dt
    from masterchef import core

    def log(msg: str) -> None:
        line = f"[{dt.datetime.now():%d/%m %H:%M:%S}] {msg}"
        if sys.stdout:
            print(line, flush=True)
        core.DATA_DIR.mkdir(parents=True, exist_ok=True)
        with open(core.LOG_FILE, "a", encoding="utf-8") as f:
            f.write(line + "\n")

    from masterchef import __version__, updates
    log(f"MasterChef Auto Downloader {__version__} · yt-dlp {updates.ytdlp_version()}")
    cfg = core.load_config()
    from_date = dt.date.fromisoformat(cfg["from_date"]) if cfg.get("from_date") else None
    core.auto_cycle(core.Downloader(cfg, core.State(), log), from_date)
    return 0


def create_shortcut() -> int:
    from masterchef import gui, startup

    if sys.stdout and hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        path = startup.create_desktop_shortcut(gui.ensure_icon_file())
    except OSError as exc:
        print(f"Não foi possível criar o atalho: {exc}")
        return 1
    print(f"Atalho criado: {path}")
    return 0


def main() -> int:
    args = {a.lower() for a in sys.argv[1:]}
    if "--criar-atalho" in args:  # não precisa da trava: funciona com o programa aberto
        return create_shortcut()
    lock = _single_instance(wait=20 if "--reiniciar" in args else 0)
    if lock is None:
        if "--uma-vez" in args:
            print("O programa já está aberto; ele mesmo fará os downloads.")
            return 1
        import tkinter as tk
        from tkinter import messagebox
        r = tk.Tk()
        r.withdraw()
        messagebox.showinfo("MasterChef Auto Downloader",
                            "O programa já está aberto (veja a bandeja do sistema).")
        return 1

    if "--uma-vez" in args:
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8")
        return run_once()

    from masterchef import gui
    gui.run(minimized="--minimizado" in args)
    return 0


if __name__ == "__main__":
    sys.exit(main())
