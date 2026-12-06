"""Gera o vídeo vertical do TikTok (marketing/video/masterchef-tiktok.mp4) a partir das capturas de tela.

Precisa de Pillow, numpy e ffmpeg no PATH. Uso:
    python marketing/video/gerar_video.py   vídeo completo
    python marketing/video/gerar_video.py --frames só alguns quadros de amostra em marketing/video/amostras/
"""

import math
import random
import subprocess
import sys
import wave
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[2]
SHOTS = ROOT / "docs" / "screenshots"
OUT = Path(__file__).resolve().parent

W, H, FPS = 1080, 1920, 30
BPM = 120
BEAT = 60 / BPM
DUR = 36.0

RED = (224, 49, 63)
BG = (14, 14, 17)
CARD = (26, 26, 32)
FIELD = (36, 36, 44)
WHITE = (242, 242, 245)
MUTED = (155, 155, 168)
GREEN = (34, 197, 94)
GREEN_TXT = (74, 222, 128)
SEG_AVAIL = (74, 74, 85)

FONT_DIR = Path("C:/Windows/Fonts")
BLACK, BOLD, SEMI, REG, EMOJI = "seguibl.ttf", "segoeuib.ttf", "seguisb.ttf", "segoeui.ttf", "seguiemj.ttf"


# ---------------------------------------------------------------- utilidades

@lru_cache(maxsize=None)
def font(name: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONT_DIR / name), size)


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def prog(t, t0, dur):
    return clamp((t - t0) / dur)


def ease_out(x):
    return 1 - (1 - x) ** 3


def ease_in_out(x):
    return 4 * x ** 3 if x < .5 else 1 - (-2 * x + 2) ** 3 / 2


def ease_back(x, s=1.9):
    x -= 1
    return 1 + (s + 1) * x ** 3 + s * x ** 2


def lerp(a, b, x):
    return a + (b - a) * x


def is_emoji(ch: str) -> bool:
    o = ord(ch)
    return o >= 0x2300 and o not in (0x2192,)


def with_alpha(img: Image.Image, a: float) -> Image.Image:
    if a >= .999:
        return img
    img = img.copy()
    img.putalpha(img.getchannel("A").point(lambda v: int(v * a)))
    return img


def rounded(img: Image.Image, radius: int) -> Image.Image:
    img = img.convert("RGBA")
    mask = Image.new("L", img.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, img.width - 1, img.height - 1), radius, fill=255)
    a = np.minimum(np.array(img.getchannel("A")), np.array(mask))
    img.putalpha(Image.fromarray(a))
    return img


def shadowed(img: Image.Image, blur=28, offset=14, alpha=170, border=None) -> Image.Image:
    """Cartão com sombra (e borda opcional) em volta."""
    pad = blur * 2
    out = Image.new("RGBA", (img.width + pad * 2, img.height + pad * 2), (0, 0, 0, 0))
    sh = Image.new("RGBA", out.size, (0, 0, 0, 0))
    m = Image.new("L", img.size, 0)
    m.paste(img.getchannel("A"))
    sh.paste((0, 0, 0, alpha), (pad, pad + offset), m)
    sh = sh.filter(ImageFilter.GaussianBlur(blur))
    out.alpha_composite(sh)
    out.alpha_composite(img, (pad, pad))
    if border:
        ImageDraw.Draw(out).rounded_rectangle((pad, pad, pad + img.width - 1, pad + img.height - 1),
                                              border[1], outline=border[0], width=2)
    return out


def paste(frame: Image.Image, img: Image.Image, cx: float, cy: float, scale=1.0, alpha=1.0, rot=0.0):
    """Cola img centralizada em (cx, cy), com escala, opacidade e rotação."""
    if alpha <= .003 or scale <= .01:
        return
    if abs(scale - 1) > 1e-3:
        img = img.resize((max(1, int(img.width * scale)), max(1, int(img.height * scale))), Image.BILINEAR)
    if abs(rot) > .05:
        img = img.rotate(rot, Image.BICUBIC, expand=True)
    img = with_alpha(img, alpha)
    frame.alpha_composite(img, (int(cx - img.width / 2), int(cy - img.height / 2))) \
        if 0 <= int(cx - img.width / 2) and int(cx + img.width / 2) <= W and 0 <= int(cy - img.height / 2) \
        and int(cy + img.height / 2) <= H else _paste_clip(frame, img, int(cx - img.width / 2),
                                                           int(cy - img.height / 2))


def _paste_clip(frame, img, x, y):
    x0, y0 = max(0, x), max(0, y)
    x1, y1 = min(W, x + img.width), min(H, y + img.height)
    if x1 <= x0 or y1 <= y0:
        return
    frame.alpha_composite(img.crop((x0 - x, y0 - y, x1 - x, y1 - y)), (x0, y0))


# ---------------------------------------------------------------- texto

def text_line(parts, size, face=BLACK, shadow=True):
    """Uma linha de texto. parts: str ou lista de (texto, {color, bg, face}). Emojis em cor."""
    if isinstance(parts, str):
        parts = [(parts, {})]
    f_emoji = font(EMOJI, int(size * .86))
    pad_x, pad_y = int(size * .22), int(size * .1)
    pieces = []  # (x, chunk, font, color, is_emoji)
    boxes = []
    x = pad_x
    for text, st in parts:
        f = font(st.get("face", face), size)
        color = st.get("color", WHITE)
        start = x
        if st.get("bg"):
            x += pad_x
            start = x - pad_x
        chunk, emo = "", None
        for ch in text + "\0":
            e = ch != "\0" and is_emoji(ch)
            if ch == "\ufe0f":
                continue
            if chunk and (ch == "\0" or e != emo):
                ff = f_emoji if emo else f
                pieces.append((x, chunk, ff, color, emo))
                x += ff.getlength(chunk)
                chunk = ""
            if ch != "\0":
                chunk += ch
                emo = e
        if st.get("bg"):
            x += pad_x
            boxes.append((start, x, st["bg"]))
    width = int(x + pad_x)
    asc, desc = font(face, size).getmetrics()
    height = int(size * 1.32) + pad_y * 2
    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for x0, x1, bg in boxes:
        d.rounded_rectangle((x0, pad_y, x1, height - pad_y), int(size * .16), fill=bg)
    base = pad_y + int(size * .12) + asc
    if shadow:
        sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
        sd = ImageDraw.Draw(sh)
        for x0, chunk, ff, color, emo in pieces:
            if not emo:
                sd.text((x0, base + size * .05), chunk, font=ff, fill=(0, 0, 0, 200), anchor="ls")
        sh = sh.filter(ImageFilter.GaussianBlur(size * .06))
        img = Image.alpha_composite(sh, img)
        d = ImageDraw.Draw(img)
    for x0, chunk, ff, color, emo in pieces:
        if emo:
            d.text((x0 + size * .04, base + size * .1), chunk, font=ff, embedded_color=True, anchor="ls")
        else:
            d.text((x0, base), chunk, font=ff, fill=color, anchor="ls")
    return img


@lru_cache(maxsize=None)
def _cached_line(key, size, face, max_w):
    parts = [(t, dict(s)) for t, s in key]
    img = text_line(parts, size, face)
    if img.width > max_w:
        img = img.resize((max_w, int(img.height * max_w / img.width)), Image.LANCZOS)
    return img


def line(parts, size, face=BLACK, max_w=920):
    if isinstance(parts, str):
        parts = [(parts, {})]
    key = tuple((t, tuple(sorted(s.items()))) for t, s in parts)
    return _cached_line(key, size, face, max_w)


def hl(text):
    return (text, {"bg": RED})


def pop(frame, img, cx, cy, t, t0, dur=.32, shake=0.0, rot=0.0):
    """Entrada com escala elástica (o 'pop' das legendas)."""
    if t < t0:
        return
    x = prog(t, t0, dur)
    s = lerp(.35, 1, ease_back(x))
    a = clamp(x * 3)
    dx = dy = 0
    if shake:
        k = max(0, 1 - (t - t0) / .6)
        rnd = random.Random(int(t * FPS))
        dx, dy = rnd.uniform(-1, 1) * shake * k, rnd.uniform(-1, 1) * shake * k
    paste(frame, img, cx + dx, cy + dy, s, a, rot)


def fade_up(frame, img, cx, cy, t, t0, dur=.4):
    if t < t0:
        return
    x = ease_out(prog(t, t0, dur))
    paste(frame, img, cx, cy + 40 * (1 - x), 1, x)


# ---------------------------------------------------------------- recursos

def load(name):
    return Image.open(SHOTS / name).convert("RGB")


EPIS = load("episodios.png")
CONF_VIDEO = load("configuracoes-video.png")
AUTO = load("automacao.png")


def _so_quarta(im):
    """Deixa a captura da automação só com a quarta marcada."""
    d = ImageDraw.Draw(im)
    d.rectangle((468, 401, 527, 438), fill=(26, 26, 32))
    d.rounded_rectangle((472, 404, 523, 435), 6, fill=(36, 36, 44))
    d.text((497.5, 419.5), "Qui", font=font(BOLD, 12), fill=(155, 155, 168), anchor="mm")
    d.rectangle((294, 447, 800, 466), fill=(26, 26, 32))
    d.text((298, 456), "Verifica a cada 30 minutos, só em: quarta.", font=font(REG, 12), fill=(155, 155, 168),
           anchor="lm")
    return im


AUTO = _so_quarta(AUTO)
EPIS_NP = np.array(EPIS)


def app_icon(s):
    """Mesmo desenho do ícone do programa (masterchef/gui.py), em alta resolução."""
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, s - 1, s - 1), radius=int(s * .22), fill=RED)
    r = s * .15
    for cx, cy in ((s * .34, s * .44), (s * .5, s * .36), (s * .66, s * .44)):
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill="#FFFFFF")
    d.rectangle((s * .3, s * .44, s * .7, s * .68), fill="#FFFFFF")
    d.rounded_rectangle((s * .3, s * .7, s * .7, s * .8), radius=int(s * .02), fill="#FFFFFF")
    return img


ICON = app_icon(512)


def glow_sprite(r, color):
    y, x = np.mgrid[-r:r, -r:r]
    a = np.clip(1 - np.sqrt(x * x + y * y) / r, 0, 1) ** 2.2
    arr = np.zeros((2 * r, 2 * r, 4), np.uint8)
    arr[..., :3] = color
    arr[..., 3] = (a * 255).astype(np.uint8)
    return Image.fromarray(arr, "RGBA")


GLOW = glow_sprite(700, RED)


def make_background():
    img = Image.new("RGBA", (W, H), BG + (255,))
    d = ImageDraw.Draw(img)
    for y in range(0, H, 54):
        for x in range(0, W, 54):
            d.ellipse((x + 26, y + 26, x + 29, y + 29), fill=(40, 40, 48, 255))
    return img


BACKGROUND = make_background()

# fundo do gancho: o app desfocado e escurecido, cobrindo a tela
_hook = EPIS.crop((260, 0, 1180, 760))
_hook = _hook.resize((int(_hook.width * H / _hook.height), H), Image.BICUBIC)
_hook = _hook.crop(((_hook.width - W) // 2 + 120, 0, (_hook.width - W) // 2 + 120 + W, H))
HOOK_BG = Image.blend(_hook.filter(ImageFilter.GaussianBlur(9)), Image.new("RGB", (W, H), BG), .62).convert("RGBA")


def card_from(img, box, width, radius=22, border=True):
    c = img.crop(box)
    c = c.resize((width, int(c.height * width / c.width)), Image.LANCZOS)
    c = rounded(c, radius)
    return shadowed(c, border=((60, 60, 72, 255), radius) if border else None)


# ---------------------------------------------------------------- tela de episódios animada

def episodios_live(part: int, frac: float, done: bool) -> Image.Image:
    """Tela de episódios com o download do T06E09 no ponto pedido (parte 1..5, fração 0..1)."""
    im = EPIS.copy()
    d = ImageDraw.Draw(im)
    # selo do cartão
    d.rectangle((998, 234, 1113, 267), fill=CARD)
    if done:
        d.rounded_rectangle((1022, 238, 1109, 263), 6, fill=(17, 41, 27))
        d.text((1065, 251), "Concluído", font=font(BOLD, 12), fill=GREEN_TXT, anchor="mm")
    else:
        d.rounded_rectangle((1001, 238, 1110, 263), 6, fill=(46, 20, 24))
        d.text((1056, 251), f"Baixando {int(frac * 100)}%", font=font(BOLD, 12), fill=(255, 107, 118),
               anchor="mm")
    # barrinhas das partes
    for i, (x0, x1) in enumerate(((993, 1012), (1017, 1036), (1041, 1060), (1065, 1084), (1089, 1108))):
        color = GREEN if (done or i < part - 1) else SEG_AVAIL
        d.rounded_rectangle((x0, 275, x1, 280), 2, fill=color)
    # barra de progresso de baixo
    d.rectangle((330, 703, 690, 724), fill=CARD)
    d.rectangle((690, 690, 1032, 710), fill=CARD)
    if done:
        d.text((334, 713), "MasterChef Profissionais T06E09 está pronto!", font=font(REG, 13),
               fill=(200, 200, 210), anchor="lm")
        frac = 1
    else:
        d.text((334, 713), f"MasterChef Profissionais T06E09 parte {part}/5  6.8MiB/s", font=font(REG, 13),
               fill=(200, 200, 210), anchor="lm")
    d.rounded_rectangle((696, 696, 975, 703), 4, fill=FIELD)
    if frac > .02:
        d.rounded_rectangle((696, 696, 696 + int(279 * frac), 703), 4, fill=RED)
    d.text((1010, 699), f"{int(frac * 100)}%", font=font(SEMI, 13), fill=WHITE, anchor="mm")
    return im


# ---------------------------------------------------------------- cenas

def scene_hook(f, t):
    z = 1 + .04 * t
    bg = HOOK_BG.resize((int(W * z), int(H * z)), Image.BILINEAR)
    f.alpha_composite(bg.crop(((bg.width - W) // 2, (bg.height - H) // 2, (bg.width - W) // 2 + W,
                               (bg.height - H) // 2 + H)))
    pop(f, line("MEU PC BAIXA", 116), 540, 660, t, .05)
    pop(f, line([hl("MASTERCHEF")], 128), 540, 830, t, .30)
    pop(f, line("SOZINHO 🤯", 150), 540, 1010, t, .55, shake=22)
    fade_up(f, line([("enquanto eu durmo 😴", {"color": (220, 220, 228)})], 62, BOLD), 540, 1190, t, 1.3)


YT_THUMB = EPIS.crop((343, 228, 503, 318)).resize((224, 126), Image.LANCZOS)


@lru_cache(maxsize=None)
def yt_row(i):
    w, h = 900, 150
    img = Image.new("RGBA", (w, h), CARD + (255,))
    th = YT_THUMB.copy()
    td = ImageDraw.Draw(th)
    td.rounded_rectangle((152, 92, 216, 120), 6, fill=(0, 0, 0))
    td.text((184, 106), f"{i}/5", font=font(BOLD, 20), fill=WHITE, anchor="mm")
    img.paste(rounded(th, 12), (12, 12), rounded(th, 12))
    d = ImageDraw.Draw(img)
    d.text((256, 22), f"EP. 09: {i}/5 - DUELOS COM CAFÉ E", font=font(SEMI, 30), fill=WHITE)
    d.text((256, 60), "REPRODUÇÃO MICHELIN | EP. 09 | TEMP...", font=font(SEMI, 30), fill=WHITE)
    d.text((256, 104), "MasterChefBrasilOficial", font=font(REG, 26), fill=MUTED)
    return shadowed(rounded(img, 20), blur=18, offset=8, alpha=150)


def scene_problem(f, t):
    pop(f, line("O episódio sai no YouTube", 64, BOLD), 540, 330, t, 0)
    pop(f, line([("picado em ", {}), hl("5 PARTES"), (" 😩", {})], 88), 540, 450, t, .25)
    dim = .35 if t > 2.55 else 1
    for i in range(5):
        t0 = .55 + .25 * i
        if t < t0:
            continue
        x = ease_out(prog(t, t0, .35))
        paste(f, yt_row(i + 1), 540 + 700 * (1 - x), 690 + i * 168, 1, x * dim)
    if t > 2.55:
        x = prog(t, 2.55, .25)
        stamp = line([("TODA SEMANA 🙄", {"bg": RED})], 110)
        paste(f, stamp, 540, 1030, lerp(2.2, 1, ease_out(x)), clamp(x * 2), rot=8)


def scene_reveal(f, t):
    if t < 2.0:
        pop(f, line([("Então eu criei ", {}), hl("isso"), (" 👇", {})], 84), 540, 330, t, .05)
    else:
        pop(f, line([("Acha os episódios ", {}), hl("novos"), (" ✅", {})], 76), 540, 330, t, 2.0)
    # câmera sobre a tela do app
    z = ease_in_out(prog(t, 2.0, 1.6))
    cw = lerp(1180, 760, z)
    cx, cy = lerp(590, 735, z), lerp(380, 390, z)
    ch = cw * 760 / 1180
    box = (cx - cw / 2, cy - ch / 2, cx + cw / 2, cy + ch / 2)
    shot = EPIS.resize((1000, 644), Image.LANCZOS, box=box)
    card = shadowed(rounded(shot, 24), border=((70, 70, 82, 255), 24))
    x = prog(t, 0, .5)
    paste(f, card, 540, 860 + 500 * (1 - ease_out(x)), lerp(.6, 1, ease_back(x, 1.3)), clamp(x * 2.5))
    # nome do programa
    if t >= .6:
        icon = ICON.resize((92, 92), Image.LANCZOS)
        name = line("MasterChef Auto Downloader", 56, BOLD, max_w=780)
        chip = Image.new("RGBA", (icon.width + name.width + 30, max(icon.height, name.height)), (0, 0, 0, 0))
        chip.alpha_composite(icon, (0, (chip.height - icon.height) // 2))
        chip.alpha_composite(name, (icon.width + 20, (chip.height - name.height) // 2))
        pop(f, chip, 540, 1300, t, .6)


def scene_download(f, t):
    pop(f, line([("Baixa as ", {}), hl("5 partes"), (" ⬇️", {})], 92), 540, 330, t, 0)
    p = clamp((t - .35) / 2.75)
    done = p >= 1
    part = min(5, int(p * 5) + 1)
    frac = 1.0 if done else p * 5 - (part - 1)
    live = episodios_live(part, frac, done)
    # cartão do episódio, ampliado
    c1 = live.crop((279, 216, 1129, 330)).resize((1000, 134), Image.LANCZOS)
    c1 = shadowed(rounded(c1, 18), border=((70, 70, 82, 255), 18))
    x = ease_out(prog(t, .05, .35))
    paste(f, c1, 540, 560 + 80 * (1 - x), 1, x)
    # barras grandes das partes
    seg_w, gap, y = 160, 20, 790
    x0 = 540 - (5 * seg_w + 4 * gap) / 2
    d = ImageDraw.Draw(f)
    for i in range(5):
        a = ease_out(prog(t, .15 + .06 * i, .3))
        if a <= 0:
            continue
        sx = x0 + i * (seg_w + gap)
        d.rounded_rectangle((sx, y, sx + seg_w, y + 40), 14, fill=(40, 40, 48))
        fill = 1.0 if (done or i < part - 1) else (frac if i == part - 1 else 0)
        col = GREEN if (done or i < part - 1) else RED
        if fill > .05:
            d.rounded_rectangle((sx, y, sx + seg_w * fill, y + 40), 14, fill=col)
        d.text((sx + seg_w / 2, y + 74), f"parte {i + 1}", font=font(SEMI, 30),
               fill=WHITE if (done or i <= part - 1) else MUTED, anchor="mm")
    if not done:
        paste(f, line(f"{int(frac * 100)}%", 210), 540, 1020, 1, clamp(t * 4))
        paste(f, line([(f"parte {part}/5  •  6.8 MiB/s", {"color": MUTED})], 44, SEMI), 540, 1165, 1, clamp(t * 4))
    else:
        pop(f, line([("PRONTO", {"bg": (22, 140, 70)}), (" ✅", {})], 140), 540, 1060, t, 3.1, shake=10)
    # barra de progresso real do app
    c2 = live.crop((278, 660, 1152, 740)).resize((1000, 92), Image.LANCZOS)
    c2 = shadowed(rounded(c2, 18), border=((70, 70, 82, 255), 18))
    x = ease_out(prog(t, .2, .35))
    paste(f, c2, 540, 1330 + 80 * (1 - x), 1, x)


def file_tile(label, sub, w=760, h=118, check=False):
    img = Image.new("RGBA", (w, h), CARD + (255,))
    d = ImageDraw.Draw(img)
    ic = int(h * .62)
    iy = (h - ic) // 2
    d.rounded_rectangle((22, iy, 22 + ic, iy + ic), 14, fill=RED)
    cx, cy = 22 + ic / 2, h / 2
    r = ic * .22
    d.polygon([(cx - r * .7, cy - r), (cx - r * .7, cy + r), (cx + r, cy)], fill=WHITE)
    tx = 22 + ic + 24
    fs = int(h * .27)
    d.text((tx, h / 2 - fs * .15), label, font=font(BOLD, fs), fill=WHITE, anchor="ls")
    d.text((tx, h / 2 + fs * 1.05), sub, font=font(REG, int(fs * .85)), fill=MUTED, anchor="ls")
    if check:
        cr = h * .2
        d.ellipse((w - 30 - 2 * cr, h / 2 - cr, w - 30, h / 2 + cr), fill=GREEN)
        d.line([(w - 30 - cr * 1.45, h / 2), (w - 30 - cr * 1.05, h / 2 + cr * .4),
                (w - 30 - cr * .45, h / 2 - cr * .4)], fill=WHITE, width=int(h * .045))
    return shadowed(rounded(img, 22), blur=16, offset=8, alpha=150, border=((60, 60, 72, 255), 22))


PART_TILES = [file_tile(f"T06E09 parte {i}.mp4", f"20:{(i * 7) % 60:02d}  •  {280 + i * 13} MB") for i in range(1, 6)]
MERGED = file_tile("MasterChef T06E09.mp4", "episódio completo  •  1h40",
                   w=900, h=170, check=True)


def scene_merge(f, t):
    pop(f, line("Junta tudo num", 84), 540, 310, t, 0)
    pop(f, line([hl("vídeo só"), (" 🎬", {})], 104), 540, 430, t, .2)
    m = ease_in_out(prog(t, 1.45, .6))
    if m < 1:
        for i, tile in enumerate(PART_TILES):
            t0 = .25 + .2 * i
            if t < t0:
                continue
            x = ease_out(prog(t, t0, .3))
            y0 = 640 + i * 142
            paste(f, tile, 540 - 600 * (1 - x) * (1 if i % 2 else -1), lerp(y0, 920, m), lerp(1, .85, m),
                  x * (1 - m * .3))
    if t >= 2.05:
        x = prog(t, 2.05, .35)
        if t < 2.2:
            f.alpha_composite(Image.new("RGBA", (W, H), (255, 255, 255, int(150 * (1 - prog(t, 2.05, .15))))))
        paste(f, MERGED, 540, 920, lerp(.5, 1, ease_back(x)), clamp(x * 3))
        fade_up(f, line([("sem perder qualidade", {"color": (210, 210, 220)})], 60, BOLD), 540, 1130, t, 2.45)


def scene_speed(f, t):
    pop(f, line([("E ainda ", {}), hl("acelera"), (" ⚡", {})], 96), 540, 330, t, 0)
    c = CONF_VIDEO.crop((278, 235, 1135, 365))
    k = 1000 / c.width
    c = c.resize((1000, int(c.height * k)), Image.LANCZOS)
    d = ImageDraw.Draw(c)
    pulse = .5 + .5 * math.sin(t * 2 * math.pi * 2)
    rx0, ry0, rx1, ry1 = [(v - o) * k for v, o in zip((334, 302, 373, 332), (278, 235, 278, 235))]
    d.rounded_rectangle((rx0 - 4, ry0 - 4, rx1 + 4, ry1 + 4), 8, outline=(255, int(180 + 75 * pulse), 120),
                        width=3)
    card = shadowed(rounded(c, 20), border=((70, 70, 82, 255), 20))
    x = ease_out(prog(t, .1, .35))
    paste(f, card, 540, 560 + 80 * (1 - x), 1, x)
    pop(f, line([("1.25x", {"color": RED})], 250), 540, 840, t, .45, shake=12)
    if t >= 1.0:
        mins = int(round(lerp(100, 80, ease_in_out(prog(t, 1.2, 1.1)))))
        old = line([("1h40", {"color": MUTED})], 96)
        old = old.copy()
        od = ImageDraw.Draw(old)
        sw = ease_out(prog(t, 1.1, .3))
        if sw > 0:
            od.line([(12, old.height * .56), (12 + (old.width - 24) * sw, old.height * .56)], fill=RED, width=10)
        new = line(f"{mins // 60}h{mins % 60:02d}", 120)
        arrow = line([("→", {"color": WHITE})], 96, BOLD)
        row = Image.new("RGBA", (old.width + arrow.width + new.width + 20, new.height), (0, 0, 0, 0))
        row.alpha_composite(old, (0, (row.height - old.height) // 2))
        row.alpha_composite(arrow, (old.width + 10, (row.height - arrow.height) // 2))
        row.alpha_composite(new, (old.width + arrow.width + 20, 0))
        pop(f, row, 540, 1080, t, 1.0)
    fade_up(f, line([("com o áudio no tom normal 🎧", {"color": (210, 210, 220)})], 56, BOLD), 540, 1250, t, 2.4)


DAYS = ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"]


def scene_schedule(f, t):
    pop(f, line("Só olha o canal", 84), 540, 300, t, 0)
    pop(f, line([hl("no dia certo"), (" 📅", {})], 96), 540, 420, t, .2)
    x = ease_out(prog(t, .2, .35))
    paste(f, card_from(AUTO, (278, 340, 1135, 470), 1000), 540, 640 + 80 * (1 - x), 1, x)
    cw, gap, y = 112, 12, 880
    x0 = 540 - (7 * cw + 6 * gap) / 2
    for i, day in enumerate(DAYS):
        a = ease_out(prog(t, .45 + .05 * i, .25))
        if a <= 0:
            continue
        on = day == "Qua" and t >= 1.0
        chip = Image.new("RGBA", (cw, 96), (0, 0, 0, 0))
        cd = ImageDraw.Draw(chip)
        cd.rounded_rectangle((0, 0, cw - 1, 95), 18, fill=RED if on else (36, 36, 44))
        cd.text((cw / 2, 48), day, font=font(BOLD, 36), fill=WHITE if on else MUTED, anchor="mm")
        s = 1.0
        if on:
            s = lerp(1.45, 1, ease_out(prog(t, 1.0, .3)))
        paste(f, chip, x0 + i * (cw + gap) + cw / 2, y, s * lerp(.6, 1, a), a)
    fade_up(f, line([("Quarta ~05:00", {"color": WHITE}), ("  sai o episódio", {"color": MUTED})], 50, BOLD),
            540, 1035, t, 1.55)
    fade_up(f, line([("e já baixa na hora", {"color": MUTED})], 50, BOLD), 540, 1110, t, 1.75)
    x = ease_out(prog(t, 2.3, .35))
    if x > 0:
        paste(f, card_from(AUTO, (278, 565, 1135, 625), 1000), 540, 1270 + 60 * (1 - x), 1, x)


def toast():
    w, h = 940, 250
    img = Image.new("RGBA", (w, h), (32, 32, 38, 250))
    d = ImageDraw.Draw(img)
    img.alpha_composite(ICON.resize((56, 56), Image.LANCZOS), (32, 30))
    d.text((106, 58), "MasterChef Auto Downloader", font=font(SEMI, 30), fill=(200, 200, 210), anchor="lm")
    d.text((w - 40, 58), "agora", font=font(REG, 26), fill=MUTED, anchor="rm")
    d.text((32, 128), "MasterChef Profissionais T06E09", font=font(BOLD, 40), fill=WHITE, anchor="lm")
    d.text((32, 184), "está pronto!", font=font(BOLD, 40), fill=WHITE, anchor="lm")
    d.text((32 + font(BOLD, 40).getlength("está pronto!  "), 188), "🍳", font=font(EMOJI, 36),
           embedded_color=True, anchor="lm")
    return shadowed(rounded(img, 26), blur=30, offset=16, alpha=200, border=((70, 70, 82, 255), 26))


TOAST = toast()


def scene_notify(f, t):
    pop(f, line("Aí eu acordo e...", 88), 540, 330, t, 0)
    fade_up(f, line([("⏰ qua, 05:12", {"color": (220, 220, 228)})], 60, BOLD), 540, 560, t, .25)
    x = ease_out(prog(t, .5, .4))
    if x > 0:
        paste(f, TOAST, 540 + 900 * (1 - x), 790, 1, 1)
    pop(f, line([("tá ", {}), hl("pronto"), (" pra ver ☕", {})], 100), 540, 1100, t, 1.4, shake=8)


def scene_cta(f, t):
    s = ease_back(prog(t, 0, .45), 1.6)
    paste(f, ICON.resize((300, 300), Image.LANCZOS), 540, 520 + 10 * math.sin(t * 3), lerp(.3, 1, s),
          clamp(t * 4))
    pop(f, line("MasterChef", 110), 540, 760, t, .25)
    pop(f, line([("Auto Downloader", {"color": RED})], 84), 540, 870, t, .4)
    fade_up(f, line([("Pra Windows  •  Grátis", {"color": (210, 210, 220)})], 46, SEMI), 540, 980, t, .7)
    pop(f, line("Baixe aqui 👇", 80), 540, 1110, t, 1.0)
    if t >= 1.3:
        pulse = .5 + .5 * math.sin((t - 1.3) * 2 * math.pi)
        paste(f, link_card(pulse), 540, 1300, lerp(.4, 1, ease_back(prog(t, 1.3, .35))), clamp((t - 1.3) * 4))


def link_card(pulse):
    w, h = 960, 210
    img = Image.new("RGBA", (w, h), CARD + (255,))
    d = ImageDraw.Draw(img)
    d.text((w / 2, 72), "github.com/manasomali/", font=font(SEMI, 52), fill=WHITE, anchor="mm")
    d.text((w / 2, 142), "masterchef-auto-downloader", font=font(BOLD, 58), fill=RED, anchor="mm")
    img = rounded(img, 28)
    border = tuple(int(lerp(c, 255, pulse * .35)) for c in RED) + (255,)
    ImageDraw.Draw(img).rounded_rectangle((1, 1, w - 2, h - 2), 28, outline=border, width=5)
    return shadowed(img, blur=26, offset=12, alpha=190)


SCENES = [
    (0.0, 3.0, scene_hook),
    (3.0, 7.0, scene_problem),
    (7.0, 11.0, scene_reveal),
    (11.0, 15.0, scene_download),
    (15.0, 19.0, scene_merge),
    (19.0, 23.0, scene_speed),
    (23.0, 27.0, scene_schedule),
    (27.0, 30.0, scene_notify),
    (30.0, 36.0, scene_cta),
]


def render(t: float) -> Image.Image:
    frame = BACKGROUND.copy()
    beat = math.exp(-((t % BEAT) / .14))
    for i, (gx, gy, ph) in enumerate(((180, 380, 0), (900, 1500, 2.1))):
        gx += 90 * math.sin(t * .6 + ph)
        gy += 120 * math.cos(t * .45 + ph)
        paste(frame, GLOW, gx, gy, 1, .22 + .12 * beat)
    for t0, t1, fn in SCENES:
        if t0 <= t < t1:
            lt = t - t0
            layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            fn(layer, lt)
            punch = 1 - ease_out(prog(lt, 0, .22))
            if punch > 0 and t0 > 0:
                z = 1 + .08 * punch
                layer = layer.resize((int(W * z), int(H * z)), Image.BILINEAR)
                layer = layer.crop(((layer.width - W) // 2, (layer.height - H) // 2,
                                    (layer.width - W) // 2 + W, (layer.height - H) // 2 + H))
            frame.alpha_composite(layer)
            # saída rápida no fim da cena
            out = prog(lt, t1 - t0 - .1, .1)
            if out > 0 and t1 < DUR:
                frame.alpha_composite(Image.new("RGBA", (W, H), BG + (int(255 * out * .9),)))
            if punch > 0 and t0 > 0:
                frame.alpha_composite(Image.new("RGBA", (W, H), (255, 255, 255, int(70 * punch ** 2))))
    if t > DUR - .35:
        frame.alpha_composite(Image.new("RGBA", (W, H), (0, 0, 0, int(255 * prog(t, DUR - .35, .35)))))
    return frame.convert("RGB")


# ---------------------------------------------------------------- áudio

SR = 44100


def env(n, attack, decay):
    t = np.arange(n) / SR
    return np.minimum(1, t / max(attack, 1e-4)) * np.exp(-t / decay)


def lowpass(x, cutoff):
    a = math.exp(-2 * math.pi * cutoff / SR)
    y = np.empty_like(x)
    acc = 0.0
    for i in range(len(x)):
        acc = (1 - a) * x[i] + a * acc
        y[i] = acc
    return y


def build_audio(path: Path):
    n = int(SR * DUR)
    mix = np.zeros(n)
    rng = np.random.default_rng(7)

    def add(sig, at, gain=1.0):
        i = int(at * SR)
        if i >= n:
            return
        j = min(n, i + len(sig))
        mix[i:j] += sig[:j - i] * gain

    tt = lambda d: np.arange(int(d * SR)) / SR  # noqa: E731
    # kick
    t = tt(.45)
    kick = np.sin(2 * np.pi * (45 * t + 90 * .04 * (1 - np.exp(-t / .04)))) * np.exp(-t / .16)
    kick += np.sin(2 * np.pi * 52 * t) * np.exp(-t / .3) * .4
    # palma
    t = tt(.25)
    clap = rng.uniform(-1, 1, len(t)) * np.exp(-t / .06)
    clap = clap - lowpass(clap, 900)
    # chimbal
    t = tt(.06)
    hat = rng.uniform(-1, 1, len(t)) * np.exp(-t / .015)
    hat = hat - lowpass(hat, 6000)
    # impacto do começo / da virada
    t = tt(1.8)
    boom = np.sin(2 * np.pi * (38 * t + 60 * .08 * (1 - np.exp(-t / .08)))) * np.exp(-t / .6)
    noise = rng.uniform(-1, 1, len(t)) * np.exp(-t / .25)
    boom += lowpass(noise, 1500) * .8
    # whoosh
    t = tt(.5)
    wh = rng.uniform(-1, 1, len(t)) * np.sin(np.pi * t / .5) ** 2
    wh = lowpass(wh, 2500) * 1.6
    # pop das legendas
    t = tt(.08)
    popsnd = np.sin(2 * np.pi * (900 - 4000 * t) * t) * np.exp(-t / .02)
    # ding da notificação
    t = tt(1.2)
    ding = (np.sin(2 * np.pi * 1318.5 * t) + .5 * np.sin(2 * np.pi * 1975.5 * t)) * np.exp(-t / .35)
    ding2 = (np.sin(2 * np.pi * 1760 * t) + .5 * np.sin(2 * np.pi * 2637 * t)) * np.exp(-t / .45)

    chords = [(45, 57, 60, 64), (41, 53, 57, 60), (48, 55, 60, 64), (43, 55, 59, 62)]  # Am F C G
    hz = lambda m: 440 * 2 ** ((m - 69) / 12)  # noqa: E731
    beats = int(DUR / BEAT)
    for b in range(beats):
        at = b * BEAT
        bar = b // 4
        chord = chords[bar % 4]
        problem = 3.0 <= at < 7.0
        riser_zone = 6.0 <= at < 7.0
        ending = at >= DUR - 2.0
        if not riser_zone and not ending:
            if not problem or b % 2 == 0:
                add(kick, at, .9)
        if b % 2 == 1 and not problem and not ending and not riser_zone:
            add(clap, at, .35)
        if not ending:
            for k in (0, .5):
                add(hat, at + k * BEAT, .12 if k else .07)
        # baixo em colcheias
        if not ending:
            for k in range(2):
                t = tt(BEAT / 2)
                f0 = hz(chord[0])
                saw = 2 * ((t * f0) % 1) - 1
                bass = lowpass(saw, 420 if not problem else 250) * env(len(t), .005, .18)
                add(bass, at + k * BEAT / 2, .32)
        # arpejo nos tempos fortes, a partir da virada
        if at >= 7.0 and not ending:
            for k in range(2):
                note = chord[1 + (b * 2 + k) % 3] + 12
                t = tt(.22)
                sq = np.sign(np.sin(2 * np.pi * hz(note) * t)) * .5 + np.sin(2 * np.pi * hz(note) * t) * .5
                add(lowpass(sq, 2600) * env(len(t), .003, .07), at + k * BEAT / 2, .07)
    # pad suave por baixo de tudo
    for bar in range(int(DUR / (4 * BEAT))):
        chord = chords[bar % 4]
        t = tt(4 * BEAT)
        pad = sum(np.sin(2 * np.pi * hz(m) * t) for m in chord[1:]) / 3
        add(pad * np.sin(np.pi * t / t[-1]) ** .5, bar * 4 * BEAT, .05)
    # riser antes da virada
    t = tt(1.0)
    riser = rng.uniform(-1, 1, len(t))
    riser = (riser - lowpass(riser, 300)) * (t / 1.0) ** 2
    riser += np.sin(2 * np.pi * (200 * t + 600 * t ** 2)) * (t / 1.0) ** 2 * .3
    add(riser, 6.0, .35)

    add(boom, 0.0, .9)
    add(boom, 7.0, .8)
    for at in (3.0, 11.0, 15.0, 19.0, 23.0, 27.0, 30.0):
        add(wh, at - .25, .5)
    for at in (.05, .30, .55, 3.0, 3.25, 9.0, 11.0, 15.0, 15.2, 19.0, 19.45, 23.0, 23.2, 24.0,
               27.0, 28.4, 30.25, 30.4, 31.0, 31.3):
        add(popsnd, at, .25)
    for b in range(5):  # cada parte concluída
        add(popsnd * 1.0, 11.35 + 2.75 * (b + 1) / 5, .3)
    add(boom * .6, 14.1, .5)  # PRONTO
    add(ding, 27.55, .35)
    add(ding2, 27.7, .3)
    add(boom, 30.0, .6)
    add(boom, 17.05, .45)  # arquivos se juntam

    # fim
    fade = np.ones(n)
    k = int(.4 * SR)
    fade[-k:] = np.linspace(1, 0, k)
    mix *= fade
    mix = np.tanh(mix * 1.2)
    mix /= np.abs(mix).max() / .89
    data = (mix * 32767).astype(np.int16)
    stereo = np.repeat(data[:, None], 2, axis=1)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(stereo.tobytes())


# ---------------------------------------------------------------- principal

def main():
    if "--frames" in sys.argv:
        dest = OUT / "amostras"
        dest.mkdir(exist_ok=True)
        times = [float(a) for a in sys.argv[2:]] or [.9, 4.6, 7.8, 10.3, 12.4, 14.5, 17.6, 21.5, 25.5, 28.8, 32.8]
        for t in times:
            render(t).save(dest / f"t{t:05.2f}.png")
            print("ok", t)
        return
    audio = OUT / "trilha.wav"
    print("gerando áudio...")
    build_audio(audio)
    video = OUT / "masterchef-tiktok.mp4"
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-", "-i", str(audio), "-c:v", "libx264", "-preset", "medium", "-crf", "18",
           "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "-shortest",
           str(video)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    total = int(DUR * FPS)
    for i in range(total):
        proc.stdin.write(render(i / FPS).tobytes())
        if i % 60 == 0:
            print(f"quadro {i}/{total}")
    proc.stdin.close()
    proc.wait()
    print("pronto:", video)


if __name__ == "__main__":
    main()
