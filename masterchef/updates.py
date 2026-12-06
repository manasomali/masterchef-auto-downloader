"""Atualizações: yt-dlp (só no executável) e aviso de nova versão do programa.

O YouTube muda com frequência e o yt-dlp acompanha com versões novas quase toda semana. Pelo
código-fonte, ele é atualizado com `atualizar-yt-dlp.bat`. No executável não há pip: o programa
baixa a versão "zipimport" oficial do yt-dlp (um .zip com o código Python), confere o SHA-256
publicado no mesmo release e passa a importá-la no lugar da versão que veio embutida.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import importlib
import json
import re
import ssl
import sys
import urllib.request
import zipfile
from pathlib import Path
from typing import Callable

from . import __version__
from .paths import DATA_DIR, FROZEN

YTDLP_DIR = DATA_DIR / "yt-dlp"
YTDLP_ZIP = YTDLP_DIR / "yt-dlp.zip"
CHECK_FILE = YTDLP_DIR / "verificacao.json"
YTDLP_RELEASE = "https://github.com/yt-dlp/yt-dlp/releases/latest/download/"
YTDLP_API = "https://api.github.com/repos/yt-dlp/yt-dlp/releases/latest"
APP_REPO = "manasomali/masterchef-auto-downloader"
APP_API = f"https://api.github.com/repos/{APP_REPO}/releases/latest"
APP_RELEASES = f"https://github.com/{APP_REPO}/releases/latest"
CHECK_EVERY = dt.timedelta(hours=12)


def load_yt_dlp():
    """Importa o yt-dlp, preferindo a versão atualizada baixada pelo programa.
    Se ela não carregar, apaga o arquivo e usa a que veio com o executável."""
    zip_path = str(YTDLP_ZIP)
    if FROZEN and YTDLP_ZIP.exists():
        sys.path.insert(0, zip_path)
    try:
        return importlib.import_module("yt_dlp")
    except Exception:  # noqa: BLE001
        if zip_path not in sys.path:
            raise
        sys.path.remove(zip_path)
        for name in [m for m in sys.modules if m == "yt_dlp" or m.startswith("yt_dlp.")]:
            del sys.modules[name]
        try:
            YTDLP_ZIP.unlink()
        except OSError:
            pass
        return importlib.import_module("yt_dlp")


def _version_tuple(v: str) -> tuple[int, ...]:
    return tuple(int(x) for x in re.findall(r"\d+", v))


def _ssl_context() -> ssl.SSLContext:
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        return ssl.create_default_context()


def _get(url: str, timeout: int = 30) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "masterchef-auto-downloader",
                                               "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=timeout, context=_ssl_context()) as r:
        return r.read()


def ytdlp_version() -> str:
    try:
        from yt_dlp.version import __version__ as v
        return v
    except ImportError:
        return "?"


def _due() -> bool:
    try:
        last = dt.datetime.fromisoformat(json.loads(CHECK_FILE.read_text(encoding="utf-8"))["checked"])
    except (OSError, ValueError, KeyError):
        return True
    return dt.datetime.now() - last >= CHECK_EVERY


def _mark_checked() -> None:
    YTDLP_DIR.mkdir(parents=True, exist_ok=True)
    CHECK_FILE.write_text(json.dumps({"checked": dt.datetime.now().isoformat(timespec="seconds")}),
                          encoding="utf-8")


def update_yt_dlp(log: Callable[[str], None], force: bool = False) -> str | None:
    """Baixa o yt-dlp mais novo, se houver. Devolve a versão baixada (que passa a valer quando o
    programa for aberto de novo) ou None. Só faz algo no executável."""
    if not FROZEN or not (force or _due()):
        return None
    current = ytdlp_version()
    latest = json.loads(_get(YTDLP_API))["tag_name"]
    _mark_checked()
    downloaded = _downloaded_version()
    if _version_tuple(latest) <= _version_tuple(max(current, downloaded or "0", key=_version_tuple)):
        return None

    log(f"Baixando o yt-dlp {latest} (versão atual: {current})...")
    sums = _get(YTDLP_RELEASE + "SHA2-256SUMS").decode("utf-8", "replace")
    expected = next((ln.split()[0] for ln in sums.splitlines()
                     if ln.split() and ln.split()[-1] == "yt-dlp"), None)
    data = _get(YTDLP_RELEASE + "yt-dlp", timeout=120)
    if not expected or hashlib.sha256(data).hexdigest() != expected.lower():
        raise OSError("o arquivo baixado do yt-dlp não confere com o SHA-256 publicado")

    YTDLP_DIR.mkdir(parents=True, exist_ok=True)
    tmp = YTDLP_ZIP.with_suffix(".tmp")
    tmp.write_bytes(data)
    if _zip_version(tmp) is None:
        tmp.unlink()
        raise OSError("o arquivo baixado do yt-dlp não é válido")
    tmp.replace(YTDLP_ZIP)
    return latest


def _zip_version(path: Path) -> str | None:
    try:
        with zipfile.ZipFile(path) as z:
            if "yt_dlp/__init__.py" not in z.namelist():
                return None
            src = z.read("yt_dlp/version.py").decode("utf-8", "replace")
    except (OSError, KeyError, zipfile.BadZipFile):
        return None
    m = re.search(r"^__version__\s*=\s*['\"]([^'\"]+)", src, re.MULTILINE)
    return m.group(1) if m else None


def _downloaded_version() -> str | None:
    return _zip_version(YTDLP_ZIP) if YTDLP_ZIP.exists() else None


def newer_app_version() -> str | None:
    """Versão mais nova do programa publicada no GitHub, se for mais nova que esta."""
    try:
        tag = json.loads(_get(APP_API, timeout=15))["tag_name"]
    except Exception:  # noqa: BLE001  (sem internet, sem releases, limite da API...)
        return None
    return tag.lstrip("vV") if _version_tuple(tag) > _version_tuple(__version__) else None
