"""Adiciona narração da ElevenLabs ao vídeo do TikTok.

Lê masterchef-tiktok.mp4 (gerado por gerar_video.py), gera uma fala por cena com a API de
texto para voz, encaixa cada fala no começo da cena e grava masterchef-tiktok-narrado.mp4.
A batida abaixa sozinha enquanto a voz fala.

A chave vem da variável ELEVENLABS_API_KEY ou do arquivo ~/.elevenlabs-key.
As falas ficam guardadas em narracao/ e só são geradas de novo se o texto ou a voz mudar,
para não gastar créditos à toa. Uso:
    python marketing/video/narracao.py
"""

import hashlib
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
VIDEO = HERE / "masterchef-tiktok.mp4"
OUT = HERE / "masterchef-tiktok-narrado.mp4"
CACHE = HERE / "narracao"

# Liam: voz padrão (funciona no plano gratuito), fala português pelo modelo multilíngue.
# Com plano pago dá para usar uma voz brasileira da biblioteca, como a Roberta: "ohZOfA9iwlZ5nOsoY7LB".
VOICE_ID = "TX3LPaxmHKxFdv7VOQHJ"
MODEL = "eleven_multilingual_v2"
SETTINGS = {"stability": 0.38, "similarity_boost": 0.8, "style": 0.45, "use_speaker_boost": True}

# (início em segundos, texto). Cada fala precisa caber até o início da próxima.
# Toda fala termina com ponto: terminando em vírgula, a voz fica no ar e o áudio sai cortado.
FALAS = [
    (0.00, "Meu PC baixa o MasterChef sozinho, enquanto eu durmo."),
    (3.05, "O episódio sai no YouTube picado em cinco partes. Toda semana!"),
    (7.15, "Então eu criei um programa que acha os episódios novos."),
    (11.05, "Baixa as cinco partes."),
    (15.05, "Junta tudo num vídeo só, sem perder qualidade."),
    (19.10, "E ainda acelera: uma hora e quarenta vira uma e vinte."),
    (23.10, "Ele só olha o canal na quarta, quando sai o episódio."),
    (27.05, "Aí eu acordo... e o episódio já tá lá."),
    (30.40, "É de graça! O link tá aí na tela."),
]
FIM = 35.6
MAX_TEMPO = 1.2  # quanto uma fala pode ser acelerada para caber


def api_key() -> str:
    key = os.environ.get("ELEVENLABS_API_KEY")
    if not key:
        f = Path.home() / ".elevenlabs-key"
        key = f.read_text(encoding="utf-8").strip() if f.exists() else ""
    if not key:
        raise SystemExit("Defina ELEVENLABS_API_KEY ou crie ~/.elevenlabs-key com a chave.")
    return key


def abrupt(path: Path) -> bool:
    """True se o áudio acaba ainda com voz (fala cortada no meio)."""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", "16000", "-f", "s16le", "-"],
                         capture_output=True, check=True).stdout
    tail = [int.from_bytes(raw[k:k + 2], "little", signed=True) for k in range(len(raw) - 1280, len(raw), 2)]
    rms = (sum(v * v for v in tail) / len(tail)) ** .5 / 32768
    return rms > 10 ** (-40 / 20)


def tts(i: int, text: str, prev: str) -> Path:
    # Sem next_text: com ele a voz trata a fala como frase pela metade e corta o final.
    payload = {"text": text, "model_id": MODEL, "voice_settings": SETTINGS, "previous_text": prev}
    digest = hashlib.sha1(json.dumps([VOICE_ID, payload], sort_keys=True).encode()).hexdigest()[:10]
    path = CACHE / f"{i:02d}-{digest}.mp3"
    if path.exists():
        return path
    for old in [*CACHE.glob(f"{i:02d}-*.mp3"), *CACHE.glob(f"{i:02d}-*.wav")]:
        old.unlink()
    req = urllib.request.Request(
        f"https://api.elevenlabs.io/v1/text-to-speech/{VOICE_ID}?output_format=mp3_44100_128",
        data=json.dumps(payload).encode(), method="POST",
        headers={"xi-api-key": api_key(), "Content-Type": "application/json", "Accept": "audio/mpeg"})
    for attempt in range(3):
        if attempt:
            payload["seed"] = attempt
            req.data = json.dumps(payload).encode()
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                path.write_bytes(r.read())
        except urllib.error.HTTPError as e:
            raise SystemExit(f"ElevenLabs recusou a fala {i + 1}: {e.code} {e.read().decode(errors='replace')}")
        if not abrupt(path):
            break
        print(f"fala {i + 1} veio cortada, gerando de novo")
    else:
        print(f"AVISO: a fala {i + 1} continua terminando cortada")
    print(f"fala {i + 1} gerada")
    return path


def trimmed(path: Path) -> Path:
    """Tira o silêncio do começo e do fim, mas guarda a cauda da última sílaba e termina com fade."""
    wav = path.with_name(path.stem + "-v2.wav")
    if not wav.exists():
        head = "silenceremove=start_periods=1:start_threshold=-50dB:start_silence=0.03"
        tail = "silenceremove=start_periods=1:start_threshold=-60dB:start_silence=0.2"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(path), "-af",
                        f"{head},areverse,{tail},afade=t=in:d=0.12,areverse,"
                        "aformat=sample_rates=44100:channel_layouts=stereo", str(wav)], check=True)
    return wav


def duration(path: Path) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                          str(path)], capture_output=True, text=True, check=True).stdout
    return float(out.strip())


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    if not VIDEO.exists():
        raise SystemExit("Rode gerar_video.py antes, para criar masterchef-tiktok.mp4.")
    CACHE.mkdir(exist_ok=True)
    clips = []
    for i, (start, text) in enumerate(FALAS):
        prev = FALAS[i - 1][1] if i else ""
        clips.append(trimmed(tts(i, text, prev)))

    inputs = ["-i", str(VIDEO)]
    filters = []
    for i, ((start, text), clip) in enumerate(zip(FALAS, clips)):
        end = FALAS[i + 1][0] - .08 if i + 1 < len(FALAS) else FIM
        d = duration(clip)
        tempo = 1.0
        if d > end - start:
            tempo = min(MAX_TEMPO, d / (end - start))
        fits = d / tempo <= end - start + 1e-3
        print(f"{start:5.2f}s  {d:4.2f}s -> {d / tempo:4.2f}s de {end - start:4.2f}s"
              f"{'' if fits else '  NÃO CABE'}  {text}")
        inputs += ["-i", str(clip)]
        ms = int(start * 1000)
        filters.append(f"[{i + 1}:a]atempo={tempo:.3f},adelay={ms}|{ms}[v{i}]")
    n = len(clips)
    filters.append("".join(f"[v{i}]" for i in range(n)) + f"amix=inputs={n}:normalize=0,volume=1.5,asplit=2[vo][key]")
    filters.append("[0:a]volume=0.6[mus]")
    filters.append("[mus][key]sidechaincompress=threshold=0.03:ratio=6:attack=15:release=350[duck]")
    filters.append("[duck][vo]amix=inputs=2:normalize=0,alimiter=limit=0.95[a]")
    cmd = ["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex", ";".join(filters),
           "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
           "-movflags", "+faststart", "-t", f"{duration(VIDEO):.3f}", str(OUT)]
    subprocess.run(cmd, check=True)
    print("pronto:", OUT)


if __name__ == "__main__":
    main()
