"""Lógica principal: listar vídeos do canal, identificar partes de episódios,
baixar com yt-dlp e juntar as partes com ffmpeg."""

from __future__ import annotations

import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from .paths import APP_DIR, DATA_DIR, bundled  # noqa: F401  (APP_DIR é usado via core)
from .updates import load_yt_dlp

yt_dlp = load_yt_dlp()

CONFIG_FILE = DATA_DIR / "config.json"
STATE_FILE = DATA_DIR / "estado.json"
LOG_FILE = DATA_DIR / "masterchef.log"

CHANNEL_URL = "https://www.youtube.com/@MasterChefBrasilOficial/videos"
BRT = dt.timezone(dt.timedelta(hours=-3), "BRT")

# "EP. 09: 1/5 - TÍTULO | ..."  (MasterChef Profissionais)
# "EP. 16 - 1/5: TÍTULO! | ..." (MasterChef Brasil)
PART_RE = re.compile(
    r"^\s*EP\.?\s*(?P<ep>\d+)\s*[:\-–]\s*(?P<part>\d+)\s*/\s*(?P<total>\d+)\s*[:\-–]?\s*(?P<name>[^|]*)",
    re.IGNORECASE,
)
SEASON_RE = re.compile(r"\bTEMP(?:ORADA)?\.?\s*(\d+)", re.IGNORECASE)
SHOW_RE = re.compile(r"MASTERCHEF\s+([^\|]+?)\s*$", re.IGNORECASE)

SHOWS = {
    "PROFISSIONAIS": "MasterChef Profissionais",
    "BRASIL": "MasterChef Brasil",
}
OTHER_SHOWS = "Outros"

QUALITIES = {
    "Melhor disponível": None,
    "1080p": 1080,
    "720p": 720,
    "480p": 480,
}

INVALID_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


EMOJI_RE = re.compile("[\U0001F000-\U0001FAFF☀-➿️]")
SMALL_WORDS = {"a", "à", "ao", "aos", "as", "às", "com", "da", "das", "de", "do", "dos", "e",
               "em", "na", "nas", "no", "nos", "o", "os", "ou", "para", "pela", "pelo", "por",
               "sob", "um", "uma"}
MAX_SCAN = 3000


def nice_title(text: str) -> str:
    """'DUELOS COM CAFÉ E REPRODUÇÃO MICHELIN' -> 'Duelos com Café e Reprodução Michelin'."""
    words = EMOJI_RE.sub("", text).split()
    out = []
    for i, w in enumerate(words):
        lw = w.lower()
        out.append(lw if i and lw in SMALL_WORDS else lw[:1].upper() + lw[1:])
    return " ".join(out)


def safe_name(text: str) -> str:
    text = INVALID_CHARS.sub("", text).strip().rstrip(".")
    return re.sub(r"\s+", " ", text)[:150]


# ---------------------------------------------------------------- config/estado

DEFAULT_CONFIG = {
    "output_dir": str(Path.home() / "Videos" / "MasterChef"),
    "quality": "1080p",
    "merge_parts": True,
    "delete_parts_after_merge": False,
    "speed_enabled": False,
    "speed": 1.25,
    "appearance": "dark",
    "from_date": (dt.date.today() - dt.timedelta(days=7)).isoformat(),
    "auto_enabled": True,
    "check_interval_min": 30,
    # dias em que a verificação automática roda (0 = segunda ... 6 = domingo).
    # Quarta é o dia em que o episódio de terça sai; quinta serve de repescagem.
    "auto_weekdays": [2, 3],
    "only_complete": True,
    "shows": {"MasterChef Profissionais": True, "MasterChef Brasil": False, OTHER_SHOWS: False},
    "scan_limit": 150,
    "start_minimized": False,
    "ffmpeg_path": "",
}


def _read_json(path: Path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def _write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


def load_config() -> dict:
    cfg = json.loads(json.dumps(DEFAULT_CONFIG))
    saved = _read_json(CONFIG_FILE, {})
    for k, v in saved.items():
        if k == "shows" and isinstance(v, dict):
            cfg["shows"].update(v)
        elif k in cfg:
            cfg[k] = v
    return cfg


def save_config(cfg: dict) -> None:
    _write_json(CONFIG_FILE, cfg)


class State:
    """Guarda o que já foi baixado/juntado e um cache de datas de publicação."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        data = _read_json(STATE_FILE, {})
        self.timestamps: dict[str, int] = data.get("timestamps", {})
        self.downloaded: dict[str, str] = data.get("downloaded", {})  # video_id -> arquivo
        self.merged: dict[str, str] = data.get("merged", {})  # chave episódio -> arquivo
        self.last_check: str | None = data.get("last_check")
        self.part_speed: dict[str, float] = data.get("part_speed", {})  # partes já aceleradas

    def save(self) -> None:
        with self._lock:
            _write_json(STATE_FILE, {
                "timestamps": self.timestamps,
                "downloaded": self.downloaded,
                "merged": self.merged,
                "last_check": self.last_check,
                "part_speed": self.part_speed,
            })

    def part_file(self, video_id: str) -> Path | None:
        p = self.downloaded.get(video_id)
        return Path(p) if p and Path(p).exists() else None

    def merged_file(self, key: str) -> Path | None:
        p = self.merged.get(key)
        return Path(p) if p and Path(p).exists() else None


# ---------------------------------------------------------------- modelo

@dataclass
class Part:
    video_id: str
    title: str
    part: int
    total: int

    @property
    def url(self) -> str:
        return f"https://www.youtube.com/watch?v={self.video_id}"


@dataclass
class Episode:
    show: str
    season: int
    number: int
    name: str
    total: int
    parts: dict[int, Part] = field(default_factory=dict)
    timestamp: int | None = None

    @property
    def key(self) -> str:
        return f"{self.show}|T{self.season:02d}|E{self.number:02d}"

    @property
    def label(self) -> str:
        return f"{self.show} T{self.season:02d}E{self.number:02d}"

    @property
    def complete(self) -> bool:
        return all(i in self.parts for i in range(1, self.total + 1))

    @property
    def date(self) -> dt.date | None:
        if self.timestamp is None:
            return None
        return dt.datetime.fromtimestamp(self.timestamp, BRT).date()

    @property
    def folder_name(self) -> str:
        return safe_name(f"{self.show} - Temporada {self.season:02d}")

    @property
    def base_name(self) -> str:
        return safe_name(f"{self.label} - {nice_title(self.name)}" if self.name else self.label)

    def sorted_parts(self) -> list[Part]:
        return [self.parts[i] for i in sorted(self.parts)]


def parse_title(title: str) -> tuple[str, int, int, int, int, str] | None:
    """Retorna (programa, temporada, episódio, parte, total, nome) ou None."""
    m = PART_RE.match(title)
    if not m:
        return None
    segments = [s.strip() for s in title.split("|")]
    show = OTHER_SHOWS
    sm = SHOW_RE.search(segments[-1]) if segments else None
    if sm:
        suffix = sm.group(1).strip().upper()
        show = SHOWS.get(suffix, f"MasterChef {suffix.title()}")
    season_m = SEASON_RE.search(title)
    season = int(season_m.group(1)) if season_m else 0
    name = EMOJI_RE.sub("", m.group("name")).strip(" -–:!").strip()
    return show, season, int(m.group("ep")), int(m.group("part")), int(m.group("total")), name


def show_enabled(show: str, shows_cfg: dict) -> bool:
    if show in shows_cfg:
        return bool(shows_cfg[show])
    return bool(shows_cfg.get(OTHER_SHOWS, False))


# ---------------------------------------------------------------- yt-dlp

Logger = Callable[[str], None]


class _YdlLogger:
    def __init__(self, log: Logger) -> None:
        self.log = log

    def debug(self, msg: str) -> None:
        if msg.startswith("[download] Destination") or msg.startswith("[Merger]"):
            self.log(msg)

    def info(self, msg: str) -> None:
        pass

    def warning(self, msg: str) -> None:
        if "Preferring \"pt\" translated" in msg:
            return
        self.log(f"Aviso: {msg}")

    def error(self, msg: str) -> None:
        self.log(f"Erro: {msg}")


def _js_runtimes() -> dict:
    """O yt-dlp precisa de um interpretador de JavaScript para o YouTube. O executável traz o
    Deno; pelo código-fonte, usa o Deno ou o Node.js instalado no computador."""
    deno = bundled("deno")
    return {"deno": {"path": deno}} if deno else {"deno": {}, "node": {}}


def _base_opts(log: Logger) -> dict:
    return {
        "quiet": True,
        "no_warnings": False,
        "logger": _YdlLogger(log),
        # força títulos em português (sem isso o YouTube pode devolver a tradução automática)
        "extractor_args": {"youtube": {"lang": ["pt"]}},
        "js_runtimes": _js_runtimes(),
        "http_headers": {"Accept-Language": "pt-BR,pt;q=0.9"},
    }


def find_ffmpeg(cfg: dict) -> str | None:
    custom = cfg.get("ffmpeg_path") or ""
    if custom and Path(custom).exists():
        return custom
    return bundled("ffmpeg") or shutil.which("ffmpeg")


NO_WINDOW = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
ENCODER_NAMES = {
    "h264_nvenc": "placa de vídeo NVIDIA (NVENC)",
    "h264_qsv": "Intel Quick Sync",
    "h264_amf": "placa de vídeo AMD",
    "libx264": "processador (libx264)",
}
_encoder_cache: dict[str, str] = {}


def pick_encoder(ffmpeg: str) -> str:
    """Usa o codificador da placa de vídeo se funcionar; senão, o processador."""
    if ffmpeg in _encoder_cache:
        return _encoder_cache[ffmpeg]
    chosen = "libx264"
    for enc in ("h264_nvenc", "h264_qsv", "h264_amf"):
        try:
            r = subprocess.run([ffmpeg, "-v", "error", "-f", "lavfi", "-i", "testsrc=s=640x360:d=0.5",
                                "-c:v", enc, "-f", "null", "-"], capture_output=True, timeout=30,
                               creationflags=NO_WINDOW)
        except (OSError, subprocess.TimeoutExpired):
            continue
        if r.returncode == 0:
            chosen = enc
            break
    _encoder_cache[ffmpeg] = chosen
    return chosen


def encoder_args(enc: str) -> list[str]:
    if enc == "h264_nvenc":
        return ["-c:v", "h264_nvenc", "-preset", "p5", "-rc", "vbr", "-cq", "23", "-b:v", "0"]
    if enc == "h264_qsv":
        return ["-c:v", "h264_qsv", "-global_quality", "23"]
    if enc == "h264_amf":
        return ["-c:v", "h264_amf", "-quality", "balanced", "-rc", "cqp", "-qp_i", "22", "-qp_p", "24"]
    return ["-c:v", "libx264", "-preset", "veryfast", "-crf", "21"]


def atempo_chain(factor: float) -> str:
    """atempo aceita no máximo 2.0 por filtro em versões antigas do ffmpeg."""
    parts = []
    while factor > 2.0:
        parts.append("atempo=2.0")
        factor /= 2.0
    while factor < 0.5:
        parts.append("atempo=0.5")
        factor /= 0.5
    parts.append(f"atempo={factor:g}")
    return ",".join(parts)


def speed_suffix(speed: float) -> str:
    return "" if abs(speed - 1) < 1e-3 else f" [{speed:g}x]"


def _ffprobe(ffmpeg: str, path: Path, *args: str) -> str | None:
    probe = Path(ffmpeg).with_name("ffprobe" + Path(ffmpeg).suffix)
    probe_s = str(probe) if probe.exists() else shutil.which("ffprobe")
    if not probe_s:
        return None
    try:
        r = subprocess.run([probe_s, "-v", "error", *args, "-of", "default=nw=1:nk=1", str(path)],
                           capture_output=True, text=True, timeout=60, creationflags=NO_WINDOW)
        return r.stdout.strip().splitlines()[0] if r.stdout.strip() else None
    except (OSError, subprocess.TimeoutExpired):
        return None


def media_duration(ffmpeg: str, path: Path) -> float | None:
    out = _ffprobe(ffmpeg, path, "-show_entries", "format=duration")
    try:
        return float(out) if out else None
    except ValueError:
        return None


def media_fps(ffmpeg: str, path: Path) -> str | None:
    """Taxa de quadros do vídeo original, ex.: '30/1' ou '30000/1001'."""
    out = _ffprobe(ffmpeg, path, "-select_streams", "v:0", "-show_entries", "stream=r_frame_rate")
    return out if out and re.fullmatch(r"\d+(/\d+)?", out) and not out.startswith("0") else None


THUMBS_DIR = DATA_DIR / "miniaturas"


def thumbnail(video_id: str) -> Path | None:
    """Miniatura do vídeo (guardada em cache) para mostrar na interface."""
    path = THUMBS_DIR / f"{video_id}.jpg"
    if path.exists():
        return path
    import urllib.request
    try:
        THUMBS_DIR.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(f"https://i.ytimg.com/vi/{video_id}/mqdefault.jpg", timeout=15) as r:
            path.write_bytes(r.read())
        return path
    except OSError:
        return None


class Cancelled(Exception):
    pass


class Downloader:
    def __init__(self, cfg: dict, state: State, log: Logger,
                 progress: Callable[[str, float | None], None] | None = None) -> None:
        self.cfg = cfg
        self.state = state
        self.log = log
        self.progress = progress or (lambda text, frac: None)
        self.cancel_event = threading.Event()
        # chamado com (episódio, arquivo/pasta) quando um episódio fica pronto
        self.on_episode_done: Callable[[Episode, Path], None] | None = None

    # ---------- listagem

    def scan(self, limit: int | None = None) -> tuple[list[Episode], int]:
        """Lista os episódios (agrupando partes) dos vídeos mais recentes do canal."""
        limit = limit or int(self.cfg.get("scan_limit", 150))
        self.log(f"Verificando os {limit} vídeos mais recentes do canal...")
        opts = _base_opts(self.log) | {"extract_flat": "in_playlist", "playlistend": limit}
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(CHANNEL_URL, download=False)
        entries = [e for e in (info or {}).get("entries") or [] if e]

        episodes: dict[str, Episode] = {}
        order: list[str] = []
        for e in entries:
            title = e.get("title") or ""
            parsed = parse_title(title)
            if not parsed:
                continue
            show, season, number, part, total, name = parsed
            key = f"{show}|T{season:02d}|E{number:02d}"
            ep = episodes.get(key)
            if ep is None:
                ep = Episode(show, season, number, name, total)
                episodes[key] = ep
                order.append(key)
            ep.total = max(ep.total, total)
            if part not in ep.parts:  # o canal lista do mais novo para o mais velho
                ep.parts[part] = Part(e["id"], title, part, total)
            if part == 1 and name:
                ep.name = name
        result = [episodes[k] for k in order]
        self.log(f"{len(result)} episódio(s) encontrados na listagem.")
        return result, len(entries)

    def fill_dates(self, episodes: list[Episode], from_date: dt.date | None) -> list[Episode]:
        """Descobre a data de publicação de cada episódio (do mais novo para o mais velho)
        e para quando encontra um anterior à data inicial."""
        out = []
        for ep in episodes:
            if self.cancel_event.is_set():
                raise Cancelled
            ep.timestamp = self._episode_timestamp(ep)
            out.append(ep)
            if from_date and ep.date and ep.date < from_date:
                break  # os seguintes são ainda mais antigos
        self.state.save()
        return out

    def _episode_timestamp(self, ep: Episode) -> int | None:
        part = ep.parts.get(1) or ep.sorted_parts()[0]
        cached = self.state.timestamps.get(part.video_id)
        if cached:
            return cached
        self.progress(f"Consultando data de {ep.label}...", None)
        opts = _base_opts(self.log) | {"skip_download": True}
        try:
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(part.url, download=False, process=False)
        except Exception as exc:  # noqa: BLE001
            self.log(f"Não foi possível obter a data de {ep.label}: {exc}")
            return None
        ts = info.get("timestamp") or info.get("release_timestamp")
        if not ts and info.get("upload_date"):
            d = dt.datetime.strptime(info["upload_date"], "%Y%m%d").replace(tzinfo=dt.timezone.utc)
            ts = int(d.timestamp())
        if ts:
            self.state.timestamps[part.video_id] = int(ts)
        return int(ts) if ts else None

    def find_episodes(self, from_date: dt.date | None, limit: int | None = None) -> list[Episode]:
        """Lista episódios publicados a partir de from_date. O canal publica muitos cortes
        por dia, então a busca vai ficando mais funda até chegar antes dessa data."""
        limit = limit or int(self.cfg.get("scan_limit", 150))
        while True:
            found, n_entries = self.scan(limit)
            eps = [e for e in found if show_enabled(e.show, self.cfg["shows"])]
            eps = self.fill_dates(eps, from_date)
            reached = (from_date is None or n_entries < limit
                       or any(e.date and e.date < from_date for e in eps))
            if reached or limit >= MAX_SCAN:
                break
            limit = min(limit * 2, MAX_SCAN)
        if from_date:
            eps = [e for e in eps if e.date is None or e.date >= from_date]
        return eps

    # ---------- status

    def episode_status(self, ep: Episode) -> str:
        if self.state.merged_file(ep.key):
            return "Concluído (juntado)"
        have = sum(1 for p in ep.parts.values() if self.state.part_file(p.video_id))
        if have == ep.total:
            return "Concluído (partes)" if not self.cfg["merge_parts"] else "Baixado, falta juntar"
        if not ep.complete:
            return f"Aguardando partes ({len(ep.parts)}/{ep.total} no YouTube)"
        if have:
            return f"Parcial ({have}/{ep.total} baixadas)"
        return "Pendente"

    def needs_work(self, ep: Episode) -> bool:
        if self.state.merged_file(ep.key):
            return False
        have_all = all(self.state.part_file(p.video_id) for p in ep.parts.values()) and ep.complete
        if have_all:
            return bool(self.cfg["merge_parts"])
        if self.cfg.get("only_complete", True) and not ep.complete:
            return False
        return True

    # ---------- download

    def _format(self) -> str:
        h = QUALITIES.get(self.cfg.get("quality"), None)
        lim = f"[height<={h}]" if h else ""
        # prioriza H.264 + AAC (mp4/m4a) para que todas as partes tenham o mesmo codec
        # e possam ser juntadas sem recodificar
        return (f"bv*[vcodec^=avc1]{lim}+ba[ext=m4a]/"
                f"bv*[ext=mp4]{lim}+ba[ext=m4a]/"
                f"bv*{lim}+ba/b{lim}/b")

    def download_episode(self, ep: Episode) -> None:
        out_dir = Path(self.cfg["output_dir"]) / ep.folder_name
        parts_dir = out_dir / "partes" if self.cfg["merge_parts"] else out_dir
        parts_dir.mkdir(parents=True, exist_ok=True)
        ffmpeg = find_ffmpeg(self.cfg)
        if not ffmpeg:
            self.log("Aviso: ffmpeg não encontrado. Vídeo e áudio podem vir em qualidade baixa e "
                     "não será possível juntar as partes.")

        for part in ep.sorted_parts():
            if self.cancel_event.is_set():
                raise Cancelled
            if self.state.part_file(part.video_id):
                continue
            self.log(f"Baixando {ep.label} parte {part.part}/{ep.total}...")
            target = parts_dir / f"{ep.base_name} - Parte {part.part} de {ep.total}.%(ext)s"
            final_path: dict[str, str] = {}

            def hook(d, part=part):
                if self.cancel_event.is_set():
                    raise Cancelled
                if d["status"] == "downloading":
                    total = d.get("total_bytes") or d.get("total_bytes_estimate")
                    frac = (d.get("downloaded_bytes", 0) / total) if total else None
                    speed = d.get("_speed_str", "").strip()
                    self.progress(f"{ep.label} parte {part.part}/{ep.total} {speed}", frac)

            def pp_hook(d):
                if d["status"] == "finished":
                    fp = d.get("info_dict", {}).get("filepath")
                    if fp:
                        final_path["path"] = fp

            opts = _base_opts(self.log) | {
                "format": self._format(),
                "outtmpl": str(target),
                "merge_output_format": "mp4",
                "progress_hooks": [hook],
                "postprocessor_hooks": [pp_hook],
                "noplaylist": True,
                "continuedl": True,
                "retries": 10,
                "fragment_retries": 10,
                "windowsfilenames": True,
            }
            if ffmpeg:
                opts["ffmpeg_location"] = ffmpeg
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(part.url, download=True)
                path = final_path.get("path") or ydl.prepare_filename(info)
            if not Path(path).exists():
                mp4 = Path(path).with_suffix(".mp4")
                path = str(mp4) if mp4.exists() else path
            speed = self.target_speed()
            if not self.cfg["merge_parts"] and speed != 1:
                path = str(self._speed_part(Path(path), part.video_id, speed))
            self.state.downloaded[part.video_id] = str(Path(path).resolve())
            ts = info.get("timestamp")
            if ts and part.video_id not in self.state.timestamps:
                self.state.timestamps[part.video_id] = int(ts)
            self.state.save()
            self.log(f"OK: {Path(path).name}")

        if self.cfg["merge_parts"] and ep.complete:
            self.merge_episode(ep, out_dir)
        elif ep.complete and self.on_episode_done:
            self.on_episode_done(ep, parts_dir)

    # ---------- velocidade

    def target_speed(self) -> float:
        if not self.cfg.get("speed_enabled"):
            return 1.0
        try:
            s = float(self.cfg.get("speed", 1.25))
        except (TypeError, ValueError):
            return 1.0
        return s if 0.5 <= s <= 4 else 1.0

    def _speed_part(self, path: Path, video_id: str, speed: float) -> Path:
        """Acelera uma parte avulsa (quando não está juntando as partes)."""
        ffmpeg = find_ffmpeg(self.cfg)
        if not ffmpeg or abs(speed - 1) < 1e-3:
            return path
        out = path.with_name(path.stem + speed_suffix(speed) + ".mp4")
        dur = media_duration(ffmpeg, path)
        label = f"Acelerando {path.stem[-14:]} para {speed:g}x"
        self.log(label + "...")
        if self._encode(ffmpeg, [path], out, speed, dur / speed if dur else None, label):
            path.unlink(missing_ok=True)
            self.state.part_speed[video_id] = speed
            return out
        self.log("Não foi possível acelerar; a parte original foi mantida.")
        return path

    # ---------- juntar

    def merge_episode(self, ep: Episode, out_dir: Path | None = None) -> Path | None:
        ffmpeg = find_ffmpeg(self.cfg)
        if not ffmpeg:
            self.log("ffmpeg não encontrado; não é possível juntar as partes.")
            return None
        files = [self.state.part_file(p.video_id) for p in ep.sorted_parts()]
        if not ep.complete or any(f is None for f in files):
            self.log(f"{ep.label}: ainda faltam partes para juntar.")
            return None
        out_dir = out_dir or Path(self.cfg["output_dir"]) / ep.folder_name
        out_dir.mkdir(parents=True, exist_ok=True)

        target = self.target_speed()
        already = self.state.part_speed.get(ep.sorted_parts()[0].video_id, 1.0)
        factor = target / already  # partes já aceleradas não são aceleradas de novo
        output = out_dir / f"{ep.base_name}{speed_suffix(target)}.mp4"
        label = f"Juntando {ep.label}"
        if abs(factor - 1) >= 1e-3:
            label += f" e acelerando para {target:g}x"
        self.log(f"{label} ({len(files)} partes)...")
        self.progress(label + "...", None)

        list_file = out_dir / f".{ep.base_name}.concat.txt"
        with open(list_file, "w", encoding="utf-8") as f:
            for p in files:
                escaped = str(p).replace("'", "'\\''")
                f.write(f"file '{escaped}'\n")
        try:
            ok = False
            if abs(factor - 1) < 1e-3:
                ok = self._run_ffmpeg([ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
                                       "-f", "concat", "-safe", "0", "-i", str(list_file),
                                       "-c", "copy", "-movflags", "+faststart", str(output)])
                if not ok:
                    self.log("Cópia direta falhou (codecs diferentes); recodificando...")
            if not ok:
                durs = [media_duration(ffmpeg, p) for p in files]
                total = sum(durs) / factor if all(durs) else None
                ok = self._encode(ffmpeg, files, output, factor, total, label)
        except Cancelled:
            output.unlink(missing_ok=True)
            raise
        finally:
            list_file.unlink(missing_ok=True)
        if not ok:
            self.log(f"Falha ao juntar {ep.label}.")
            output.unlink(missing_ok=True)
            return None

        self.state.merged[ep.key] = str(output.resolve())
        self.state.save()
        self.log(f"Episódio completo: {output}")
        if self.on_episode_done:
            self.on_episode_done(ep, output)
        if self.cfg.get("delete_parts_after_merge"):
            for p in files:
                try:
                    p.unlink()
                except OSError:
                    pass
            try:
                (out_dir / "partes").rmdir()
            except OSError:
                pass
        return output

    def _encode(self, ffmpeg: str, files: list[Path], output: Path, factor: float,
                total_s: float | None, label: str) -> bool:
        """Junta (e opcionalmente acelera) recodificando, de preferência na placa de vídeo."""
        n = len(files)
        inputs: list[str] = []
        for p in files:
            inputs += ["-i", str(p)]
        filt = "".join(f"[{i}:v:0][{i}:a:0]" for i in range(n)) + f"concat=n={n}:v=1:a=1[v][a]"
        # sem fixar o fps o ffmpeg sai em 25 fps e descarta quadros (vídeo "travado")
        fps = media_fps(ffmpeg, files[0]) or "30"
        if abs(factor - 1) >= 1e-3:
            filt += f";[v]setpts=PTS/{factor:g},fps={fps}[vo];[a]{atempo_chain(factor)}[ao]"
            vmap, amap = "[vo]", "[ao]"
        else:
            filt += f";[v]fps={fps}[vo]"
            vmap, amap = "[vo]", "[a]"
        enc = pick_encoder(ffmpeg)
        self.log(f"Codificando com {ENCODER_NAMES.get(enc, enc)}...")
        cmd = [ffmpeg, "-y", "-hide_banner", "-loglevel", "error", *inputs,
               "-filter_complex", filt, "-map", vmap, "-map", amap,
               *encoder_args(enc), "-pix_fmt", "yuv420p",
               "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(output)]
        try:
            return self._run_ffmpeg(cmd, total_s, label)
        except Cancelled:
            output.unlink(missing_ok=True)
            raise

    def _run_ffmpeg(self, cmd: list[str], total_s: float | None = None, label: str = "") -> bool:
        cmd = cmd[:1] + ["-progress", "pipe:1", "-nostats"] + cmd[1:]
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                                encoding="utf-8", errors="replace", creationflags=NO_WINDOW)
        errors: list[str] = []
        reader = threading.Thread(target=lambda: errors.extend(proc.stderr), daemon=True)
        reader.start()
        assert proc.stdout is not None
        for line in proc.stdout:
            if self.cancel_event.is_set():
                proc.kill()
                proc.wait()
                raise Cancelled
            if total_s and line.startswith("out_time_us="):
                try:
                    secs = int(line.split("=", 1)[1]) / 1e6
                except ValueError:
                    continue
                self.progress(label, max(0.0, min(1.0, secs / total_s)))
        proc.wait()
        reader.join(timeout=5)
        if proc.returncode != 0 and errors:
            self.log(errors[-1].strip())
        return proc.returncode == 0

    # ---------- ciclo completo

    def run_cycle(self, from_date: dt.date | None, limit: int | None = None,
                  only: list[Episode] | None = None) -> list[Episode]:
        """Procura episódios e baixa o que estiver pendente. Retorna a lista encontrada."""
        self.cancel_event.clear()
        eps = only if only is not None else self.find_episodes(from_date, limit)
        todo = [e for e in eps if self.needs_work(e)] if only is None else eps
        if not todo:
            self.log("Nada novo para baixar.")
        for ep in reversed(todo):  # do mais antigo para o mais novo
            if self.cancel_event.is_set():
                raise Cancelled
            try:
                self.download_episode(ep)
            except Cancelled:
                raise
            except Exception as exc:  # noqa: BLE001
                self.log(f"Erro ao baixar {ep.label}: {exc}")
        self.progress("", 0)
        return eps


WEEKDAY_NAMES = ["segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo"]


def next_check_time(now: dt.datetime, delay: dt.timedelta,
                    weekdays: list[int] | set[int]) -> dt.datetime | None:
    """Próxima verificação automática: daqui a `delay`, se cair num dia permitido;
    senão, logo no começo do próximo dia permitido. None se nenhum dia estiver marcado."""
    days = {int(d) % 7 for d in weekdays}
    if not days:
        return None
    candidate = now + delay
    if candidate.weekday() in days:
        return candidate
    for i in range(1, 8):
        day = (now + dt.timedelta(days=i)).date()
        if day.weekday() in days:
            start = dt.datetime.combine(day, dt.time(0, 1))
            if start > now:
                return start
    return None


def auto_cycle(dl: Downloader, from_date: dt.date | None) -> list[Episode]:
    """Verificação automática: só olha a partir da última verificação (menos 7 dias de
    margem), para não varrer o canal inteiro a cada vez."""
    since = from_date
    if dl.state.last_check:
        recent = dt.date.fromisoformat(dl.state.last_check) - dt.timedelta(days=7)
        since = max(since, recent) if since else recent
    eps = dl.run_cycle(since)
    dl.state.last_check = dt.date.today().isoformat()
    dl.state.save()
    return eps


def parse_date_br(text: str) -> dt.date | None:
    text = text.strip()
    if not text:
        return None
    for fmt in ("%d/%m/%Y", "%d/%m/%y", "%Y-%m-%d"):
        try:
            return dt.datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"Data inválida: {text!r} (use DD/MM/AAAA)")
