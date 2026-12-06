"""Interface gráfica moderna (CustomTkinter)."""

from __future__ import annotations

import datetime as dt
import json
import os
import queue
import subprocess
import threading
import time
import tkinter as tk
import webbrowser
from pathlib import Path
from tkinter import filedialog, messagebox

import customtkinter as ctk
from PIL import Image, ImageDraw, ImageFont

from . import __version__, core, startup, updates
from .paths import FROZEN

try:  # ícone na bandeja do sistema (opcional)
    import pystray
except Exception:  # noqa: BLE001
    pystray = None

# ------------------------------------------------------------------ paleta (claro, escuro)

ACCENT = "#E0313F"
ACCENT_HOVER = "#C22433"
BG = ("#F3F3F6", "#0E0E11")
SIDEBAR = ("#FFFFFF", "#15151A")
CARD = ("#FFFFFF", "#1A1A20")
CARD_HOVER = ("#F7F7FA", "#202028")
FIELD = ("#F1F1F4", "#24242C")
BORDER = ("#E5E5EB", "#2A2A33")
TEXT = ("#17171C", "#F2F2F5")
MUTED = ("#6E6E7A", "#9B9BA8")
SECONDARY = ("#ECECF0", "#26262E")
SECONDARY_HOVER = ("#E0E0E6", "#30303A")
NAV_ACTIVE = ("#FDECEE", "#2A1519")

BADGES = {  # fundo, texto
    "ok": (("#DCFCE7", "#11291B"), ("#15803D", "#4ADE80")),
    "warn": (("#FEF3C7", "#2E2410"), ("#B45309", "#FBBF24")),
    "info": (("#DBEAFE", "#122036"), ("#1D4ED8", "#60A5FA")),
    "wait": (("#EEEEF2", "#25252D"), ("#52525B", "#A1A1AA")),
    "busy": (("#FDECEE", "#2E1418"), (ACCENT, "#FF6B76")),
}
SEG_DONE = ("#22C55E", "#22C55E")
SEG_AVAIL = ("#C9C9D2", "#4A4A55")
SEG_MISSING = ("#ECECF0", "#26262E")

INTERVALS = {"15 minutos": 15, "30 minutos": 30, "1 hora": 60, "2 horas": 120, "6 horas": 360}
SPEEDS = ["1.1x", "1.25x", "1.5x", "1.75x", "2x"]
QUICK_DATES = {"7 dias": 7, "30 dias": 30, "90 dias": 90}
APPEARANCE = {"Escuro": "dark", "Claro": "light", "Sistema": "system"}

# glifos da fonte Segoe MDL2 Assets (Windows 10/11)
G_VIDEO, G_SETTINGS, G_HISTORY = "", "", ""
G_DOWNLOAD, G_SEARCH, G_FOLDER, G_SYNC = "", "", "", ""


def font(size: int = 13, weight: str = "normal") -> ctk.CTkFont:
    return ctk.CTkFont(family="Segoe UI", size=size, weight=weight)


def _glyph_image(glyph: str, px: int, color: str) -> Image.Image | None:
    try:
        f = ImageFont.truetype("segmdl2.ttf", px)
    except OSError:
        return None
    img = Image.new("RGBA", (px, px), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    box = d.textbbox((0, 0), glyph, font=f)
    w, h = box[2] - box[0], box[3] - box[1]
    d.text(((px - w) / 2 - box[0], (px - h) / 2 - box[1]), glyph, font=f, fill=color)
    return img


def icon(glyph: str, size: int = 16, light: str = "#3F3F46", dark: str = "#D4D4D8") -> ctk.CTkImage | None:
    li, di = _glyph_image(glyph, size * 3, light), _glyph_image(glyph, size * 3, dark)
    if li is None or di is None:
        return None
    return ctk.CTkImage(light_image=li, dark_image=di, size=(size, size))


def app_icon(size: int = 256) -> Image.Image:
    """Ícone do programa: quadrado vermelho arredondado com um chapéu de chef."""
    s = size
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, s - 1, s - 1), radius=int(s * .22), fill=ACCENT)
    white = "#FFFFFF"
    r = s * .15
    for cx, cy in ((s * .34, s * .44), (s * .5, s * .36), (s * .66, s * .44)):
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=white)
    d.rectangle((s * .3, s * .44, s * .7, s * .68), fill=white)
    d.rounded_rectangle((s * .3, s * .7, s * .7, s * .8), radius=int(s * .02), fill=white)
    return img


def ensure_icon_file() -> Path:
    """Gera dados/icone.ico (janela, barra de tarefas e atalho) se ainda não existir."""
    ico = core.DATA_DIR / "icone.ico"
    if not ico.exists():
        core.DATA_DIR.mkdir(parents=True, exist_ok=True)
        app_icon(256).save(ico, sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (256, 256)])
    return ico


def write_theme() -> Path:
    """Cria um tema do CustomTkinter com a cor de destaque do programa."""
    base = Path(ctk.__file__).parent / "assets" / "themes" / "blue.json"
    theme = json.loads(base.read_text(encoding="utf-8"))
    pair = [ACCENT, ACCENT]
    hover = [ACCENT_HOVER, ACCENT_HOVER]
    theme["CTk"]["fg_color"] = list(BG)
    theme["CTkToplevel"]["fg_color"] = list(BG)
    theme["CTkFrame"]["fg_color"] = list(CARD)
    theme["CTkFrame"]["top_fg_color"] = list(CARD)
    theme["CTkFrame"]["border_color"] = list(BORDER)
    theme["CTkButton"].update(fg_color=pair, hover_color=hover)
    theme["CTkCheckBox"].update(fg_color=pair, hover_color=hover, border_color=["#A1A1AA", "#5A5A66"])
    theme["CTkSwitch"].update(progress_color=pair, fg_color=["#D4D4DC", "#3A3A45"],
                              button_color=["#4B4B55", "#F4F4F5"],
                              button_hover_color=["#3A3A42", "#FFFFFF"])
    theme["CTkProgressBar"].update(progress_color=pair, fg_color=list(SECONDARY))
    theme["CTkSegmentedButton"].update(selected_color=pair, selected_hover_color=hover,
                                       fg_color=list(FIELD), unselected_color=list(FIELD),
                                       unselected_hover_color=list(SECONDARY_HOVER),
                                       text_color=list(TEXT))
    theme["CTkOptionMenu"].update(fg_color=list(FIELD), button_color=list(FIELD),
                                  button_hover_color=list(SECONDARY_HOVER), text_color=list(TEXT))
    theme["CTkEntry"].update(fg_color=list(FIELD), border_color=list(BORDER), text_color=list(TEXT))
    theme["CTkTextbox"].update(fg_color=list(CARD), text_color=list(TEXT))
    theme["CTkScrollbar"].update(button_color=["#D4D4DC", "#33333D"],
                                 button_hover_color=["#BDBDC7", "#45454F"])
    theme["CTkLabel"]["text_color"] = list(TEXT)
    for os_name in ("Windows", "macOS", "Linux"):
        theme["CTkFont"][os_name]["family"] = "Segoe UI"
    path = core.DATA_DIR / "tema.json"
    core.DATA_DIR.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(theme), encoding="utf-8")
    return path


def short_status(status: str) -> tuple[str, str]:
    if status.startswith("Concluído"):
        return "Concluído", "ok"
    if status.startswith("Baixado"):
        return "Falta juntar", "warn"
    if status.startswith("Parcial"):
        return status.replace(" baixadas", ""), "warn"
    if status.startswith("Aguardando"):
        return "Aguardando partes", "wait"
    return "Pendente", "info"


# ================================================================== componentes

class Badge(ctk.CTkLabel):
    def __init__(self, master, text: str = "", kind: str = "info") -> None:
        super().__init__(master, text="", corner_radius=12, height=26, font=font(11, "bold"))
        self.set(text, kind)

    def set(self, text: str, kind: str) -> None:
        bg, fg = BADGES[kind]
        self.configure(text=f"  {text}  ", fg_color=bg, text_color=fg)


class Card(ctk.CTkFrame):
    def __init__(self, master, **kw) -> None:
        kw.setdefault("fg_color", CARD)
        kw.setdefault("corner_radius", 14)
        kw.setdefault("border_width", 1)
        kw.setdefault("border_color", BORDER)
        super().__init__(master, **kw)


class SettingRow(ctk.CTkFrame):
    """Linha de configuração: título + descrição à esquerda, controle à direita."""

    def __init__(self, master, title: str, desc: str = "") -> None:
        super().__init__(master, fg_color="transparent")
        self.columnconfigure(0, weight=1)
        ctk.CTkLabel(self, text=title, font=font(13, "bold"), anchor="w").grid(
            row=0, column=0, sticky="w")
        self.desc = ctk.CTkLabel(self, text=desc, font=font(12), text_color=MUTED, anchor="w",
                                 justify="left", wraplength=520)
        if desc:
            self.desc.grid(row=1, column=0, sticky="w")
        # width/height 0: se a linha não tiver controle à direita, o quadro vazio não ocupa
        # espaço (o padrão do CTkFrame seria 200x200)
        self.right = ctk.CTkFrame(self, fg_color="transparent", width=0, height=0)
        self.right.grid(row=0, column=1, rowspan=2, sticky="e", padx=(16, 0))


def section(parent, title: str, subtitle: str = "") -> ctk.CTkFrame:
    card = Card(parent)
    card.pack(fill="x", pady=(0, 14))
    ctk.CTkLabel(card, text=title, font=font(15, "bold"), anchor="w").pack(
        fill="x", padx=20, pady=(16, 0))
    if subtitle:
        ctk.CTkLabel(card, text=subtitle, font=font(12), text_color=MUTED, anchor="w").pack(
            fill="x", padx=20)
    body = ctk.CTkFrame(card, fg_color="transparent")
    body.pack(fill="x", padx=20, pady=(10, 16))
    return body


class Tooltip:
    """Dica que aparece ao parar o mouse sobre um botão só com ícone."""

    def __init__(self, widget, text: str) -> None:
        self.widget, self.text, self.tip, self.job = widget, text, None, None
        widget.bind("<Enter>", self._schedule, add="+")
        widget.bind("<Leave>", self._hide, add="+")
        widget.bind("<Button-1>", self._hide, add="+")

    def _schedule(self, _e=None) -> None:
        self.job = self.widget.after(450, self._show)

    def _show(self) -> None:
        if self.tip:
            return
        dark = ctk.get_appearance_mode() == "Dark"
        self.tip = tk.Toplevel(self.widget)
        self.tip.overrideredirect(True)
        self.tip.attributes("-topmost", True)
        tk.Label(self.tip, text=self.text, font=("Segoe UI", 9), padx=8, pady=4,
                 bg="#2A2A33" if dark else "#17171C", fg="#F2F2F5").pack()
        x = self.widget.winfo_rootx()
        y = self.widget.winfo_rooty() + self.widget.winfo_height() + 4
        self.tip.geometry(f"+{x}+{y}")

    def _hide(self, _e=None) -> None:
        if self.job:
            self.widget.after_cancel(self.job)
            self.job = None
        if self.tip:
            self.tip.destroy()
            self.tip = None


def divider(parent) -> None:
    ctk.CTkFrame(parent, height=1, fg_color=BORDER).pack(fill="x", pady=10)


# ================================================================== app

MONTHS = ["Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho", "Julho", "Agosto",
          "Setembro", "Outubro", "Novembro", "Dezembro"]
WEEKDAYS = ["D", "S", "T", "Q", "Q", "S", "S"]
G_CALENDAR, G_PREV, G_NEXT = "", "", ""


class DatePicker(tk.Toplevel):
    """Calendário flutuante (popup) no estilo da interface. Semana começa no domingo."""

    KEY = "#010203"  # cor usada como transparente para os cantos arredondados

    def __init__(self, anchor: tk.Misc, initial: dt.date | None, on_pick, on_close) -> None:
        super().__init__(anchor.winfo_toplevel(), bg=self.KEY)
        self.withdraw()
        self.overrideredirect(True)
        try:
            self.attributes("-transparentcolor", self.KEY)
        except tk.TclError:
            pass
        self.attributes("-topmost", True)
        self.on_pick, self.on_close = on_pick, on_close
        self.selected = initial
        base = initial or dt.date.today()
        self.year, self.month = base.year, base.month

        card = Card(self, corner_radius=16, bg_color=self.KEY)
        card.pack()
        head = ctk.CTkFrame(card, fg_color="transparent")
        head.pack(fill="x", padx=12, pady=(12, 4))
        nav = dict(width=32, height=32, corner_radius=8, fg_color="transparent",
                   hover_color=SECONDARY, text_color=TEXT)
        ctk.CTkButton(head, text="", image=icon(G_PREV, 12), command=lambda: self._shift(-1),
                      **nav).pack(side="left")
        ctk.CTkButton(head, text="", image=icon(G_NEXT, 12), command=lambda: self._shift(1),
                      **nav).pack(side="right")
        self.v_title = tk.StringVar()
        ctk.CTkLabel(head, textvariable=self.v_title, font=font(14, "bold")).pack(expand=True)

        grid = ctk.CTkFrame(card, fg_color="transparent")
        grid.pack(padx=12)
        for c, wd in enumerate(WEEKDAYS):
            ctk.CTkLabel(grid, text=wd, width=36, height=26, font=font(11, "bold"),
                         text_color=MUTED).grid(row=0, column=c, padx=1)
        self.day_buttons: list[ctk.CTkButton] = []
        for i in range(42):
            b = ctk.CTkButton(grid, text="", width=36, height=32, corner_radius=8, font=font(12),
                              border_width=0)
            b.grid(row=1 + i // 7, column=i % 7, padx=1, pady=1)
            self.day_buttons.append(b)

        ctk.CTkFrame(card, height=1, fg_color=BORDER).pack(fill="x", padx=12, pady=(8, 0))
        foot = ctk.CTkFrame(card, fg_color="transparent")
        foot.pack(fill="x", padx=12, pady=10)
        small = dict(height=30, corner_radius=8, font=font(12), fg_color=SECONDARY,
                     hover_color=SECONDARY_HOVER, text_color=TEXT)
        ctk.CTkButton(foot, text="Hoje", width=70, command=lambda: self._pick(dt.date.today()),
                      **small).pack(side="left")
        ctk.CTkButton(foot, text="Fechar", width=70, command=self.close, **small).pack(side="right")

        self._render()
        self.bind("<Escape>", lambda _e: self.close())
        self.bind("<MouseWheel>", lambda e: self._shift(-1 if e.delta > 0 else 1))
        self.update_idletasks()
        x = anchor.winfo_rootx()
        y = anchor.winfo_rooty() + anchor.winfo_height() + 6
        # não deixa o calendário sair da tela
        x = min(x, self.winfo_screenwidth() - self.winfo_reqwidth() - 8)
        if y + self.winfo_reqheight() > self.winfo_screenheight() - 40:
            y = anchor.winfo_rooty() - self.winfo_reqheight() - 6
        self.geometry(f"+{x}+{y}")
        self.deiconify()
        self.lift()
        self.focus_force()

    def _shift(self, months: int) -> None:
        m = self.month - 1 + months
        self.year, self.month = self.year + m // 12, m % 12 + 1
        self._render()

    def _render(self) -> None:
        self.v_title.set(f"{MONTHS[self.month - 1]} de {self.year}")
        first = dt.date(self.year, self.month, 1)
        start = first - dt.timedelta(days=(first.weekday() + 1) % 7)  # domingo anterior
        today = dt.date.today()
        for i, b in enumerate(self.day_buttons):
            d = start + dt.timedelta(days=i)
            in_month = d.month == self.month
            if d == self.selected:
                style = dict(fg_color=ACCENT, hover_color=ACCENT_HOVER, text_color="#FFFFFF",
                             border_width=0, font=font(12, "bold"))
            else:
                style = dict(fg_color="transparent", hover_color=SECONDARY,
                             text_color=TEXT if in_month else ("#B4B4BE", "#55555F"),
                             border_width=1 if d == today else 0,
                             border_color=ACCENT, font=font(12, "bold" if d == today else "normal"))
            b.configure(text=str(d.day), command=lambda d=d: self._pick(d), **style)

    def _pick(self, d: dt.date) -> None:
        self.on_pick(d)
        self.close()

    def contains(self, widget) -> bool:
        return str(widget).startswith(str(self))

    def close(self) -> None:
        try:
            self.destroy()
        finally:
            self.on_close()


class App:
    def __init__(self, root: ctk.CTk, minimized: bool = False) -> None:
        self.root = root
        self.cfg = core.load_config()
        self.state = core.State()
        self.queue: queue.Queue = queue.Queue()
        self.worker: threading.Thread | None = None
        self.downloader: core.Downloader | None = None
        self.episodes: list[core.Episode] = []
        self.selected: dict[str, tk.BooleanVar] = {}
        self.cards: dict[str, dict] = {}
        self.thumbs: dict[str, ctk.CTkImage] = {}
        self.next_check: dt.datetime | None = None
        self.tray = None
        self.done_this_run: list[str] = []
        self._loading = True

        root.title("MasterChef Auto Downloader")
        root.geometry("1180x760")
        root.minsize(980, 640)
        self._set_icon()
        root.grid_columnconfigure(1, weight=1)
        root.grid_rowconfigure(0, weight=1)

        self._build_sidebar()
        self.main = ctk.CTkFrame(root, fg_color="transparent", corner_radius=0)
        self.main.grid(row=0, column=1, sticky="nsew", padx=28, pady=(24, 20))
        self.main.grid_columnconfigure(0, weight=1)
        self.main.grid_rowconfigure(0, weight=1)
        self.pages = {
            "episodes": self._build_episodes_page(),
            "settings": self._build_settings_page(),
            "activity": self._build_activity_page(),
        }
        self._build_activity_bar()
        self._load_into_widgets()
        self.show_page("episodes")

        self.picker: DatePicker | None = None
        # fecha o calendário ao clicar fora dele, ou ao mover/esconder a janela
        root.bind("<Button-1>", self._on_global_click, add="+")
        root.bind("<Configure>", lambda e: e.widget is root and self.close_picker(), add="+")
        root.bind("<Unmap>", lambda e: e.widget is root and self.close_picker(), add="+")
        root.protocol("WM_DELETE_WINDOW", self.on_close)
        root.after(100, self._poll_queue)
        root.after(1000, self._tick_status)
        threading.Thread(target=self._detect_encoder, daemon=True).start()
        threading.Thread(target=self._update_loop, daemon=True).start()
        self.log(f"MasterChef Auto Downloader {__version__} · yt-dlp {updates.ytdlp_version()}")

        self._setup_tray()
        if minimized or self.cfg.get("start_minimized"):
            root.after(300, self.hide_window)
        if self.cfg.get("auto_enabled"):
            self.schedule_auto(delay_s=5)

    def _set_icon(self) -> None:
        try:
            self.root.iconbitmap(str(ensure_icon_file()))
        except (OSError, tk.TclError):
            pass

    # ------------------------------------------------------------------ barra lateral

    def _build_sidebar(self) -> None:
        sb = ctk.CTkFrame(self.root, width=250, corner_radius=0, fg_color=SIDEBAR,
                          border_width=0)
        sb.grid(row=0, column=0, sticky="nsw")
        sb.grid_propagate(False)
        sb.grid_columnconfigure(0, weight=1)
        sb.grid_rowconfigure(5, weight=1)

        brand = ctk.CTkFrame(sb, fg_color="transparent")
        brand.grid(row=0, column=0, sticky="ew", padx=22, pady=(26, 30))
        logo = ctk.CTkImage(app_icon(128), size=(40, 40))
        ctk.CTkLabel(brand, image=logo, text="").pack(side="left")
        names = ctk.CTkFrame(brand, fg_color="transparent")
        names.pack(side="left", padx=12)
        ctk.CTkLabel(names, text="MasterChef", font=font(18, "bold"), anchor="w").pack(anchor="w")
        ctk.CTkLabel(names, text="Auto Downloader", font=font(12), text_color=MUTED,
                     anchor="w").pack(anchor="w")

        self.nav_buttons: dict[str, ctk.CTkButton] = {}
        for i, (key, label, glyph) in enumerate((
                ("episodes", "Episódios", G_VIDEO),
                ("settings", "Configurações", G_SETTINGS),
                ("activity", "Atividade", G_HISTORY)), start=1):
            b = ctk.CTkButton(sb, text=f"  {label}", image=icon(glyph, 17), anchor="w", height=42,
                              corner_radius=10, font=font(14), fg_color="transparent",
                              hover_color=SECONDARY, text_color=TEXT,
                              command=lambda k=key: self.show_page(k))
            b.grid(row=i, column=0, sticky="ew", padx=14, pady=2)
            self.nav_buttons[key] = b

        auto = Card(sb, fg_color=BG, border_width=0)
        auto.grid(row=6, column=0, sticky="ew", padx=14, pady=(0, 10))
        top = ctk.CTkFrame(auto, fg_color="transparent")
        top.pack(fill="x", padx=14, pady=(12, 2))
        self.auto_dot = ctk.CTkLabel(top, text="●", font=font(14), text_color="#22C55E", width=14)
        self.auto_dot.pack(side="left")
        ctk.CTkLabel(top, text="Automático", font=font(13, "bold")).pack(side="left", padx=6)
        self.v_auto = tk.BooleanVar()
        ctk.CTkSwitch(top, text="", width=44, variable=self.v_auto, onvalue=True, offvalue=False,
                      command=self._on_auto_toggle).pack(side="right")
        self.v_next = tk.StringVar()
        ctk.CTkLabel(auto, textvariable=self.v_next, font=font(12), text_color=MUTED,
                     anchor="w", justify="left", wraplength=200).pack(fill="x", padx=14, pady=(0, 12))

        self.v_appearance = tk.StringVar()
        ctk.CTkSegmentedButton(sb, values=list(APPEARANCE), variable=self.v_appearance,
                               font=font(12), height=30, command=self._on_appearance).grid(
            row=7, column=0, sticky="ew", padx=14, pady=(0, 20))

    def show_page(self, key: str) -> None:
        for k, page in self.pages.items():
            if k == key:
                page.grid(row=0, column=0, sticky="nsew")
            else:
                page.grid_forget()
        for k, b in self.nav_buttons.items():
            active = k == key
            b.configure(fg_color=NAV_ACTIVE if active else "transparent",
                        text_color=(ACCENT, "#FF6B76") if active else TEXT,
                        font=font(14, "bold" if active else "normal"))

    @staticmethod
    def _page_header(page, title: str, subtitle: str) -> None:
        ctk.CTkLabel(page, text=title, font=font(26, "bold"), anchor="w").pack(fill="x")
        ctk.CTkLabel(page, text=subtitle, font=font(13), text_color=MUTED, anchor="w").pack(
            fill="x", pady=(0, 16))

    # ------------------------------------------------------------------ página: episódios

    def _build_episodes_page(self) -> ctk.CTkFrame:
        page = ctk.CTkFrame(self.main, fg_color="transparent")

        # cabeçalho: título à esquerda, ações de download à direita
        header = ctk.CTkFrame(page, fg_color="transparent")
        header.pack(fill="x", pady=(0, 16))
        header.grid_columnconfigure(0, weight=1)
        titles = ctk.CTkFrame(header, fg_color="transparent")
        titles.grid(row=0, column=0, sticky="w")
        ctk.CTkLabel(titles, text="Episódios", font=font(26, "bold"), anchor="w").pack(fill="x")
        ctk.CTkLabel(titles, text="Partes publicadas no canal @MasterChefBrasilOficial",
                     font=font(13), text_color=MUTED, anchor="w").pack(fill="x")
        self.b_selected = ctk.CTkButton(header, text="Baixar selecionados", height=38, width=150,
                                        corner_radius=10, font=font(13), fg_color=SECONDARY,
                                        hover_color=SECONDARY_HOVER, text_color=TEXT,
                                        command=self.on_download_selected)
        b_folder = ctk.CTkButton(header, text="", image=icon(G_FOLDER, 17), width=38, height=38,
                                 corner_radius=10, fg_color=SECONDARY, hover_color=SECONDARY_HOVER,
                                 command=self.open_folder)
        b_folder.grid(row=0, column=1, sticky="se", padx=(12, 8))
        Tooltip(b_folder, "Abrir a pasta dos vídeos")
        self.b_selected.grid(row=0, column=2, sticky="se", padx=(0, 8))
        self.b_pending = ctk.CTkButton(header, text="Baixar pendentes", width=150,
                                       image=icon(G_DOWNLOAD, 15, "#FFFFFF", "#FFFFFF"), height=38,
                                       corner_radius=10, font=font(13, "bold"),
                                       command=self.on_download_pending)
        self.b_pending.grid(row=0, column=3, sticky="se")

        # barra de filtro: data + calendário + atalhos + Procurar
        bar = Card(page)
        bar.pack(fill="x", pady=(0, 14))
        inner = ctk.CTkFrame(bar, fg_color="transparent")
        inner.pack(fill="x", padx=16, pady=14)
        inner.grid_columnconfigure(4, weight=1)  # espaço livre antes do Procurar

        ctk.CTkLabel(inner, text="A partir de", font=font(12), text_color=MUTED).grid(
            row=0, column=0, padx=(0, 8))
        self.v_from = tk.StringVar()
        self.e_from = ctk.CTkEntry(inner, textvariable=self.v_from, width=118, height=36,
                                   corner_radius=10, font=font(13), placeholder_text="DD/MM/AAAA")
        self.e_from.grid(row=0, column=1, padx=(0, 4))
        self.e_from.bind("<Return>", lambda _e: self.on_scan())
        self.b_calendar = ctk.CTkButton(inner, text="", image=icon(G_CALENDAR, 16), width=36,
                                        height=36, corner_radius=10, fg_color=SECONDARY,
                                        hover_color=SECONDARY_HOVER, command=self.toggle_picker)
        self.b_calendar.grid(row=0, column=2, padx=(0, 10))
        self.v_quick = tk.StringVar(value="")
        ctk.CTkSegmentedButton(inner, values=list(QUICK_DATES), variable=self.v_quick, height=36,
                               font=font(12), command=self._on_quick_date).grid(row=0, column=3)
        self.b_scan = ctk.CTkButton(inner, text="Procurar", image=icon(G_SEARCH, 15), height=36,
                                    corner_radius=10, font=font(13, "bold"), fg_color=SECONDARY,
                                    hover_color=SECONDARY_HOVER, text_color=TEXT, width=120,
                                    command=self.on_scan)
        self.b_scan.grid(row=0, column=5, sticky="e", padx=(12, 0))

        head = ctk.CTkFrame(page, fg_color="transparent")
        head.pack(fill="x", pady=(0, 6))
        self.v_summary = tk.StringVar(value="Clique em Procurar para listar os episódios.")
        ctk.CTkLabel(head, textvariable=self.v_summary, font=font(12), text_color=MUTED).pack(
            side="left", padx=4)
        self.v_select_all = tk.BooleanVar()
        ctk.CTkCheckBox(head, text="Selecionar todos", font=font(12), variable=self.v_select_all,
                        checkbox_width=18, checkbox_height=18, corner_radius=5,
                        command=self._on_select_all).pack(side="right", padx=4)

        self.list_frame = ctk.CTkScrollableFrame(page, fg_color="transparent", corner_radius=0)
        self.list_frame.pack(fill="both", expand=True)
        self.list_frame.grid_columnconfigure(0, weight=1)
        self._empty_state("Nenhum episódio listado ainda",
                          "Escolha a data inicial e clique em Procurar.")
        return page

    def _empty_state(self, title: str, text: str) -> None:
        box = ctk.CTkFrame(self.list_frame, fg_color="transparent")
        box.grid(row=0, column=0, pady=70)
        img = icon(G_VIDEO, 40, "#A1A1AA", "#52525B")
        ctk.CTkLabel(box, image=img, text="").pack()
        ctk.CTkLabel(box, text=title, font=font(16, "bold")).pack(pady=(12, 2))
        ctk.CTkLabel(box, text=text, font=font(13), text_color=MUTED).pack()
        self.empty_box = box

    def _show_episodes(self, eps: list[core.Episode]) -> None:
        self.episodes = eps
        for w in self.list_frame.winfo_children():
            w.destroy()
        self.cards.clear()
        old_sel = {k for k, v in self.selected.items() if v.get()}
        self.selected = {}
        if not eps:
            self._empty_state("Nenhum episódio encontrado",
                              "Tente uma data mais antiga ou marque outros programas.")
            self.v_summary.set("0 episódios")
            return
        dl = core.Downloader(self.cfg, self.state, self.log)
        counts = {"ok": 0, "info": 0, "warn": 0, "wait": 0}
        for row, ep in enumerate(eps):
            status = dl.episode_status(ep)
            text, kind = short_status(status)
            counts[kind] = counts.get(kind, 0) + 1
            self._episode_card(row, ep, text, kind, ep.key in old_sel)
        parts = [f"{len(eps)} episódio{'s' if len(eps) != 1 else ''}"]
        if counts["info"] or counts["warn"]:
            parts.append(f"{counts['info'] + counts['warn']} pendente(s)")
        if counts["ok"]:
            parts.append(f"{counts['ok']} concluído(s)")
        if counts["wait"]:
            parts.append(f"{counts['wait']} aguardando partes")
        self.v_summary.set("  •  ".join(parts))
        threading.Thread(target=self._load_thumbs, args=(eps,), daemon=True).start()

    def _episode_card(self, row: int, ep: core.Episode, status: str, kind: str, sel: bool) -> None:
        card = Card(self.list_frame)
        card.grid(row=row, column=0, sticky="ew", pady=(0, 10), padx=(0, 6))
        card.grid_columnconfigure(2, weight=1)

        var = tk.BooleanVar(value=sel)
        self.selected[ep.key] = var
        ctk.CTkCheckBox(card, text="", width=24, variable=var, checkbox_width=20,
                        checkbox_height=20, corner_radius=6).grid(row=0, column=0, padx=(16, 4))

        first = ep.sorted_parts()[0].video_id
        thumb = ctk.CTkLabel(card, text="", width=160, height=90, corner_radius=10,
                             fg_color=SECONDARY, image=self.thumbs.get(first))
        thumb.grid(row=0, column=1, padx=8, pady=12)

        info = ctk.CTkFrame(card, fg_color="transparent")
        info.grid(row=0, column=2, sticky="ew", padx=(10, 8))
        top = ctk.CTkFrame(info, fg_color="transparent")
        top.pack(fill="x")
        ctk.CTkLabel(top, text=f" T{ep.season:02d} · EP {ep.number:02d} ", font=font(11, "bold"),
                     fg_color=(ACCENT, ACCENT), text_color="#FFFFFF", corner_radius=6,
                     height=22).pack(side="left")
        ctk.CTkLabel(top, text=ep.show, font=font(12), text_color=MUTED).pack(side="left", padx=8)
        ctk.CTkLabel(info, text=core.nice_title(ep.name) or ep.label, font=font(16, "bold"),
                     anchor="w", justify="left", wraplength=520).pack(fill="x", pady=(6, 2))
        date = ep.date.strftime("%d/%m/%Y") if ep.date else "data desconhecida"
        speed = self.state.merged.get(ep.key, "")
        extra = "  ·  acelerado" if "x]" in Path(speed).name else ""
        ctk.CTkLabel(info, text=f"Publicado em {date}  ·  {len(ep.parts)} de {ep.total} partes no "
                                f"YouTube{extra}", font=font(12), text_color=MUTED,
                     anchor="w").pack(fill="x")

        right = ctk.CTkFrame(card, fg_color="transparent")
        right.grid(row=0, column=3, padx=(8, 18), sticky="e")
        top_right = ctk.CTkFrame(right, fg_color="transparent")
        top_right.pack(anchor="e")
        badge = Badge(top_right, status, kind)
        badge.pack(side="right")
        file = self.episode_file(ep)
        if file is not None:
            b_open = ctk.CTkButton(top_right, text="Abrir", image=icon(G_FOLDER, 14), width=78,
                                   height=28, corner_radius=8, font=font(12), fg_color=SECONDARY,
                                   hover_color=SECONDARY_HOVER, text_color=TEXT,
                                   command=lambda f=file: self.reveal(f))
            b_open.pack(side="right", padx=(0, 8))
            Tooltip(b_open, "Mostrar o vídeo no Explorador de Arquivos")
        segs = ctk.CTkFrame(right, fg_color="transparent")
        segs.pack(anchor="e", pady=(10, 0))
        merged = self.state.merged_file(ep.key) is not None
        for i in range(1, ep.total + 1):
            part = ep.parts.get(i)
            if merged or (part and self.state.part_file(part.video_id)):
                color = SEG_DONE
            elif part:
                color = SEG_AVAIL
            else:
                color = SEG_MISSING
            ctk.CTkFrame(segs, width=20, height=6, corner_radius=3, fg_color=color).pack(
                side="left", padx=2)
        ctk.CTkLabel(right, text="partes", font=font(10), text_color=MUTED).pack(anchor="e")

        def toggle(_e=None, v=var):
            v.set(not v.get())

        def bind_tree(w):
            # só widgets do CustomTkinter (eles já repassam o bind para os internos)
            # botões e a caixa de seleção têm a própria ação; não marcam/desmarcam o cartão
            if isinstance(w, (ctk.CTkCheckBox, ctk.CTkButton)) or not isinstance(w, ctk.CTkBaseClass):
                return
            try:
                w.bind("<Button-1>", toggle, add="+")
            except (NotImplementedError, ValueError, tk.TclError):
                pass
            if isinstance(w, ctk.CTkFrame):
                for child in w.winfo_children():
                    bind_tree(child)
        bind_tree(card)
        card.configure(cursor="hand2")
        self.cards[ep.key] = {"badge": badge, "label": ep.label, "thumb": thumb,
                              "video": first, "status": (status, kind)}

    def _load_thumbs(self, eps: list[core.Episode]) -> None:
        for ep in eps:
            vid = ep.sorted_parts()[0].video_id
            if vid in self.thumbs:
                continue
            path = core.thumbnail(vid)
            if path:
                self.queue.put(("thumb", (vid, path)))

    def _set_thumb(self, vid: str, path: Path) -> None:
        try:
            img = Image.open(path).convert("RGB")
        except OSError:
            return
        w, h = img.size
        target = w * 9 // 16
        if h > target:  # recorta faixas pretas para 16:9
            top = (h - target) // 2
            img = img.crop((0, top, w, top + target))
        img = _rounded(img.resize((320, 180), Image.LANCZOS), 20)
        cimg = ctk.CTkImage(light_image=img, dark_image=img, size=(160, 90))
        self.thumbs[vid] = cimg
        for c in self.cards.values():
            if c["video"] == vid:
                try:
                    c["thumb"].configure(image=cimg, fg_color="transparent")
                except tk.TclError:
                    pass

    def _on_select_all(self) -> None:
        for v in self.selected.values():
            v.set(self.v_select_all.get())

    # ------------------------------------------------------------------ calendário

    def toggle_picker(self) -> None:
        if self.picker is not None:
            self.close_picker()
            return
        try:
            current = core.parse_date_br(self.v_from.get())
        except ValueError:
            current = None
        self.picker = DatePicker(self.e_from, current, self._on_date_picked, self._on_picker_closed)

    def _on_date_picked(self, d: dt.date) -> None:
        self.v_from.set(d.strftime("%d/%m/%Y"))

    def _on_picker_closed(self) -> None:
        self.picker = None

    def close_picker(self) -> None:
        if self.picker is not None:
            self.picker.close()

    def _on_global_click(self, event) -> None:
        if self.picker is None:
            return
        # o próprio botão do calendário cuida de abrir/fechar
        if str(event.widget).startswith(str(self.b_calendar)) or self.picker.contains(event.widget):
            return
        self.close_picker()

    def _on_quick_date(self, value: str) -> None:
        days = QUICK_DATES.get(value)
        if days:
            self._quick_setting = True
            self.v_from.set((dt.date.today() - dt.timedelta(days=days)).strftime("%d/%m/%Y"))
            self._quick_setting = False

    # ------------------------------------------------------------------ página: configurações

    def _build_settings_page(self) -> ctk.CTkFrame:
        page = ctk.CTkFrame(self.main, fg_color="transparent")
        self._page_header(page, "Configurações", "As mudanças são salvas automaticamente")
        scroll = ctk.CTkScrollableFrame(page, fg_color="transparent", corner_radius=0)
        scroll.pack(fill="both", expand=True)
        self.settings_scroll = scroll

        # --- downloads
        body = section(scroll, "Downloads", "Onde salvar e o que baixar")
        ctk.CTkLabel(body, text="Pasta de destino", font=font(13, "bold"), anchor="w").pack(fill="x")
        ctk.CTkLabel(body, text="Uma subpasta é criada para cada programa e temporada",
                     font=font(12), text_color=MUTED, anchor="w").pack(fill="x")
        self.v_out = tk.StringVar()
        folder = ctk.CTkFrame(body, fg_color="transparent")
        folder.pack(fill="x", pady=(6, 0))
        ctk.CTkEntry(folder, textvariable=self.v_out, height=36, corner_radius=10,
                     font=font(13)).pack(side="left", fill="x", expand=True)
        ctk.CTkButton(folder, text="Alterar", width=90, height=36, corner_radius=10, font=font(13),
                      fg_color=SECONDARY, hover_color=SECONDARY_HOVER, text_color=TEXT,
                      command=self.pick_folder).pack(side="left", padx=(8, 0))
        ctk.CTkButton(folder, text="Abrir", image=icon(G_FOLDER, 15), width=90, height=36,
                      corner_radius=10, font=font(13), fg_color=SECONDARY,
                      hover_color=SECONDARY_HOVER, text_color=TEXT,
                      command=self.open_folder).pack(side="left", padx=(8, 0))
        divider(body)
        row = SettingRow(body, "Qualidade", "Resolução máxima do vídeo")
        row.pack(fill="x")
        self.v_quality = tk.StringVar()
        ctk.CTkSegmentedButton(row.right, values=list(core.QUALITIES), variable=self.v_quality,
                               height=32, font=font(12),
                               command=lambda _v: self.save_settings()).pack()
        divider(body)
        row = SettingRow(body, "Programas", "Quais programas do canal baixar")
        row.pack(fill="x")
        self.v_shows: dict[str, tk.BooleanVar] = {}
        for name in self.cfg["shows"]:
            var = tk.BooleanVar()
            self.v_shows[name] = var
            label = "Outros" if name == core.OTHER_SHOWS else name.replace("MasterChef ", "")
            ctk.CTkCheckBox(row.right, text=label, variable=var, font=font(13), checkbox_width=20,
                            checkbox_height=20, corner_radius=6, width=20,
                            command=self.save_settings).pack(side="left", padx=(18, 0))

        # --- vídeo final
        body = section(scroll, "Vídeo final", "O que fazer depois que as partes forem baixadas")
        self.v_merge = tk.BooleanVar()
        self.v_delete = tk.BooleanVar()
        self.v_speed_on = tk.BooleanVar()
        self.v_speed = tk.StringVar()
        row = SettingRow(body, "Juntar partes em um único arquivo",
                         "As 5 partes viram um só vídeo, sem perder qualidade")
        row.pack(fill="x")
        ctk.CTkSwitch(row.right, text="", width=46, variable=self.v_merge, onvalue=True, offvalue=False,
                      command=self._on_merge_toggle).pack()
        divider(body)
        row = SettingRow(body, "Apagar as partes depois de juntar",
                         "Economiza espaço, mantendo só o arquivo completo")
        row.pack(fill="x")
        self.sw_delete = ctk.CTkSwitch(row.right, text="", width=46, variable=self.v_delete, onvalue=True,
                                       offvalue=False, command=self.save_settings)
        self.sw_delete.pack()
        divider(body)
        row = SettingRow(body, "Acelerar o vídeo final",
                         "Deixa o episódio mais curto (1.25x: 1h40 vira 1h20), com o áudio "
                         "no tom normal. Exige recodificar o vídeo.")
        row.pack(fill="x")
        ctk.CTkSwitch(row.right, text="", width=46, variable=self.v_speed_on, onvalue=True, offvalue=False,
                      command=self._on_speed_toggle).pack()
        self.seg_speed = ctk.CTkSegmentedButton(body, values=SPEEDS, variable=self.v_speed,
                                                height=32, font=font(12),
                                                command=lambda _v: self.save_settings())
        self.seg_speed.pack(anchor="w", pady=(10, 0))
        self.v_encoder = tk.StringVar(value="Codificador: detectando...")
        ctk.CTkLabel(body, textvariable=self.v_encoder, font=font(11), text_color=MUTED,
                     anchor="w").pack(fill="x", pady=(6, 0))

        # --- automação
        body = section(scroll, "Automação", "O MasterChef Profissionais sai na quarta, por volta "
                                            "das 05:00, em 5 partes")
        row = SettingRow(body, "Download automático", "Verifica o canal e baixa os episódios novos")
        row.pack(fill="x")
        ctk.CTkSwitch(row.right, text="", width=46, variable=self.v_auto, onvalue=True, offvalue=False,
                      command=self._on_auto_toggle).pack()
        divider(body)
        row = SettingRow(body, "Verificar a cada", "Cada verificação leva poucos segundos")
        row.pack(fill="x")
        self.v_interval = tk.StringVar()
        self.om_interval = ctk.CTkOptionMenu(row.right, values=list(INTERVALS),
                                             variable=self.v_interval, width=140, height=32,
                                             corner_radius=10, font=font(13),
                                             command=lambda _v: self._on_auto_toggle())
        self.om_interval.pack()
        divider(body)
        row = SettingRow(body, "Dias da verificação",
                         "Só verifica o canal nesses dias. Os botões da tela Episódios "
                         "funcionam em qualquer dia.")
        row.pack(fill="x")
        days_box = ctk.CTkFrame(body, fg_color="transparent")
        days_box.pack(anchor="w", pady=(10, 0))
        self.weekday_buttons: list[ctk.CTkButton] = []
        self.auto_days: set[int] = set()
        for i, name in enumerate(["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"]):
            b = ctk.CTkButton(days_box, text=name, width=52, height=32, corner_radius=10,
                              font=font(12, "bold"), command=lambda i=i: self._toggle_day(i))
            b.pack(side="left", padx=(0, 6))
            self.weekday_buttons.append(b)
        self.v_days_hint = tk.StringVar()
        ctk.CTkLabel(body, textvariable=self.v_days_hint, font=font(11), text_color=MUTED,
                     anchor="w").pack(fill="x", pady=(6, 0))
        divider(body)
        self.v_complete = tk.BooleanVar()
        row = SettingRow(body, "Esperar todas as partes",
                         "Só começa quando as 5 partes estiverem no YouTube")
        row.pack(fill="x")
        ctk.CTkSwitch(row.right, text="", width=46, variable=self.v_complete, onvalue=True, offvalue=False,
                      command=self.save_settings).pack()
        divider(body)
        self.v_startup = tk.BooleanVar()
        row = SettingRow(body, "Iniciar com o Windows", "Abre sozinho quando o computador liga")
        row.pack(fill="x")
        ctk.CTkSwitch(row.right, text="", width=46, variable=self.v_startup, onvalue=True, offvalue=False,
                      command=self._on_startup_toggle).pack()
        divider(body)
        self.v_minimized = tk.BooleanVar()
        row = SettingRow(body, "Iniciar minimizado",
                         "Fica só na bandeja do sistema, perto do relógio")
        row.pack(fill="x")
        ctk.CTkSwitch(row.right, text="", width=46, variable=self.v_minimized, onvalue=True, offvalue=False,
                      command=self.save_settings).pack()

        # --- sobre
        body = section(scroll, "Sobre", f"MasterChef Auto Downloader {__version__}")
        row = SettingRow(body, "Versão do programa", "Avisa aqui quando sair uma versão nova no GitHub")
        row.pack(fill="x")
        self.v_app_update = tk.StringVar(value="Você está na versão mais recente")
        ctk.CTkLabel(row.right, textvariable=self.v_app_update, font=font(12),
                     text_color=MUTED).pack(side="left")
        self.b_app_update = ctk.CTkButton(row.right, text="Baixar", width=90, height=32,
                                          corner_radius=10, font=font(13),
                                          command=lambda: webbrowser.open(updates.APP_RELEASES))
        divider(body)
        row = SettingRow(body, "yt-dlp", "Atualizado sozinho quando sai uma versão nova, já que o "
                         "YouTube muda com frequência" if FROZEN else
                         "Se os downloads pararem de funcionar, rode atualizar-yt-dlp.bat")
        row.pack(fill="x")
        self.v_ytdlp = tk.StringVar(value=f"Versão {updates.ytdlp_version()}")
        ctk.CTkLabel(row.right, textvariable=self.v_ytdlp, font=font(12),
                     text_color=MUTED).pack(side="left")
        self.b_ytdlp = ctk.CTkButton(row.right, text="Verificar", width=90, height=32,
                                     corner_radius=10, font=font(13), fg_color=SECONDARY,
                                     hover_color=SECONDARY_HOVER, text_color=TEXT,
                                     command=self.on_update_ytdlp)
        if FROZEN:
            self.b_ytdlp.pack(side="left", padx=(12, 0))
        return page

    # ------------------------------------------------------------------ página: atividade

    def _build_activity_page(self) -> ctk.CTkFrame:
        page = ctk.CTkFrame(self.main, fg_color="transparent")
        top = ctk.CTkFrame(page, fg_color="transparent")
        top.pack(fill="x")
        ctk.CTkLabel(top, text="Atividade", font=font(26, "bold"), anchor="w").pack(side="left")
        ctk.CTkButton(top, text="Abrir arquivo de log", width=150, height=32, corner_radius=10,
                      font=font(12), fg_color=SECONDARY, hover_color=SECONDARY_HOVER,
                      text_color=TEXT, command=self._open_log).pack(side="right")
        ctk.CTkButton(top, text="Limpar", width=80, height=32, corner_radius=10, font=font(12),
                      fg_color=SECONDARY, hover_color=SECONDARY_HOVER, text_color=TEXT,
                      command=self._clear_log).pack(side="right", padx=8)
        ctk.CTkLabel(page, text="Histórico do que o programa fez", font=font(13),
                     text_color=MUTED, anchor="w").pack(fill="x", pady=(0, 16))
        card = Card(page)
        card.pack(fill="both", expand=True)
        self.log_box = ctk.CTkTextbox(card, font=ctk.CTkFont(family="Consolas", size=12),
                                      fg_color="transparent", wrap="word", state="disabled")
        self.log_box.pack(fill="both", expand=True, padx=10, pady=10)
        return page

    def _open_log(self) -> None:
        if core.LOG_FILE.exists():
            os.startfile(core.LOG_FILE)  # type: ignore[attr-defined]

    def _clear_log(self) -> None:
        self.log_box.configure(state="normal")
        self.log_box.delete("1.0", "end")
        self.log_box.configure(state="disabled")

    # ------------------------------------------------------------------ barra de progresso

    def _build_activity_bar(self) -> None:
        bar = Card(self.main)
        bar.grid(row=1, column=0, sticky="ew", pady=(14, 0))
        bar.grid_columnconfigure(1, weight=1)
        self.act_icon = ctk.CTkLabel(bar, text="", image=icon(G_SYNC, 18), width=36)
        self.act_icon.grid(row=0, column=0, rowspan=2, padx=(16, 4), pady=12)
        self.v_task = tk.StringVar(value="Tudo pronto")
        ctk.CTkLabel(bar, textvariable=self.v_task, font=font(13, "bold"), anchor="w").grid(
            row=0, column=1, sticky="w", pady=(12, 0))
        self.v_task_detail = tk.StringVar(value="Nenhuma operação em andamento")
        ctk.CTkLabel(bar, textvariable=self.v_task_detail, font=font(12), text_color=MUTED,
                     anchor="w").grid(row=1, column=1, sticky="w", pady=(0, 12))
        self.pbar = ctk.CTkProgressBar(bar, height=8, corner_radius=4, width=280)
        self.pbar.set(0)
        self.pbar.grid(row=0, column=2, rowspan=2, padx=12)
        self.v_pct = tk.StringVar()
        ctk.CTkLabel(bar, textvariable=self.v_pct, font=font(12, "bold"), width=44).grid(
            row=0, column=3, rowspan=2)
        self.b_cancel = ctk.CTkButton(bar, text="Cancelar", width=96, height=34, corner_radius=10,
                                      font=font(12), fg_color=SECONDARY,
                                      hover_color=SECONDARY_HOVER, text_color=TEXT,
                                      command=self.on_cancel)
        self.b_cancel.grid(row=0, column=4, rowspan=2, padx=(8, 16))
        # aparece quando um episódio termina, para ir direto ao arquivo
        self.b_reveal = ctk.CTkButton(bar, text="Mostrar arquivo", image=icon(G_FOLDER, 15),
                                      width=140, height=34, corner_radius=10, font=font(12),
                                      fg_color=SECONDARY, hover_color=SECONDARY_HOVER,
                                      text_color=TEXT, command=lambda: self.reveal(self.last_done))
        self.b_reveal.grid(row=0, column=5, rowspan=2, padx=(0, 16))
        self.last_done: Path | None = None
        self._set_idle_bar()

    def _set_idle_bar(self) -> None:
        self.pbar.stop()
        self.pbar.configure(mode="determinate")
        self.pbar.set(0)
        self.pbar.grid_remove()
        self.b_cancel.grid_remove()
        self.v_pct.set("")
        if self.last_done is not None and self.last_done.exists():
            self.b_reveal.grid()
        else:
            self.b_reveal.grid_remove()

    def _set_busy_bar(self) -> None:
        self.pbar.grid()
        self.b_cancel.grid()
        self.b_reveal.grid_remove()

    # ------------------------------------------------------------------ carregar / salvar

    def _load_into_widgets(self) -> None:
        c = self.cfg
        self._loading = True
        self.v_out.set(c["output_dir"])
        try:
            self.v_from.set(dt.date.fromisoformat(c["from_date"]).strftime("%d/%m/%Y"))
        except (TypeError, ValueError):
            self.v_from.set("")
        self.v_quality.set(c["quality"] if c["quality"] in core.QUALITIES else "1080p")
        for name, var in self.v_shows.items():
            var.set(bool(c["shows"].get(name)))
        self.v_merge.set(c["merge_parts"])
        self.v_delete.set(c["delete_parts_after_merge"])
        self.v_speed_on.set(c.get("speed_enabled", False))
        self.v_speed.set(f"{float(c.get('speed', 1.25)):g}x")
        if self.v_speed.get() not in SPEEDS:
            self.v_speed.set("1.25x")
        self.v_complete.set(c["only_complete"])
        self.v_auto.set(c["auto_enabled"])
        minutes = int(c["check_interval_min"])
        label = next((k for k, v in INTERVALS.items() if v == minutes), None)
        if label is None:
            label = f"{minutes} minutos"
            INTERVALS[label] = minutes
            self.om_interval.configure(values=list(INTERVALS))
        self.v_interval.set(label)
        self.auto_days = {int(d) % 7 for d in c.get("auto_weekdays", [2, 3])}
        self._refresh_days()
        self.v_startup.set(startup.is_enabled())
        self.v_minimized.set(c["start_minimized"])
        mode = c.get("appearance", "dark")
        self.v_appearance.set(next((k for k, v in APPEARANCE.items() if v == mode), "Escuro"))
        self._loading = False
        self._refresh_dependents()
        for var in (self.v_out, self.v_from):
            var.trace_add("write", lambda *_: self._on_text_change())
        if not core.find_ffmpeg(c):
            self.log("ATENÇÃO: ffmpeg não foi encontrado. Instale-o para juntar as partes, "
                     "acelerar e baixar em alta qualidade.")

    def _refresh_dependents(self) -> None:
        self.sw_delete.configure(state="normal" if self.v_merge.get() else "disabled")
        self.seg_speed.configure(state="normal" if self.v_speed_on.get() else "disabled")

    def _on_text_change(self) -> None:
        if not getattr(self, "_quick_setting", False):
            self.v_quick.set("")
        try:
            core.parse_date_br(self.v_from.get())
            self.e_from.configure(border_color=BORDER)
        except ValueError:
            self.e_from.configure(border_color=ACCENT)
        self.save_settings()

    def save_settings(self) -> None:
        if self._loading:
            return
        c = self.cfg
        c["output_dir"] = self.v_out.get().strip()
        try:
            d = core.parse_date_br(self.v_from.get())
            c["from_date"] = d.isoformat() if d else ""
        except ValueError:
            pass
        c["quality"] = self.v_quality.get()
        c["shows"] = {k: v.get() for k, v in self.v_shows.items()}
        c["merge_parts"] = self.v_merge.get()
        c["delete_parts_after_merge"] = self.v_delete.get()
        c["speed_enabled"] = self.v_speed_on.get()
        try:
            c["speed"] = float(self.v_speed.get().rstrip("x"))
        except ValueError:
            c["speed"] = 1.25
        c["only_complete"] = self.v_complete.get()
        c["auto_enabled"] = self.v_auto.get()
        c["check_interval_min"] = INTERVALS.get(self.v_interval.get(), 30)
        c["auto_weekdays"] = sorted(self.auto_days)
        c["start_minimized"] = self.v_minimized.get()
        c["appearance"] = APPEARANCE.get(self.v_appearance.get(), "dark")
        core.save_config(c)

    def _on_merge_toggle(self) -> None:
        self._refresh_dependents()
        self.save_settings()

    def _on_speed_toggle(self) -> None:
        self._refresh_dependents()
        self.save_settings()

    def _on_auto_toggle(self) -> None:
        self.save_settings()
        self._refresh_days()
        if self.v_auto.get():
            self.schedule_auto()
        else:
            self.cancel_auto()

    def _on_appearance(self, value: str) -> None:
        ctk.set_appearance_mode(APPEARANCE.get(value, "dark"))
        self.save_settings()

    def _on_startup_toggle(self) -> None:
        try:
            startup.set_enabled(self.v_startup.get())
            self.log("Iniciar com o Windows: " + ("ativado" if self.v_startup.get() else "desativado"))
        except OSError as exc:
            messagebox.showerror("Erro", f"Não foi possível alterar a inicialização: {exc}")
            self.v_startup.set(startup.is_enabled())

    def _detect_encoder(self) -> None:
        ffmpeg = core.find_ffmpeg(self.cfg)
        if not ffmpeg:
            self.queue.put(("encoder", "ffmpeg não encontrado: não é possível acelerar"))
            return
        enc = core.pick_encoder(ffmpeg)
        name = core.ENCODER_NAMES.get(enc, enc)
        hint = "rápido" if enc != "libx264" else "pode demorar alguns minutos por episódio"
        self.queue.put(("encoder", f"Codificador: {name} ({hint})"))

    # ------------------------------------------------------------------ atualizações

    def _update_loop(self) -> None:
        time.sleep(20)  # deixa o programa abrir e a primeira verificação começar
        told_app = False
        while True:
            try:
                version = updates.update_yt_dlp(self.log)
                if version:
                    self.queue.put(("ytdlp", version))
            except Exception as exc:  # noqa: BLE001
                self.log(f"Não foi possível atualizar o yt-dlp: {exc}")
            if not told_app:
                newer = updates.newer_app_version()
                if newer:
                    told_app = True
                    self.queue.put(("app_update", newer))
                    self.log(f"Nova versão do programa disponível: {newer} "
                             f"(Configurações → Sobre).")
            time.sleep(3600)

    def on_update_ytdlp(self) -> None:
        if self.b_ytdlp.cget("text") == "Reiniciar":
            self.restart()
            return
        self.b_ytdlp.configure(state="disabled", text="Verificando")

        def run():
            try:
                version = updates.update_yt_dlp(self.log, force=True)
            except Exception as exc:  # noqa: BLE001
                self.log(f"Não foi possível atualizar o yt-dlp: {exc}")
                version = None
            self.queue.put(("ytdlp", version))

        threading.Thread(target=run, daemon=True).start()

    def _on_ytdlp_update(self, version: str | None) -> None:
        if version:
            self.log(f"yt-dlp {version} baixado. Ele passa a ser usado quando o programa for "
                     "reaberto (Configurações → Sobre → Reiniciar).")
            self.v_ytdlp.set(f"Versão {updates.ytdlp_version()} → {version}")
            self.b_ytdlp.configure(state="normal", text="Reiniciar", fg_color=ACCENT,
                                   hover_color=ACCENT_HOVER, text_color="#FFFFFF")
        elif self.b_ytdlp.cget("text") == "Verificando":
            self.v_ytdlp.set(f"Versão {updates.ytdlp_version()} (a mais recente)")
            self.b_ytdlp.configure(state="normal", text="Verificar")

    def restart(self) -> None:
        if self.busy and not messagebox.askyesno(
                "Reiniciar", "Há um download em andamento. Reiniciar mesmo assim?"):
            return
        exe, args = startup.launch_target()
        cmd = [str(exe)] + ([args.strip('"')] if args else []) + ["--reiniciar"]
        subprocess.Popen(cmd, cwd=str(core.APP_DIR), creationflags=core.NO_WINDOW)
        self.quit()

    def _from_date(self) -> dt.date | None:
        try:
            return core.parse_date_br(self.v_from.get())
        except ValueError as exc:
            messagebox.showerror("Data inválida", str(exc))
            raise

    def pick_folder(self) -> None:
        d = filedialog.askdirectory(initialdir=self.v_out.get() or str(Path.home()))
        if d:
            self.v_out.set(os.path.normpath(d))

    def open_folder(self) -> None:
        p = Path(self.v_out.get())
        p.mkdir(parents=True, exist_ok=True)
        os.startfile(p)  # type: ignore[attr-defined]

    def episode_file(self, ep: core.Episode) -> Path | None:
        """Arquivo final do episódio (juntado) ou, se não houver, a primeira parte baixada."""
        merged = self.state.merged_file(ep.key)
        if merged:
            return merged
        for part in ep.sorted_parts():
            f = self.state.part_file(part.video_id)
            if f:
                return f
        return None

    def reveal(self, path: Path | None) -> None:
        """Abre o Explorador de Arquivos com o vídeo já selecionado."""
        if path is None or not path.exists():
            self.open_folder()
            return
        try:
            if path.is_file():
                subprocess.Popen(["explorer", "/select,", str(path)])
            else:
                os.startfile(path)  # type: ignore[attr-defined]
        except OSError as exc:
            messagebox.showerror("Erro", f"Não foi possível abrir a pasta: {exc}")

    # ------------------------------------------------------------------ log / fila

    def log(self, msg: str) -> None:
        self.queue.put(("log", msg))

    def progress(self, text: str, frac: float | None) -> None:
        self.queue.put(("progress", (text, frac)))

    def _poll_queue(self) -> None:
        try:
            while True:
                kind, payload = self.queue.get_nowait()
                if kind == "log":
                    self._append_log(payload)
                elif kind == "progress":
                    self._on_progress(*payload)
                elif kind == "episodes":
                    self._show_episodes(payload)
                elif kind == "thumb":
                    self._set_thumb(*payload)
                elif kind == "encoder":
                    self.v_encoder.set(payload)
                elif kind == "ep_done":
                    self._notify(*payload)
                elif kind == "done":
                    self._on_worker_done(payload)
                elif kind == "ytdlp":
                    self._on_ytdlp_update(payload)
                elif kind == "app_update":
                    self.v_app_update.set(f"Versão {payload} disponível")
                    self.b_app_update.pack(side="left", padx=(12, 0))
        except queue.Empty:
            pass
        self.root.after(100, self._poll_queue)

    def _on_progress(self, text: str, frac: float | None) -> None:
        if text:
            self.v_task_detail.set(text)
        if frac is None:
            if self.pbar.cget("mode") != "indeterminate":
                self.pbar.configure(mode="indeterminate")
                self.pbar.start()
            self.v_pct.set("")
        else:
            if self.pbar.cget("mode") != "determinate":
                self.pbar.stop()
                self.pbar.configure(mode="determinate")
            self.pbar.set(frac)
            self.v_pct.set(f"{frac:.0%}")
        for c in self.cards.values():  # status ao vivo no cartão do episódio
            if text.startswith(c["label"]) or c["label"] in text:
                pct = f" {frac:.0%}" if frac is not None else ""
                verb = "Juntando" if text.startswith("Juntando") else (
                    "Acelerando" if "Acelerando" in text else "Baixando")
                try:
                    c["badge"].set(f"{verb}{pct}", "busy")
                except tk.TclError:
                    pass

    def _append_log(self, msg: str) -> None:
        line = f"{dt.datetime.now():%d/%m %H:%M:%S}  {msg}"
        self.log_box.configure(state="normal")
        self.log_box.insert("end", line + "\n")
        lines = int(self.log_box.index("end-1c").split(".")[0])
        if lines > 2000:
            self.log_box.delete("1.0", f"{lines - 2000}.0")
        self.log_box.see("end")
        self.log_box.configure(state="disabled")
        try:
            core.DATA_DIR.mkdir(parents=True, exist_ok=True)
            with open(core.LOG_FILE, "a", encoding="utf-8") as f:
                f.write(f"[{dt.datetime.now():%d/%m %H:%M:%S}] {msg}\n")
        except OSError:
            pass

    def _notify(self, label: str, path: str) -> None:
        self.last_done = Path(path)
        self.done_this_run.append(label)
        if not self.busy:
            self.b_reveal.grid()
        if self.tray is not None:
            try:
                self.tray.notify(f"{label} está pronto!", "MasterChef Auto Downloader")
            except Exception:  # noqa: BLE001
                pass

    # ------------------------------------------------------------------ trabalho em segundo plano

    @property
    def busy(self) -> bool:
        return self.worker is not None and self.worker.is_alive()

    def _start(self, job, label: str) -> bool:
        if self.busy:
            self.log("Já existe uma operação em andamento.")
            return False
        self.save_settings()
        if not self.cfg["output_dir"]:
            messagebox.showerror("Erro", "Escolha a pasta de destino em Configurações.")
            return False
        self.downloader = core.Downloader(self.cfg, self.state, self.log, self.progress)
        self.downloader.on_episode_done = lambda ep, p: self.queue.put(("ep_done", (ep.label, str(p))))
        self.done_this_run = []
        for b in (self.b_scan, self.b_selected, self.b_pending):
            b.configure(state="disabled")
        self.v_task.set(label)
        self.v_task_detail.set("Conectando ao YouTube...")
        self._set_busy_bar()
        self._on_progress("", None)

        def run():
            error = None
            try:
                job(self.downloader)
            except core.Cancelled:
                self.log("Operação cancelada.")
            except Exception as exc:  # noqa: BLE001
                error = exc
                self.log(f"Erro: {exc}")
            self.queue.put(("done", error))

        self.worker = threading.Thread(target=run, daemon=True)
        self.worker.start()
        return True

    def _on_worker_done(self, error) -> None:
        for b in (self.b_scan, self.b_selected, self.b_pending):
            b.configure(state="normal")
        self._set_idle_bar()
        if error:
            self.v_task.set("Terminou com erro")
            self.v_task_detail.set(str(error)[:120])
        elif self.done_this_run:
            n = len(self.done_this_run)
            self.v_task.set(f"{self.done_this_run[-1]} está pronto!" if n == 1
                            else f"{n} episódios prontos!")
            self.v_task_detail.set(self.last_done.name if self.last_done else "")
        else:
            self.v_task.set("Tudo pronto")
            self.v_task_detail.set(f"Última operação às {dt.datetime.now():%H:%M}")
        if self.episodes:
            self._show_episodes(self.episodes)
        if self.v_auto.get():
            self.schedule_auto()

    def on_scan(self) -> None:
        try:
            from_date = self._from_date()
        except ValueError:
            return
        self._start(lambda d: self.queue.put(("episodes", d.find_episodes(from_date))),
                    "Procurando episódios")

    def on_download_selected(self) -> None:
        eps = [e for e in self.episodes if self.selected.get(e.key) and self.selected[e.key].get()]
        if not eps:
            messagebox.showinfo("Baixar selecionados",
                                "Marque um ou mais episódios na lista (clique em Procurar antes).")
            return
        incompletos = [e for e in eps if not e.complete]
        if incompletos and not messagebox.askyesno(
                "Partes faltando",
                "Alguns episódios ainda não têm todas as partes no YouTube:\n"
                + "\n".join(f"• {e.label} ({len(e.parts)}/{e.total})" for e in incompletos)
                + "\n\nBaixar as partes disponíveis mesmo assim?"):
            return
        self._start(lambda d: d.run_cycle(None, only=eps), "Baixando selecionados")

    def on_download_pending(self) -> None:
        try:
            from_date = self._from_date()
        except ValueError:
            return
        self._start(lambda d: self.queue.put(("episodes", d.run_cycle(from_date))),
                    "Baixando pendentes")

    def on_cancel(self) -> None:
        if self.downloader:
            self.downloader.cancel_event.set()
            self.v_task_detail.set("Cancelando...")

    # ------------------------------------------------------------------ automático

    def schedule_auto(self, delay_s: int | None = None) -> None:
        """Marca a próxima verificação automática, só em dias selecionados. Quem dispara é o
        relógio em _tick_status (funciona mesmo se o PC dormir no meio do caminho)."""
        if delay_s is None:
            delay_s = max(5, int(self.cfg.get("check_interval_min", 30))) * 60
        self.next_check = core.next_check_time(dt.datetime.now(), dt.timedelta(seconds=delay_s),
                                               self.auto_days)

    def cancel_auto(self) -> None:
        self.next_check = None

    def _toggle_day(self, day: int) -> None:
        self.auto_days ^= {day}
        self._refresh_days()
        self.save_settings()
        if self.v_auto.get():
            self.schedule_auto()

    def _refresh_days(self) -> None:
        for i, b in enumerate(self.weekday_buttons):
            on = i in self.auto_days
            b.configure(fg_color=ACCENT if on else FIELD,
                        hover_color=ACCENT_HOVER if on else SECONDARY_HOVER,
                        text_color="#FFFFFF" if on else MUTED)
        days = [core.WEEKDAY_NAMES[d] for d in sorted(self.auto_days)]
        if not days:
            self.v_days_hint.set("Nenhum dia marcado: a verificação automática não vai rodar.")
        elif len(days) == 7:
            self.v_days_hint.set(f"Verifica todos os dias, a cada {self.v_interval.get()}.")
        else:
            nomes = days[0] if len(days) == 1 else ", ".join(days[:-1]) + " e " + days[-1]
            self.v_days_hint.set(f"Verifica a cada {self.v_interval.get()}, só em: {nomes}.")

    @staticmethod
    def _when(t: dt.datetime) -> str:
        today = dt.date.today()
        if t.date() == today:
            return f"hoje às {t:%H:%M}"
        if t.date() == today + dt.timedelta(days=1):
            return f"amanhã às {t:%H:%M}"
        return f"{core.WEEKDAY_NAMES[t.weekday()]} ({t:%d/%m}) às {t:%H:%M}"

    def _auto_run(self) -> None:
        self.next_check = None
        if not self.v_auto.get():
            return
        if self.busy:
            self.schedule_auto(delay_s=60)
            return
        try:
            from_date = core.parse_date_br(self.v_from.get())
        except ValueError:
            from_date = None
        self.log("Verificação automática...")
        if not self._start(lambda d: self.queue.put(("episodes", core.auto_cycle(d, from_date))),
                           "Verificação automática"):
            self.schedule_auto()

    def _tick_status(self) -> None:
        if self.v_auto.get() and self.next_check and not self.busy \
                and dt.datetime.now() >= self.next_check:
            self._auto_run()
        if self.v_auto.get():
            self.auto_dot.configure(text_color="#22C55E")
            if self.busy:
                txt = "Trabalhando agora..."
            elif self.next_check:
                txt = f"Próxima verificação: {self._when(self.next_check)}"
            elif not self.auto_days:
                self.auto_dot.configure(text_color="#F59E0B")
                txt = "Nenhum dia marcado em Configurações"
            else:
                txt = "Ativo"
        else:
            self.auto_dot.configure(text_color=("#A1A1AA", "#52525B"))
            txt = "Desligado: baixe pelos botões da tela Episódios"
        self.v_next.set(txt)
        self.root.after(1000, self._tick_status)

    # ------------------------------------------------------------------ janela / bandeja

    def _setup_tray(self) -> None:
        if pystray is None:
            return
        menu = pystray.Menu(
            pystray.MenuItem("Abrir", lambda *_: self.root.after(0, self.show_window), default=True),
            pystray.MenuItem("Verificar agora", lambda *_: self.root.after(0, self.on_download_pending)),
            pystray.MenuItem("Abrir pasta dos vídeos", lambda *_: self.root.after(0, self.open_folder)),
            pystray.MenuItem("Sair", lambda *_: self.root.after(0, self.quit)),
        )
        self.tray = pystray.Icon("masterchef_dl", app_icon(64), "MasterChef Auto Downloader", menu)
        self.tray.run_detached()

    def hide_window(self) -> None:
        if self.tray:
            self.root.withdraw()
        else:
            self.root.iconify()

    def show_window(self) -> None:
        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()

    def on_close(self) -> None:
        if self.tray and self.v_auto.get():
            self.hide_window()
            if not getattr(self, "_told_tray", False):
                self._told_tray = True
                try:
                    self.tray.notify("Continuo rodando aqui na bandeja. Clique com o botão direito "
                                     "para sair.", "MasterChef Auto Downloader")
                except Exception:  # noqa: BLE001
                    pass
            return
        if self.busy and not messagebox.askyesno("Sair", "Há um download em andamento. Sair mesmo assim?"):
            return
        self.quit()

    def quit(self) -> None:
        if self.downloader:
            self.downloader.cancel_event.set()
        if self.tray:
            self.tray.stop()
        self.root.destroy()


def _rounded(img: Image.Image, radius: int) -> Image.Image:
    mask = Image.new("L", img.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, img.size[0] - 1, img.size[1] - 1), radius, fill=255)
    out = img.convert("RGBA")
    out.putalpha(mask)
    return out


def run(minimized: bool = False) -> None:
    cfg = core.load_config()
    ctk.set_appearance_mode(cfg.get("appearance", "dark"))
    ctk.set_default_color_theme(str(write_theme()))
    root = ctk.CTk()
    App(root, minimized=minimized)
    root.mainloop()
