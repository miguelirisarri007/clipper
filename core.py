# -*- coding: utf-8 -*-
"""
Clipado - motor.
Baixa/abre a live, acha os melhores momentos (chat + áudio), cria PROJETOS editáveis
(um por corte) e renderiza em 9:16 (câmera em cima, jogo embaixo) com legenda
palavra-por-palavra, ajustes de áudio e música.
"""
import os
import re
import sys
import json
import math
import time
import uuid
import random
import shutil
import tempfile
import subprocess
from pathlib import Path
from datetime import datetime

import numpy as np

APP_DIR = Path(os.environ.get("CLIPADO_HOME", Path.home() / "Clipado"))
_OLD = Path.home() / "CortesVirais"
if "CLIPADO_HOME" not in os.environ and _OLD.is_dir() and not APP_DIR.exists():
    try:  # versão antiga (CortesVirais): leva os cortes e configurações junto
        _OLD.rename(APP_DIR)
    except OSError:
        pass
WORK_DIR = APP_DIR / "trabalho"
PROJ_DIR = APP_DIR / "projetos"
OUT_DIR = APP_DIR / "Cortes"
CONFIG_FILE = APP_DIR / "config.json"
HERE = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))

CREATE_NO_WINDOW = 0x08000000 if os.name == "nt" else 0

# ffmpeg/deno que vêm junto do app ficam em "bin"
for _b in (HERE / "bin", Path(sys.executable).resolve().parent / "bin"):
    if _b.is_dir():
        os.environ["PATH"] = str(_b) + os.pathsep + os.environ.get("PATH", "")
os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")

HYPE_WORDS = [
    "kkk", "kkkk", "kkkkk", "hahaha", "rsrs", "lol", "lmao", "lmfao", "omg", "pog",
    "poggers", "pogchamp", "kekw", "lul", "clip", "clipa", "clipou", "!clip", "caralho",
    "nossa", "mds", "meu deus", "absurdo", "insano", "brabo", "monstro", "cringe",
    "sheesh", "gg", "goat", "pqp", "slk", "socorro", "morri", "kek",
]
CONFUSION_WORDS = [
    "?", "??", "???", "oq", "o que", "oque", "q isso", "que isso", "what", "wtf", "huh",
    "hã", "ue", "ué", "entendi nada", "nao entendi", "não entendi", "como assim",
    "explica", "contexto", "????",
]
HOOKS_SEM_CONTEXTO = [
    "NINGUÉM ENTENDEU O QUE ACONTECEU AQUI",
    "ASSISTE ATÉ O FINAL...",
    "ALGUÉM ME EXPLICA ISSO??",
    "EU AINDA NÃO ENTENDI",
    "ESPERA O FINAL",
    "O QUE ELE QUIS DIZER COM ISSO??",
    "O CHAT FICOU SEM ENTENDER NADA",
]
TITULOS_MELHORES = [
    "Ele não esperava por isso", "O chat foi à loucura", "Momento mais insano da live",
    "Ninguém acreditou nisso", "Esse momento foi histórico",
]
HASHTAGS_BASE = ["#cortes", "#clips", "#live", "#streamer", "#gamer", "#fyp",
                 "#foryou", "#viral", "#paravoce", "#twitch", "#reels", "#shorts"]
HASHTAGS_SEM_CONTEXTO = ["#semcontexto", "#oqueaconteceu", "#ninguementendeu"]
GENERIC_CATEGORIES = {
    "gaming", "entertainment", "people & blogs", "comedy", "sports", "music", "education",
    "film & animation", "howto & style", "news & politics", "science & technology",
    "travel & events", "autos & vehicles", "pets & animals", "nonprofits & activism",
}

DEFAULT_STYLE = {
    "enabled": True, "font": "Arial Black", "size": 1.0, "color": "#FFFFFF",
    "hl": "#FFD400", "outline": 1.0, "y": 0.30, "upper": True, "max_words": 3,
    "pop": True, "offset": 0,
}
DEFAULT_AUDIO = {"volume": 1.0, "normalize": True, "denoise": False, "duck": True,
                 "fade_in": 0.0, "fade_out": 0.3, "music": None, "music_vol": 0.15}
DEFAULT_EXPORT = {"quality": "4K", "fps": 60, "gpu": False, "srt": True}
DEFAULT_COLOR = {"brightness": 0.0, "contrast": 1.0, "saturation": 1.0, "temp": 0.0,
                 "sharpen": 0.0, "vignette": 0.0, "look": "original"}
DEFAULT_FX = {"speed": 1.0, "vfade_in": 0.0, "vfade_out": 0.0}


# ----------------------------------------------------------------- utilidades
class Cancelled(Exception):
    pass


def ffmpeg_bin(name="ffmpeg"):
    exe = name + (".exe" if os.name == "nt" else "")
    exe_dir = Path(sys.executable).resolve().parent
    cands = [HERE / "bin" / exe, HERE / exe, exe_dir / "bin" / exe, exe_dir / exe]
    if os.name == "nt":
        cands.append(Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "WinGet" / "Links" / exe)
    for cand in cands:
        if cand.exists():
            return str(cand)
    found = shutil.which(name)
    if found:
        return found
    if os.name == "nt":
        pk = Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "WinGet" / "Packages"
        for hit in pk.glob(f"Gyan.FFmpeg*/**/bin/{exe}"):
            return str(hit)
    raise RuntimeError(f"{name} não encontrado. Reinstale o Clipado.")


def run(cmd, cwd=None):
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", creationflags=CREATE_NO_WINDOW)
    if p.returncode != 0:
        tail = "\n".join(p.stderr.strip().splitlines()[-12:])
        raise RuntimeError(f"Falha no {Path(cmd[0]).stem}:\n{tail}")
    return p.stdout


def probe(path):
    out = run([ffmpeg_bin("ffprobe"), "-v", "error", "-show_entries",
               "stream=codec_type,width,height,avg_frame_rate:format=duration",
               "-of", "json", str(path)])
    j = json.loads(out)
    info = {"duration": float(j.get("format", {}).get("duration", 0) or 0),
            "width": 0, "height": 0, "fps": 30.0, "has_audio": False}
    for s in j.get("streams", []):
        if s.get("codec_type") == "video" and not info["width"]:
            info["width"], info["height"] = int(s["width"]), int(s["height"])
            try:
                n, d = s.get("avg_frame_rate", "30/1").split("/")
                info["fps"] = float(n) / float(d) if float(d) else 30.0
            except Exception:
                pass
        if s.get("codec_type") == "audio":
            info["has_audio"] = True
    return info


def safe_name(s, maxlen=60):
    s = re.sub(r'[\\/:*?"<>|\n\r\t]+', " ", str(s or "")).strip().strip(".")
    s = re.sub(r"\s+", " ", s)
    return s[:maxlen].strip() or "Sem nome"


def hms(t):
    t = int(max(0, t))
    return f"{t // 3600}h{(t % 3600) // 60:02d}m{t % 60:02d}s"


def parse_time(s):
    s = str(s).strip().lower()
    if not s:
        return None
    m = re.fullmatch(r"(?:(\d+)h)?\s*(?:(\d+)m)?\s*(?:(\d+)s?)?", s)
    if m and any(m.groups()) and not s.isdigit():
        h, mi, se = (int(x) if x else 0 for x in m.groups())
        return h * 3600 + mi * 60 + se
    try:
        parts = [float(p) for p in s.split(":")]
    except ValueError:
        return None
    t = 0.0
    for p in parts:
        t = t * 60 + p
    return t


def load_config():
    try:
        return json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def save_config(cfg):
    APP_DIR.mkdir(parents=True, exist_ok=True)
    CONFIG_FILE.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")


def open_path(path):
    path = str(path)
    if not os.path.exists(path):
        os.makedirs(path, exist_ok=True)
    if os.name == "nt":
        os.startfile(path)
    elif sys.platform == "darwin":
        subprocess.Popen(["open", path])
    else:
        subprocess.Popen(["xdg-open", path])


# ----------------------------------------------------------------- metadados
def live_date(info):
    d = info.get("upload_date") or info.get("release_date")
    if d and len(d) == 8:
        return f"{d[:4]}-{d[4:6]}-{d[6:]}"
    ts = info.get("release_timestamp") or info.get("timestamp")
    if ts:
        return datetime.fromtimestamp(ts).strftime("%Y-%m-%d")
    return datetime.now().strftime("%Y-%m-%d")


def game_at(info, t=None):
    """jogo do momento: capítulos da Twitch (troca de jogo) > campo game > categoria"""
    chs = info.get("chapters") or []
    if t is not None:
        for c in chs:
            if (c.get("start_time") or 0) <= t < (c.get("end_time") or 1e12) and c.get("title"):
                return str(c["title"])
    if info.get("game"):
        return str(info["game"])
    for c in info.get("categories") or []:
        if c and c.lower() not in GENERIC_CATEGORIES:
            return str(c)
    if chs and chs[0].get("title"):
        return str(chs[0]["title"])
    return ""


def summarize_info(info):
    return {
        "title": info.get("title") or "",
        "streamer": info.get("uploader") or info.get("channel") or info.get("creator") or "",
        "date": live_date(info),
        "game": game_at(info),
        "duration": info.get("duration") or 0,
        "thumbnail": info.get("thumbnail") or "",
        "is_live": bool(info.get("is_live")),
        "site": info.get("extractor_key") or "",
        "games": sorted({c.get("title") for c in (info.get("chapters") or []) if c.get("title")}),
    }


# ----------------------------------------------------------------- download
class YLogger:
    """repassa as mensagens do yt-dlp para o log do app (assim nada fica 'mudo')"""

    def __init__(self, log=None):
        self.log = log or (lambda s: None)

    def debug(self, msg):
        if msg.startswith("[debug]") or msg.startswith("[download]"):
            return
        if msg.startswith("["):
            self.log("   " + msg[:180])

    def info(self, msg):
        self.debug(msg)

    def warning(self, msg):
        self.log("   aviso: " + str(msg)[:240])

    def error(self, msg):
        self.log("   erro: " + str(msg)[:400])


COOKIES_BROWSER = {"v": ""}   # "firefox", "edge", "chrome"... (definido pela interface)


def _ytdlp_base(log=None):
    o = _ytdlp_base_raw(log)
    if COOKIES_BROWSER["v"]:
        o["cookiesfrombrowser"] = (COOKIES_BROWSER["v"],)
    return o


def _ytdlp_base_raw(log=None):
    return {"noplaylist": True, "quiet": False, "no_warnings": False, "noprogress": True,
            "logger": YLogger(log), "socket_timeout": 30, "retries": 5,
            "extractor_retries": 3, "color": {"stdout": "never", "stderr": "never"}}


def _with_timeout(fn, timeout, check=None, what="operação"):
    """roda fn numa thread; respeita o botão Parar e um tempo máximo"""
    import threading
    box = {}

    def target():
        try:
            box["r"] = fn()
        except BaseException as e:  # noqa
            box["e"] = e
    th = threading.Thread(target=target, daemon=True)
    th.start()
    t0 = time.time()
    while th.is_alive():
        th.join(0.25)
        if check:
            check()
        if timeout and time.time() - t0 > timeout:
            raise RuntimeError(f"O site demorou demais para responder ({what}). "
                               "Confira o link, sua internet, ou tente de novo em instantes.")
    if "e" in box:
        raise box["e"]
    return box.get("r")


def ytdlp_info(url, log=None, check=None, timeout=180):
    import yt_dlp

    def go():
        with yt_dlp.YoutubeDL(dict(_ytdlp_base(log), skip_download=True)) as y:
            return y.sanitize_info(y.extract_info(url, download=False))
    try:
        return _with_timeout(go, timeout, check, "lendo o link")
    except yt_dlp.utils.DownloadError as e:
        msg = re.sub(r"\x1b\[[0-9;]*m", "", str(e)).replace("ERROR: ", "")
        if "Sign in to confirm" in msg or "not a bot" in msg:
            msg = ("O YouTube pediu para confirmar que você não é um robô.\n"
                   "Solução: em Novo corte > Opções, escolha o navegador onde você está logado no YouTube "
                   "(Firefox funciona melhor) e tente de novo. Ou baixe o vídeo e use 'Arquivo do PC'.")
        elif "cookie" in msg.lower() and COOKIES_BROWSER["v"]:
            msg += ("\n(Não consegui ler o login do navegador. Feche o navegador escolhido e tente de novo, "
                    "ou escolha outro navegador.)")
        raise RuntimeError(msg)


def ytdlp_download(url, outdir, fmt, name, log, ranges=None, check=None):
    import yt_dlp
    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    done = [f for f in outdir.glob(name + ".*") if f.suffix not in (".part", ".ytdl")]
    if done:
        return done[0]
    last = {"p": -10}

    def hook(d):
        if check:
            check()
        if d.get("status") == "downloading":
            tot = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            if tot:
                p = int(d.get("downloaded_bytes", 0) * 100 / tot)
                if p >= last["p"] + 10:
                    last["p"] = p
                    log(f"   baixando {name}: {p}%")

    opts = dict(_ytdlp_base(log))
    opts.update({
        "format": fmt, "outtmpl": str(outdir / f"{name}.%(ext)s"),
        "merge_output_format": "mp4", "progress_hooks": [hook],
        "ffmpeg_location": str(Path(ffmpeg_bin()).parent),
        "retries": 10, "fragment_retries": 10, "concurrent_fragment_downloads": 4,
    })
    if ranges:
        from yt_dlp.utils import download_range_func
        opts["download_ranges"] = download_range_func(None, ranges)
        opts["force_keyframes_at_cuts"] = True
    with yt_dlp.YoutubeDL(opts) as y:
        y.download([url])
    done = [f for f in outdir.glob(name + ".*") if f.suffix not in (".part", ".ytdl")]
    if not done:
        raise RuntimeError("O download não gerou arquivo.")
    return done[0]


def _yt_text(runs):
    out = []
    for r in runs or []:
        if "text" in r:
            out.append(r["text"])
        elif "emoji" in r:
            eid = r["emoji"].get("emojiId", "")
            out.append(eid if len(eid) <= 4 else (r["emoji"].get("shortcuts") or [""])[0])
    return "".join(out)


def parse_youtube_live_chat(path):
    """<id>.live_chat.json do yt-dlp -> [(t, texto, pago)]"""
    msgs = []
    with open(path, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue
            rep = obj.get("replayChatItemAction", {})
            try:
                t = int(rep.get("videoOffsetTimeMsec", obj.get("videoOffsetTimeMsec"))) / 1000
            except (TypeError, ValueError):
                continue
            for act in rep.get("actions", []):
                item = act.get("addChatItemAction", {}).get("item", {})
                r = item.get("liveChatTextMessageRenderer")
                paid = False
                if not r:
                    r = item.get("liveChatPaidMessageRenderer") or item.get("liveChatPaidStickerRenderer")
                    paid = bool(r)
                if not r and item.get("liveChatMembershipItemRenderer"):
                    r, paid = item["liveChatMembershipItemRenderer"], True
                if r:
                    msgs.append((t, _yt_text(r.get("message", {}).get("runs")), paid))
    msgs.sort()
    return msgs


def get_chat(url, workdir, log, check=None, site=""):
    """[(t, texto, pago)]. YouTube pelo yt-dlp (usa o login do navegador); Twitch/outros pelo chat-downloader"""
    cache = Path(workdir) / "chat2.json"
    if cache.exists():
        return [tuple(x) for x in json.loads(cache.read_text(encoding="utf-8"))]
    msgs = []
    if "youtube" in site.lower():
        try:
            import yt_dlp
            log("Baixando o chat da live (pode levar alguns minutos em lives longas)...")
            opts = dict(_ytdlp_base(log), skip_download=True, writesubtitles=True,
                        subtitleslangs=["live_chat"], outtmpl=str(Path(workdir) / "chat.%(ext)s"))

            def go():
                with yt_dlp.YoutubeDL(opts) as y:
                    y.download([url])
            _with_timeout(go, None, check, "chat")
            f = next(iter(Path(workdir).glob("chat*.live_chat.json")), None)
            if f:
                msgs = parse_youtube_live_chat(f)
        except Cancelled:
            raise
        except Exception as e:
            log(f"   chat pelo yt-dlp falhou ({type(e).__name__}); tentando outro jeito...")
    if not msgs:
        try:
            from chat_downloader import ChatDownloader
            if not site or "youtube" not in site.lower():
                log("Baixando o chat (pode demorar em lives longas)...")
            for i, m in enumerate(ChatDownloader().get_chat(url)):
                if check and i % 200 == 0:
                    check()
                t = m.get("time_in_seconds")
                if t is None or t < 0:
                    continue
                paid = m.get("message_type") in ("paid_message", "paid_sticker", "membership_item",
                                                 "subscription", "resubscription", "subscription_gift",
                                                 "mystery_subscription_gift", "bits")
                msgs.append((float(t), str(m.get("message") or ""), bool(paid)))
                if i and i % 5000 == 0:
                    log(f"   {i} mensagens... ({hms(t)})")
        except Cancelled:
            raise
        except Exception as e:
            log(f"   Chat indisponível ({type(e).__name__}); usando áudio e imagem.")
            return []
    npaid = sum(1 for m in msgs if m[2])
    log(f"   {len(msgs)} mensagens de chat ({npaid} doações/superchats).")
    if msgs:
        cache.write_text(json.dumps(msgs, ensure_ascii=False), encoding="utf-8")
    return msgs


# ----------------------------------------------------------------- análise
def audio_energy(path, check=None):
    sr = 4000
    p = subprocess.Popen([ffmpeg_bin(), "-v", "error", "-i", str(path), "-vn", "-ac", "1",
                          "-ar", str(sr), "-f", "s16le", "-"],
                         stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                         creationflags=CREATE_NO_WINDOW)
    out = []
    try:
        while True:
            b = p.stdout.read(sr * 2)
            if not b:
                break
            if check and len(out) % 300 == 0:
                check()
            a = np.frombuffer(b[: len(b) // 2 * 2], dtype=np.int16).astype(np.float32)
            out.append(20 * math.log10(math.sqrt(float(np.mean(a * a))) + 1.0) if a.size else 0)
    finally:
        p.stdout.close()
        p.wait()
    return np.array(out, dtype=np.float32)


def smooth(x, w):
    w = max(1, int(w))
    if w == 1 or len(x) < w:
        return x.astype(np.float32)
    return np.convolve(x, np.ones(w) / w, mode="same").astype(np.float32)


def baseline(x, win):
    n, blk = len(x), 30
    nb = max(1, math.ceil(n / blk))
    meds = np.array([np.median(x[i * blk:(i + 1) * blk]) for i in range(nb)])
    k = max(1, int(win / blk / 2))
    base_b = np.array([np.median(meds[max(0, i - k): i + k + 1]) for i in range(nb)])
    return np.interp(np.arange(n), np.arange(nb) * blk + blk / 2, base_b).astype(np.float32)


def robust_z(x):
    med = np.median(x)
    return (x - med) / (np.median(np.abs(x - med)) * 1.4826 + 1e-6)


HYPE_RE = re.compile(
    r"(k{3,}|(?:ha){3,}|(?:rs){2,}|\blo+l\b|\blmao\b|\blul\b|omegalul|kekw|\bpog\w*|"
    r"\bclip(?:a|ar|ou|it|ped)?\b|caralho|car[ai]i+|insano|nossa+|que isso|meu deus|\bmds\b|"
    r"absurdo|brabo|monstro|\bslk\b|\bpqp\b|socorro|morri|\bwtf\b|\bomg\b|\bw{2,}\b|"
    r"😂|🤣|💀|🔥|😱|😭|🤯)", re.IGNORECASE)
CONFUSION_RE = re.compile(
    r"(\?{2,}|^\s*\?\s*$|\boq\b|o que\b|\bq isso\b|\bwhat\b|\bhuh\b|\bh[ãa]\b|\bu[ée]\b|"
    r"entendi nada|n[ãa]o entendi|como assim|explica|contexto|🤨|🧐|❓)", re.IGNORECASE)


def chat_curves(msgs, n, delay):
    """hype, confusão e doações por segundo (o chat reage alguns segundos depois do lance)"""
    hype = np.zeros(n, dtype=np.float32)
    conf = np.zeros(n, dtype=np.float32)
    paid = np.zeros(n, dtype=np.float32)
    for m in msgs:
        t, txt = m[0], m[1] or ""
        i = int(t - delay)
        if 0 <= i < n:
            hype[i] += 3.0 if HYPE_RE.search(txt) else 1.0
            if CONFUSION_RE.search(txt):
                conf[i] += 3.0
        j = int(t)
        if len(m) > 2 and m[2] and 0 <= j < n:
            paid[j] += 1.0
    return hype, conf, paid


def scene_curve(path, n, log=None, check=None, lowres=True):
    """cortes de cena por segundo (explosões, batidas, câmera virando rápido)"""
    if lowres:
        vf = "fps=4,scale=160:-2,select='gt(scene,0.3)',showinfo"
        pre = []
    else:   # vídeo grande: só quadros-chave (o encoder põe quadro-chave nas trocas de cena)
        vf = "scale=160:-2,select='gt(scene,0.25)',showinfo"
        pre = ["-skip_frame", "nokey"]
    cmd = [ffmpeg_bin(), "-hide_banner", "-nostats"] + pre + ["-i", str(path), "-an", "-vf", vf,
                                                              "-f", "null", "-"]
    p = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True,
                         encoding="utf-8", errors="replace", creationflags=CREATE_NO_WINDOW)
    dens = np.zeros(n, dtype=np.float32)
    rx = re.compile(r"pts_time:([\d.]+)")
    last = 0
    try:
        for line in p.stderr:
            m = rx.search(line)
            if m:
                t = float(m.group(1))
                i = int(t)
                if 0 <= i < n:
                    dens[i] += 1
                if log and t - last > 1800:
                    last = t
                    log(f"   imagem analisada até {hms(t)}")
            if check:
                check()
    except Cancelled:
        p.kill()
        raise
    finally:
        p.wait()
    return dens


def build_scores(n, msgs, energy, scenes=None, delay=6):
    a = np.zeros(n, dtype=np.float32)
    if energy is not None and len(energy):
        e = np.zeros(n, dtype=np.float32)
        m = min(n, len(energy))
        e[:m] = energy[:m]
        a = np.clip(robust_z(smooth(e, 3) - baseline(e, 300)), -3, 8)
    sz = np.zeros(n, dtype=np.float32)
    if scenes is not None and scenes.sum() > 0:
        sc = smooth(scenes[:n] if len(scenes) >= n else np.pad(scenes, (0, n - len(scenes))), 5)
        sz = np.clip(robust_z(sc - baseline(sc, 600)), -2, 6)
    paid_pen = np.zeros(n, dtype=np.float32)
    if msgs:
        hype, conf, paid = chat_curves(msgs, n, delay)
        hype, conf = smooth(hype, 8), smooth(conf, 8)
        hz = np.clip(robust_z(hype / (baseline(hype, 600) + 1.0)), -3, 10)
        cz = np.clip(robust_z(conf / (baseline(conf, 600) + 1.0)), -3, 10)
        # doação/superchat: o alerta toca alto e o chat agradece -> não é momento bom
        if paid.sum() > 0:   # de 10s antes até 30s depois de cada doação
            for j in np.nonzero(paid)[0]:
                paid_pen[max(0, j - 10):j + 30] += 1.0
            paid_pen = np.clip(paid_pen, 0, 2)
        best = 0.45 * hz + 0.30 * a + 0.25 * sz - 1.2 * paid_pen
        mystery = 0.40 * cz + 0.15 * hz + 0.30 * a + 0.15 * sz - 1.2 * paid_pen
    else:
        burst = smooth(np.clip(np.diff(a, prepend=a[0]), 0, None), 4)
        best = 0.65 * a + 0.35 * sz
        mystery = 0.5 * a + 0.3 * robust_z(burst) + 0.2 * sz
    return best.astype(np.float32), mystery.astype(np.float32)


def pick_peaks(score, k, dur, taken=(), margin=30, min_gap=None, end_margin=None):
    """k picos bem separados; se não couber com a distância pedida, vai diminuindo"""
    n = len(score)
    if k <= 0:
        return []
    end_margin = 8 if end_margin is None else end_margin
    order = [int(i) for i in np.argsort(-score)]
    gaps = [g for g in [min_gap, (min_gap or 0) / 2, dur + 10, dur + 5] if g]
    picks = []
    for gap in gaps:
        for i in order:
            if i < margin or i > n - end_margin:
                continue
            if all(abs(i - p) > gap for p in list(taken) + picks):
                picks.append(i)
            if len(picks) >= k:
                return picks
    return picks


DONATION_RE = re.compile(
    r"(\bmandou\b|\breais\b|\bpix\b|\bdoou\b|\bdoa[çc][ãa]o\b|\bsuper ?chat\b|obrigad[oa] pel[oa]|"
    r"valeu pel[oa]|\binscri[çc][ãa]o\b|\bmembro\b|\bsub\b|thanks? (?:for|you for) the|\bdonat|"
    r"\bsubscrib|\bgifted\b|\bbits\b)", re.IGNORECASE)


def is_donation_talk(words, t_in, t_out):
    """corte que é basicamente leitura de doação/agradecimento"""
    txt = " ".join(w["w"] for w in words if t_in <= w["s"] <= t_out)
    hits = DONATION_RE.findall(txt)
    nwords = max(1, len(txt.split()))
    return len(hits) >= 3 or (len(hits) >= 2 and nwords < 60)


# ----------------------------------------------------------------- transcrição
MODEL_REPOS = {"small": "Systran/faster-whisper-small", "medium": "Systran/faster-whisper-medium",
               "large-v3": "Systran/faster-whisper-large-v3"}
MODEL_FILES = [("config.json", True), ("model.bin", True), ("tokenizer.json", True),
               ("vocabulary.txt", False), ("vocabulary.json", False), ("preprocessor_config.json", False)]


def ensure_model(size, log=lambda s: None, check=None):
    """baixa o modelo de legenda (uma vez) mostrando o progresso; retoma se cair"""
    import urllib.request
    import urllib.error
    repo = MODEL_REPOS.get(size, MODEL_REPOS["small"])
    mdir = APP_DIR / "modelos" / size
    mdir.mkdir(parents=True, exist_ok=True)
    if (mdir / ".completo").exists():
        return str(mdir)
    log(f"Baixando a IA de legenda '{size}' (só na primeira vez)...")
    for name, required in MODEL_FILES:
        dst = mdir / name
        if dst.exists():
            continue
        url = f"https://huggingface.co/{repo}/resolve/main/{name}"
        part = dst.with_suffix(dst.suffix + ".part")
        for attempt in range(5):
            if check:
                check()
            have = part.stat().st_size if part.exists() else 0
            req = urllib.request.Request(url, headers={"User-Agent": "Clipado/3",
                                                       **({"Range": f"bytes={have}-"} if have else {})})
            try:
                with urllib.request.urlopen(req, timeout=60) as r:
                    total = int(r.headers.get("Content-Length") or 0) + (have if r.status == 206 else 0)
                    if r.status == 200 and have:
                        have = 0
                    mode = "ab" if have else "wb"
                    got, last = have, -1
                    with open(part, mode) as f:
                        while True:
                            if check:
                                check()
                            chunk = r.read(1024 * 1024)
                            if not chunk:
                                break
                            f.write(chunk)
                            got += len(chunk)
                            if total > 20e6:
                                pct = int(got * 100 / total)
                                if pct // 5 != last:
                                    last = pct // 5
                                    log(f"   IA de legenda: {pct}% ({got / 1e6:.0f} de {total / 1e6:.0f} MB)")
                os.replace(part, dst)
                break
            except urllib.error.HTTPError as e:
                if e.code == 404 and not required:
                    break
                if e.code == 416:       # já completo
                    os.replace(part, dst)
                    break
                if attempt == 4:
                    raise RuntimeError(f"Não consegui baixar a IA de legenda ({name}: HTTP {e.code}).")
            except Cancelled:
                raise
            except Exception as e:
                if attempt == 4:
                    raise RuntimeError(f"Não consegui baixar a IA de legenda ({name}): {e}")
                log(f"   conexão caiu, tentando de novo... ({type(e).__name__})")
                time.sleep(3)
    (mdir / ".completo").write_text("ok")
    log("   IA de legenda pronta.")
    return str(mdir)


class Transcriber:
    _cache = {}

    def __init__(self, size, lang, log, gpu=False, check=None):
        self.size, self.lang, self.log = size, (lang or None), log
        self.gpu, self.check = gpu, check

    def _model(self, device):
        key = (self.size, device)
        if key in Transcriber._cache:
            return Transcriber._cache[key]
        path = ensure_model(self.size, self.log, self.check)
        from faster_whisper import WhisperModel
        self.log(f"Carregando IA de legenda ({'placa de vídeo' if device == 'cuda' else 'processador'})...")
        if device == "cuda":
            m = WhisperModel(path, device="cuda", compute_type="float16")
        else:
            m = WhisperModel(path, device="cpu", compute_type="int8", cpu_threads=max(1, (os.cpu_count() or 4)))
        Transcriber._cache[key] = m
        return m

    def transcribe(self, src, t0=0.0, t1=None):
        t0 = max(0.0, t0)
        fd, wav = tempfile.mkstemp(suffix=".wav")
        os.close(fd)
        try:
            cmd = [ffmpeg_bin(), "-y", "-v", "error", "-ss", f"{t0:.3f}", "-i", str(src)]
            if t1:
                cmd += ["-t", f"{t1 - t0:.3f}"]
            run(cmd + ["-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", wav])
            # entrega o áudio já pronto (numpy) para a IA: não depende da biblioteca "av"
            with open(wav, "rb") as fh:
                raw = fh.read()
            pos = raw.find(b"data")
            pcm = np.frombuffer(raw[pos + 8:] if pos >= 0 else raw[44:], dtype=np.int16)
            audio = (pcm.astype(np.float32) / 32768.0)
            total = max(1.0, len(audio) / 16000.0)
            words = None
            if self.gpu:
                try:
                    words = self._do(self._model("cuda"), audio, total)
                except Cancelled:
                    raise
                except Exception as e:
                    self.log(f"   placa de vídeo não funcionou para a legenda ({type(e).__name__}); usando o processador.")
            if words is None:
                words = self._do(self._model("cpu"), audio, total)
        finally:
            try:
                os.remove(wav)
            except OSError:
                pass
        for w in words:
            w["s"] = round(w["s"] + t0, 3)
            w["e"] = round(w["e"] + t0, 3)
        return words

    def _do(self, model, audio, total):
        out = self._pass(model, audio, total, strict=True)
        if not out and float(np.abs(audio).mean()) > 0.003:
            # som do jogo alto por cima da voz / fala repetida: tenta de novo sem filtros
            self.log("   legenda vazia, tentando de novo com mais sensibilidade...")
            out = self._pass(model, audio, total, strict=False)
        return out

    def _pass(self, model, audio, total, strict=True):
        kw = dict(language=self.lang, word_timestamps=True, beam_size=5, condition_on_previous_text=False)
        if strict:
            kw["vad_filter"] = True
        else:
            kw.update(vad_filter=False, compression_ratio_threshold=None, log_prob_threshold=None,
                      no_speech_threshold=0.9)
        segments, _ = model.transcribe(audio, **kw)
        out, last = [], -1
        for s in segments:
            if self.check:
                self.check()
            for j, w in enumerate(s.words or []):
                if w.word.strip():
                    out.append({"s": float(w.start), "e": float(w.end), "w": w.word.strip(),
                                "first": j == 0})
            pct = int(min(100, s.end * 100 / total))
            if pct // 25 != last and pct < 100:
                last = pct // 25
                self.log(f"   legenda {pct}%")
        return out


def refine_window(kind, peak, dur, words, lo, hi):
    starts = [w["s"] for w in words if w.get("first")]
    if kind == "melhor":
        start = peak - 0.6 * dur
        c = [s for s in starts if start - 5 <= s <= start + 2]
        if c:
            start = min(c, key=lambda x: abs(x - start)) - 0.15
        end = start + dur
        ends = [words[i]["e"] for i in range(len(words))
                if (i + 1 == len(words) or words[i + 1].get("first")) and end - 4 <= words[i]["e"] <= end + 3]
        if ends:
            end = min(ends, key=lambda x: abs(x - end)) + 0.35
    else:
        end = peak + 0.8
        start = end - dur
        mids = [w["s"] for i, w in enumerate(words)
                if not w.get("first") and i >= 2 and not words[i - 1].get("first") and abs(w["s"] - start) <= 3]
        if mids:
            start = min(mids, key=lambda x: abs(x - start)) - 0.05
        ends = [w["e"] for w in words if abs(w["e"] - end) <= 1.2]
        if ends:
            end = min(ends, key=lambda x: abs(x - end)) + 0.05
    start, end = max(lo, start), min(hi, end)
    if end - start < 5:
        end = min(hi, start + dur)
    return round(start, 3), round(end, 3)


# ----------------------------------------------------------------- legenda ASS
def _ass_time(t):
    cs = int(round(max(0.0, t) * 100))
    return f"{cs // 360000}:{(cs // 6000) % 60:02d}:{(cs // 100) % 60:02d}.{cs % 100:02d}"


def ass_color(hexc, alpha="00"):
    h = (hexc or "#FFFFFF").lstrip("#")
    if len(h) != 6:
        h = "FFFFFF"
    return f"&H{alpha}{h[4:6]}{h[2:4]}{h[0:2]}".upper()


def _clean(w, upper):
    w = w.replace("{", "").replace("}", "").replace("\\", "")
    return w.upper() if upper else w


def group_words(words, max_words=3, max_chars=18):
    groups, cur = [], []
    for w in words:
        if cur:
            txt = " ".join(x["w"] for x in cur + [w])
            if len(cur) >= max_words or len(txt) > max_chars or w["s"] - cur[-1]["e"] > 0.6:
                groups.append(cur)
                cur = []
        cur.append(w)
        if re.search(r"[.!?,;:…]$", w["w"]):
            groups.append(cur)
            cur = []
    if cur:
        groups.append(cur)
    return groups


def _speed(fx):
    try:
        return max(0.5, min(2.0, float((fx or {}).get("speed", 1.0))))
    except (TypeError, ValueError):
        return 1.0


def _sub_groups(words, style):
    st = dict(DEFAULT_STYLE, **(style or {}))
    off = float(st.get("offset", 0)) / 1000.0
    allw = [{"s": w["s"] + off, "e": w["e"] + off, "w": w["w"]} for w in words if w.get("w", "").strip()]
    groups = group_words(allw, int(st["max_words"]))
    out = []
    for gi, g in enumerate(groups):
        nxt = groups[gi + 1][0]["s"] if gi + 1 < len(groups) else 1e9
        out.append((g, min(g[-1]["e"] + 0.35, nxt)))
    return out


def make_ass(words, t_in, dur, W, H, style, hook=None, speed=1.0):
    """dur = duração no vídeo original; o vídeo final dura dur/speed"""
    st = dict(DEFAULT_STYLE, **(style or {}))
    odur = dur / speed
    fs = int(W * 0.075 * float(st["size"]))
    outline = int(round(W * 0.0065 * float(st["outline"])))
    shadow = max(1, int(W * 0.002))
    font = str(st["font"]).replace(",", " ")
    head = [
        "[Script Info]", "ScriptType: v4.00+", f"PlayResX: {W}", f"PlayResY: {H}",
        "WrapStyle: 0", "ScaledBorderAndShadow: yes", "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, "
        "BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, "
        "BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        f"Style: Sub,{font},{fs},{ass_color(st['color'])},{ass_color(st['color'])},&H00000000,"
        f"&H96000000,-1,0,0,0,100,100,1,0,1,{outline},{shadow},5,40,40,0,1",
    ]
    hk = hook or {}
    if hk.get("enabled") and hk.get("text"):
        head.append(
            f"Style: Hook,{font},{int(W * 0.05)},{ass_color(hk.get('color', '#161210'))},"
            f"&H00000000,{ass_color(hk.get('bg', '#FCF6F0'))},&H00000000,-1,0,0,0,100,100,0,0,3,"
            f"{int(W * 0.012)},0,8,60,60,{int(H * 0.035)},1")
    head += ["", "[Events]",
             "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"]
    ev = []
    if hk.get("enabled") and hk.get("text"):
        ev.append(f"Dialogue: 1,{_ass_time(0)},{_ass_time(odur)},Hook,,0,0,0,,{_clean(hk['text'], True)}")
    if st.get("enabled", True):
        pos = "{\\an5\\pos(" + str(W // 2) + "," + str(int(H * float(st["y"]))) + ")}"
        sc = "\\fscx115\\fscy115" if st.get("pop", True) else ""
        on = "{\\c" + ass_color(st["hl"]) + "&" + sc + "}"
        back = "{\\c" + ass_color(st["color"]) + "&\\fscx100\\fscy100}"
        for g, gend in _sub_groups(words, st):
            for i, w in enumerate(g):
                e = g[i + 1]["s"] if i + 1 < len(g) else gend
                s, e = max(0.0, (w["s"] - t_in) / speed), min(odur, (e - t_in) / speed)
                if e - s < 0.02:
                    continue
                parts = [on + _clean(x["w"], st["upper"]) + back if j == i else _clean(x["w"], st["upper"])
                         for j, x in enumerate(g)]
                ev.append(f"Dialogue: 0,{_ass_time(s)},{_ass_time(e)},Sub,,0,0,0,,{pos}{' '.join(parts)}")
    return "\n".join(head + ev) + "\n"


def make_srt(words, t_in, dur, style, speed=1.0):
    st = dict(DEFAULT_STYLE, **(style or {}))
    odur = dur / speed

    def ts(t):
        ms = int(round(max(0.0, t) * 1000))
        return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"
    out, n = [], 0
    for g, gend in _sub_groups(words, st):
        s, e = (g[0]["s"] - t_in) / speed, (gend - t_in) / speed
        if e <= 0 or s >= odur:
            continue
        n += 1
        txt = " ".join(_clean(w["w"], st["upper"]) for w in g)
        out.append(f"{n}\n{ts(s)} --> {ts(min(e, odur))}\n{txt}\n")
    return "\n".join(out)


# ----------------------------------------------------------------- render
def _even(x):
    return max(2, int(round(x / 2.0)) * 2)


def _rect_px(rect, vw, vh):
    x, y, w, h = [max(0.0, min(1.0, float(v))) for v in rect]
    X, Y = int(x * vw), int(y * vh)
    Wd = min(_even(w * vw), (vw - X) // 2 * 2)
    Ht = min(_even(h * vh), (vh - Y) // 2 * 2)
    return max(2, Wd), max(2, Ht), X, Y


def default_game_rect(vw, vh, W, game_h):
    target = W / game_h
    if vw / vh > target:
        w = vh * target / vw
        return [(1 - w) / 2, 0.0, w, 1.0]
    h = vw / target / vh
    return [0.0, (1 - h) / 2, 1.0, h]


def out_size(quality):
    return (2160, 3840) if quality == "4K" else (1080, 1920)


def color_filter(color):
    """cor/looks (mesmos números da prévia)"""
    c = dict(DEFAULT_COLOR, **(color or {}))
    f = []
    b, ct, s = float(c["brightness"]), float(c["contrast"]), float(c["saturation"])
    if abs(b) > 1e-3 or abs(ct - 1) > 1e-3 or abs(s - 1) > 1e-3:
        f.append(f"eq=brightness={b:.3f}:contrast={ct:.3f}:saturation={s:.3f}")
    t = float(c["temp"])
    if abs(t) > 1e-3:
        f.append(f"colorbalance=rs={0.12 * t:.3f}:bs={-0.12 * t:.3f}:rm={0.18 * t:.3f}:"
                 f"gm={0.03 * t:.3f}:bm={-0.18 * t:.3f}:rh={0.06 * t:.3f}:bh={-0.06 * t:.3f}")
    sh = float(c["sharpen"])
    if sh > 1e-3:
        f.append(f"unsharp=5:5:{sh:.2f}:5:5:0")
    v = float(c["vignette"])
    if v > 1e-3:
        f.append(f"vignette=angle={0.25 + 0.55 * v:.3f}")
    return f


def video_filter(layout, vw, vh, W, H, fps, ass_name=None, color=None, fx=None, out_dur=None):
    split = float(layout.get("split", 0.30))
    cam_h = _even(H * split)
    game_h = H - cam_h
    game_rect = layout.get("game") or default_game_rect(vw, vh, W, game_h)
    gw, gh, gx, gy = _rect_px(game_rect, vw, vh)
    sc = ":flags=lanczos"
    game_f = (f"crop={gw}:{gh}:{gx}:{gy},scale={W}:{game_h}:force_original_aspect_ratio=increase{sc},"
              f"crop={W}:{game_h},setsar=1")
    if layout.get("cam"):
        cw, ch, cx, cy = _rect_px(layout["cam"], vw, vh)
        cam_f = (f"crop={cw}:{ch}:{cx}:{cy},scale={W}:{cam_h}:force_original_aspect_ratio=increase{sc},"
                 f"crop={W}:{cam_h},setsar=1")
    else:
        cam_f = (f"scale={W}:{cam_h}:force_original_aspect_ratio=increase,crop={W}:{cam_h},"
                 f"boxblur=20:2,eq=brightness=-0.08,setsar=1")
    chain = ["vstack=inputs=2"]
    sp = _speed(fx)
    if abs(sp - 1) > 1e-3:
        chain.append(f"setpts=PTS/{sp:.4f}")
    chain.append(f"fps={fps}")
    chain += color_filter(color)
    fxd = dict(DEFAULT_FX, **(fx or {}))
    fi, fo = float(fxd.get("vfade_in") or 0), float(fxd.get("vfade_out") or 0)
    if ass_name:
        chain.append(f"ass={ass_name}")
    if fi > 0:
        chain.append(f"fade=t=in:st=0:d={fi:.2f}")
    if fo > 0 and out_dur:
        chain.append(f"fade=t=out:st={max(0, out_dur - fo):.2f}:d={fo:.2f}")
    chain.append("format=yuv420p")
    return f"[0:v]split=2[a][b];[a]{cam_f}[cam];[b]{game_f}[game];[cam][game]{','.join(chain)}[v]"


def audio_filter(audio, out_dur, has_music, speed=1.0, out_label="aout"):
    a = dict(DEFAULT_AUDIO, **(audio or {}))
    chain = []
    if abs(speed - 1) > 1e-3:
        chain.append(f"atempo={speed:.4f}")
    if a.get("denoise"):
        chain.append("afftdn=nf=-25")
    chain.append(f"volume={float(a['volume']):.3f}")
    if a.get("normalize"):
        chain.append("loudnorm=I=-14:TP=-1.5:LRA=11")
    fades = []
    fi, fo = float(a.get("fade_in") or 0), float(a.get("fade_out") or 0)
    if fi > 0:
        fades.append(f"afade=t=in:st=0:d={fi:.2f}")
    if fo > 0:
        fades.append(f"afade=t=out:st={max(0, out_dur - fo):.2f}:d={fo:.2f}")
    tail = fades + ["aresample=48000:async=1:first_pts=0"]
    if has_music:
        mv = f"[1:a]volume={float(a['music_vol']):.3f},aresample=48000,aformat=channel_layouts=stereo[mu]"
        if a.get("duck"):
            return (f"[0:a]{','.join(chain)},aformat=channel_layouts=stereo,asplit=2[va][sc];{mv};"
                    f"[mu][sc]sidechaincompress=threshold=0.03:ratio=8:attack=15:release=350[mud];"
                    f"[va][mud]amix=inputs=2:duration=first:dropout_transition=0:normalize=0,"
                    f"{','.join(tail)}[{out_label}]")
        return (f"[0:a]{','.join(chain)},aformat=channel_layouts=stereo[va];{mv};"
                f"[va][mu]amix=inputs=2:duration=first:dropout_transition=0:normalize=0,"
                f"{','.join(tail)}[{out_label}]")
    return f"[0:a]{','.join(chain + tail)}[{out_label}]"


def _music_path(audio):
    m = (audio or {}).get("music")
    return m if m and os.path.exists(m) else None


def render(src, t_in, dur, layout, out_path, export, ass_text=None, audio=None, progress=None,
           check=None, color=None, fx=None):
    info = probe(src)
    vw, vh = info["width"], info["height"]
    exp = dict(DEFAULT_EXPORT, **(export or {}))
    W, H = out_size(exp["quality"])
    fps = int(exp["fps"])
    if fps >= 50 and info["fps"] < 45:
        fps = 30
    sp = _speed(fx)
    odur = dur / sp
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    ass_name = None
    if ass_text:
        ass_name = out_path.stem + ".ass"
        (out_path.parent / ass_name).write_text(ass_text, encoding="utf-8")
    music = _music_path(audio) if info["has_audio"] else None

    cmd = [ffmpeg_bin(), "-y", "-v", "error", "-nostats", "-progress", "pipe:1",
           "-ss", f"{t_in:.3f}", "-t", f"{dur:.3f}", "-i", str(Path(src).resolve())]
    if music:
        cmd += ["-stream_loop", "-1", "-i", str(Path(music).resolve())]
    fc = video_filter(layout, vw, vh, W, H, fps, ass_name, color, fx, odur)
    if info["has_audio"]:
        fc += ";" + audio_filter(audio, odur, bool(music), sp)
    cmd += ["-filter_complex", fc, "-map", "[v]"]
    if info["has_audio"]:
        cmd += ["-map", "[aout]", "-c:a", "aac", "-b:a", "192k", "-ar", "48000"]
    else:
        cmd += ["-an"]
    if exp.get("gpu"):
        cmd += ["-c:v", "h264_nvenc", "-preset", "p5", "-rc", "vbr", "-cq", "19", "-b:v", "0",
                "-profile:v", "high"]
    else:
        cmd += ["-c:v", "libx264", "-preset", "medium", "-crf", "18", "-profile:v", "high"]
    cmd += ["-r", str(fps), "-g", str(fps * 2), "-pix_fmt", "yuv420p", "-movflags", "+faststart",
            "-t", f"{odur:.3f}", out_path.name]

    err = tempfile.TemporaryFile()
    try:
        p = subprocess.Popen(cmd, cwd=str(out_path.parent), stdout=subprocess.PIPE, stderr=err,
                             text=True, creationflags=CREATE_NO_WINDOW)
        for line in p.stdout:
            if check:
                try:
                    check()
                except Cancelled:
                    p.kill()
                    p.wait()
                    try:
                        out_path.unlink()
                    except OSError:
                        pass
                    raise
            if line.startswith("out_time_us=") or line.startswith("out_time_ms="):
                try:
                    us = int(line.split("=")[1])
                    if progress and odur > 0:
                        progress(min(99.0, us / 1e6 / odur * 100))
                except ValueError:
                    pass
        p.wait()
        if p.returncode != 0:
            err.seek(0)
            tail = "\n".join(err.read().decode("utf-8", "replace").strip().splitlines()[-12:])
            if exp.get("gpu"):
                return render(src, t_in, dur, layout, out_path, dict(exp, gpu=False), ass_text,
                              audio, progress, check, color, fx)
            raise RuntimeError("Falha ao exportar:\n" + tail)
    finally:
        err.close()
        if ass_name:
            try:
                (out_path.parent / ass_name).unlink()
            except OSError:
                pass
    if progress:
        progress(100)
    return out_path


def render_still(src, t, layout, out_png, width=270, color=None, ass_text=None):
    info = probe(src)
    W, H = width, _even(width * 16 / 9)
    out_png = Path(out_png)
    ass_name = None
    if ass_text:
        ass_name = out_png.stem + ".ass"
        (out_png.parent / ass_name).write_text(ass_text, encoding="utf-8")
    fc = video_filter(layout, info["width"], info["height"], W, H, 30, ass_name, color)
    try:
        run([ffmpeg_bin(), "-y", "-v", "error", "-ss", f"{max(0, t):.3f}", "-i", str(Path(src).resolve()),
             "-filter_complex", fc, "-map", "[v]", "-frames:v", "1", "-q:v", "2", out_png.name],
            cwd=str(out_png.parent))
    finally:
        if ass_name:
            try:
                (out_png.parent / ass_name).unlink()
            except OSError:
                pass


def extract_frame(src, t, png, width=960):
    run([ffmpeg_bin(), "-y", "-v", "error", "-ss", f"{max(0, t):.2f}", "-i", str(src),
         "-frames:v", "1", "-vf", f"scale={width}:-2", "-q:v", "3", str(png)])
    return png


def make_strip_assets(seg, pdir, dur):
    n = 24
    run([ffmpeg_bin(), "-y", "-v", "error", "-i", str(seg), "-vf",
         f"fps={n}/{max(dur, 1):.3f},scale=160:-2,tile={n}x1", "-frames:v", "1", "-q:v", "4",
         str(Path(pdir) / "thumbs.jpg")])
    try:
        run([ffmpeg_bin(), "-y", "-v", "error", "-i", str(seg), "-filter_complex",
             "aformat=channel_layouts=mono,showwavespic=s=2000x160:colors=#8F431A:scale=sqrt",
             "-frames:v", "1", str(Path(pdir) / "wave.png")])
    except RuntimeError:
        pass


# ----------------------------------------------------------------- projetos
def post_text(kind, transcript, streamer, game="", hook_text=None):
    if kind == "sem_contexto":
        titulo = (hook_text or random.choice(HOOKS_SEM_CONTEXTO)).capitalize()
        legenda = "Alguém conseguiu entender? 👀 Comenta aí o que você acha que aconteceu"
        tags = HASHTAGS_SEM_CONTEXTO + HASHTAGS_BASE
    else:
        titulo = random.choice(TITULOS_MELHORES)
        legenda = "O chat não aguentou esse momento 😂 Marca aquele amigo que precisa ver isso"
        tags = list(HASHTAGS_BASE)
    for extra in (game, streamer):
        tag = "#" + re.sub(r"[^0-9a-zA-Z_]", "", (extra or "").lower())
        if len(tag) > 2:
            tags = [tag] + tags
    return {"titulo": titulo, "legenda": legenda, "hashtags": " ".join(tags[:14]),
            "fala": transcript.strip()}


def project_path(pid):
    return PROJ_DIR / pid / "project.json"


def load_project(pid):
    p = json.loads(project_path(pid).read_text(encoding="utf-8"))
    p["color"] = dict(DEFAULT_COLOR, **(p.get("color") or {}))
    p["fx"] = dict(DEFAULT_FX, **(p.get("fx") or {}))
    p["audio"] = dict(DEFAULT_AUDIO, **(p.get("audio") or {}))
    p["export"] = dict(DEFAULT_EXPORT, **(p.get("export") or {}))
    p["style"] = dict(DEFAULT_STYLE, **(p.get("style") or {}))
    return p


def save_project(p):
    p["updated"] = time.time()
    d = PROJ_DIR / p["id"]
    d.mkdir(parents=True, exist_ok=True)
    tmp = d / "project.json.tmp"
    tmp.write_text(json.dumps(p, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, d / "project.json")
    return p


def export_target(p):
    folder = OUT_DIR / safe_name(p.get("streamer") or "Sem streamer") / safe_name(
        p.get("date") or "Sem data") / safe_name(p.get("game") or "Sem jogo")
    label = "melhor_momento" if p.get("kind") == "melhor" else "sem_contexto"
    name = f"{int(p.get('index', 1)):02d}_{label}_{hms(p.get('src_offset', 0) + p['t_in'])}"
    if p.get("name"):
        name = safe_name(p["name"], 50)
    return folder / (name + ".mp4")


def export_project(pid, progress=None, check=None):
    p = load_project(pid)
    seg = PROJ_DIR / pid / p["segment"]
    dur = float(p["t_out"]) - float(p["t_in"])
    sp = _speed(p["fx"])
    W, H = out_size(p["export"]["quality"])
    has_sub = p["style"].get("enabled") and p.get("words")
    hook = p.get("hook") or {}
    ass = make_ass(p.get("words", []), p["t_in"], dur, W, H, p["style"], hook, sp) \
        if (has_sub or (hook.get("enabled") and hook.get("text"))) else None
    target = export_target(p)
    old = p.get("exported")
    render(seg, p["t_in"], dur, p["layout"], target, p["export"], ass, p.get("audio"), progress, check,
           p["color"], p["fx"])
    if old and os.path.normcase(old) != os.path.normcase(str(target)):
        for ext in (".mp4", ".txt", ".srt"):
            try:
                Path(old).with_suffix(ext).unlink()
            except OSError:
                pass
    srt = target.with_suffix(".srt")
    if p["export"].get("srt", True) and has_sub:
        srt.write_text(make_srt(p["words"], p["t_in"], dur, p["style"], sp), encoding="utf-8")
    elif srt.exists():
        srt.unlink()
    post = p.get("post") or {}
    target.with_suffix(".txt").write_text(
        f"TÍTULO:\n{post.get('titulo', '')}\n\nLEGENDA:\n{post.get('legenda', '')}\n\n"
        f"HASHTAGS:\n{post.get('hashtags', '')}\n\nFALA NO CORTE:\n"
        f"{' '.join(w['w'] for w in p.get('words', []) if p['t_in'] <= w['s'] <= p['t_out'])}\n\n"
        f"ORIGEM: {hms(p.get('src_offset', 0) + p['t_in'])} de '{p.get('title', '')}'\n"
        f"{p.get('source_url', '')}\n", encoding="utf-8")
    p = load_project(pid)
    p["exported"] = str(target)
    p["exported_at"] = time.time()
    save_project(p)
    return target


def export_cover(pid, t):
    """capa (JPG 1080x1920) do quadro escolhido, com cor, legenda e gancho"""
    p = load_project(pid)
    seg = PROJ_DIR / pid / p["segment"]
    t = max(0.0, min(float(t), p["seg_dur"] - 0.05))
    hook = p.get("hook") or {}
    ass = make_ass(p.get("words", []), t, 0.5, 1080, 1920, p["style"], hook)
    target = export_target(p)
    target.parent.mkdir(parents=True, exist_ok=True)
    out = target.with_name(target.stem + "_capa.jpg")
    render_still(seg, t, p["layout"], out, 1080, p["color"], ass)
    return out


def measure_loudness(pid):
    """volume final do clipe (LUFS integrado e pico), como vai sair na exportação"""
    p = load_project(pid)
    seg = PROJ_DIR / pid / p["segment"]
    dur = float(p["t_out"]) - float(p["t_in"])
    sp = _speed(p["fx"])
    music = _music_path(p["audio"])
    cmd = [ffmpeg_bin(), "-hide_banner", "-nostats", "-ss", f"{p['t_in']:.3f}", "-t", f"{dur:.3f}",
           "-i", str(seg)]
    if music:
        cmd += ["-stream_loop", "-1", "-i", music]
    fc = audio_filter(p["audio"], dur / sp, bool(music), sp, "m") + ";[m]ebur128=peak=true[o]"
    cmd += ["-filter_complex", fc, "-map", "[o]", "-t", f"{dur / sp:.3f}", "-f", "null", "-"]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                       creationflags=CREATE_NO_WINDOW)
    txt = r.stderr
    summ = txt[txt.rfind("Summary:"):] if "Summary:" in txt else txt
    mi = re.search(r"I:\s*(-?[\d.]+|-inf)\s*LUFS", summ)
    mp = re.search(r"Peak:\s*(-?[\d.]+|-inf)\s*dBFS", summ)
    if not mi:
        raise RuntimeError("Não consegui medir o volume.")
    f = lambda m: None if (not m or "inf" in m.group(1)) else float(m.group(1))
    return {"lufs": f(mi), "peak": f(mp)}


def refresh_poster(p):
    d = PROJ_DIR / p["id"]
    try:
        render_still(d / p["segment"], p["t_in"] + min(2.0, (p["t_out"] - p["t_in"]) / 3),
                     p["layout"], d / "poster.jpg", color=p.get("color"))
    except Exception:
        pass


def list_projects():
    out = []
    if not PROJ_DIR.exists():
        return out
    for f in PROJ_DIR.glob("*/project.json"):
        try:
            p = json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            continue
        out.append({k: p.get(k) for k in (
            "id", "name", "kind", "streamer", "date", "game", "title", "t_in", "t_out", "batch",
            "index", "exported", "created", "updated", "src_offset")})
        out[-1]["exists"] = bool(p.get("exported") and os.path.exists(p["exported"]))
        try:
            out[-1]["folder"] = str(export_target(p).parent)
        except Exception:
            out[-1]["folder"] = str(OUT_DIR)
    out.sort(key=lambda x: (x.get("created") or 0, x.get("index") or 0), reverse=True)
    return out


def delete_project(pid):
    d = PROJ_DIR / pid
    if d.exists() and d.parent == PROJ_DIR:
        shutil.rmtree(d, ignore_errors=True)


# ----------------------------------------------------------------- escolher momentos
def moments_request(pool, scores, kinds, k, n, msgs, video_src, work, dur):
    """dados para a tela 'Escolher momentos': curva de ação + candidatos com miniatura e chat"""
    bins = 900
    curves = {}
    for kd in kinds:
        sc = scores[kd][:n]
        step = max(1, int(np.ceil(n / bins)))
        pad = np.pad(sc, (0, step * int(np.ceil(n / step)) - n), constant_values=float(sc.min()))
        mx = pad.reshape(-1, step).max(axis=1)
        lo, hi = float(np.percentile(mx, 5)), float(mx.max())
        curves[kd] = [round(float(np.clip((v - lo) / (hi - lo + 1e-6), 0, 1)), 3) for v in mx]
    thumbs = Path(work) / "momentos"
    thumbs.mkdir(parents=True, exist_ok=True)
    times = np.array([m[0] for m in msgs]) if msgs else None
    cards = []
    for c in pool:
        t = c["peak"]
        sc = scores[c["kind"]]
        hi = float(np.percentile(sc, 99.9)) + 1e-6
        lo = float(np.percentile(sc, 50))
        val = float(np.clip((sc[int(min(n - 1, t))] - lo) / (hi - lo), 0, 1))
        img = thumbs / f"m_{int(t)}.jpg"
        if video_src and not img.exists():
            try:
                extract_frame(video_src, t, img, 320)
            except Exception:
                pass
        chat = []
        if times is not None:
            i0, i1 = np.searchsorted(times, t), np.searchsorted(times, t + 20)
            seen = set()
            cand = [m[1] for m in msgs[i0:i1] if m[1] and len(m[1]) < 70]
            cand.sort(key=lambda x: (not HYPE_RE.search(x), len(x)))
            for txt in cand:
                key = txt.lower().strip()
                if key in seen:
                    continue
                seen.add(key)
                chat.append(txt)
                if len(chat) >= 4:
                    break
        cards.append({"t": t, "kind": c["kind"], "score": round(val, 3), "manual": bool(c.get("manual")),
                      "img": ("/file?p=" + __import__("urllib.parse").parse.quote(str(img))) if img.exists() else "",
                      "chat": chat})
    for kd in kinds:     # pré-seleciona os k melhores de cada tipo (bem espalhados)
        lst = sorted([c for c in cards if c["kind"] == kd], key=lambda c: -c["score"])
        chosen = []
        for c in lst:
            if all(abs(c["t"] - o["t"]) > max(dur + 10, n / (k * 3.0)) for o in chosen):
                chosen.append(c)
            if len(chosen) >= k:
                break
        for c in chosen:
            c["selected"] = True
    for c in cards:
        c.setdefault("selected", c["manual"])
    cards.sort(key=lambda c: c["t"])
    return {"duration": n, "curves": curves, "cards": cards, "k": k, "kinds": kinds, "dur": dur}


# ----------------------------------------------------------------- pipeline
def run_job(p, ui):
    """
    p: url|file, n_clips, duration, mode, subs, model, lang, hook, fast, use_chat, manual,
       streamer, date, game, title (opcionais, sobrescrevem), use_saved_layout, auto_export,
       export{quality,fps,gpu}, style{...}
    ui: log, progress, check, ask_layout(png_path, saved) -> layout|None
    """
    log, check = ui.log, ui.check
    cfg = load_config()
    COOKIES_BROWSER["v"] = (p.get("cookies") or "").strip().lower()
    dur = float(p["duration"])
    url = (p.get("url") or "").strip()
    info = {}

    ui.progress(2)
    if url:
        log("Lendo informações do link...")
        info = ytdlp_info(url, log, check)
        if info.get("is_live"):
            raise RuntimeError("Essa live ainda está AO VIVO. Espere terminar (virar VOD).")
        meta = summarize_info(info)
        work = WORK_DIR / safe_name(f"{info.get('extractor_key', 'web')}_{info.get('id')}")
    else:
        src_file = Path(p["file"])
        if not src_file.exists():
            raise RuntimeError("Arquivo não encontrado.")
        meta = {"title": src_file.stem, "streamer": "", "game": "",
                "date": datetime.fromtimestamp(src_file.stat().st_mtime).strftime("%Y-%m-%d")}
        work = WORK_DIR / safe_name("local_" + src_file.stem)
    for k in ("streamer", "date", "game", "title"):
        if (p.get(k) or "").strip():
            meta[k] = p[k].strip()
    log(f"   {meta['title']}  |  {meta['streamer'] or '?'}  |  {meta['date']}  |  {meta['game'] or '?'}")
    work.mkdir(parents=True, exist_ok=True)
    check()

    maxh = 2160 if (p.get("export") or {}).get("quality") == "4K" else 1080
    vfmt = f"bv*[height<={maxh}]+ba/b[height<={maxh}]/bv*+ba/b"
    fast = bool(url and p.get("fast"))
    site = (info.get("extractor_key") or "") if info else ""
    msgs = get_chat(url, work, log, check, site) if (url and p.get("use_chat", True)) else []
    ui.progress(10)

    lowres = None
    if url:
        if fast:
            log("Baixando só o áudio para analisar a live inteira...")
            analysis_src, full_src = ytdlp_download(url, work, "ba/b", "audio", log, check=check), None
            if p.get("scenes", True):
                log("Baixando uma cópia leve do vídeo (144p) para achar a ação no jogo...")
                try:
                    lowres = ytdlp_download(url, work, "bv*[height<=240]/wv*", "leve", log, check=check)
                except Cancelled:
                    raise
                except Exception as e:
                    log(f"   cópia leve indisponível ({type(e).__name__}); seguindo sem ela.")
        else:
            log("Baixando o vídeo completo...")
            full_src = analysis_src = ytdlp_download(url, work, vfmt, "video", log, check=check)
    else:
        full_src = analysis_src = src_file
    ui.progress(25)

    log("Analisando o volume...")
    energy = audio_energy(analysis_src, check)
    n = len(energy)
    if n < dur + 10:
        raise RuntimeError("O vídeo é mais curto que a duração do corte.")
    scenes = None
    if p.get("scenes", True):
        log("Analisando a ação no jogo (cortes de cena)...")
        try:
            if lowres:
                scenes = scene_curve(lowres, n, log, check, lowres=True)
            elif full_src:
                scenes = scene_curve(full_src, n, log, check, lowres=False)
        except Cancelled:
            raise
        except Exception as e:
            log(f"   análise de imagem falhou ({type(e).__name__}).")
    if msgs:
        log("Analisando a reação do chat...")
    best, mystery = build_scores(n, msgs, energy, scenes)
    ui.progress(32)

    mode, k = p.get("mode", "melhores"), int(p["n_clips"])
    margin = end_margin = int(min(180, max(8, n * 0.05)))         # pula abertura e despedida
    spread = max(dur + 10, n / (k * 3.0)) if p.get("spread", True) else dur + 5
    kinds = [kd for kd, on in (("melhor", mode in ("melhores", "ambos")),
                               ("sem_contexto", mode in ("sem_contexto", "ambos"))) if on]
    scores = {"melhor": best, "sem_contexto": mystery}
    manual = [{"kind": "melhor", "peak": float(t), "manual": True} for t in (p.get("manual") or []) if 0 <= t < n]

    if p.get("choose_moments"):
        # o usuário escolhe na tela "Escolher momentos"
        pool = list(manual)
        for kd in kinds:
            for i in pick_peaks(scores[kd], max(8, k * 3), dur, [c["peak"] for c in pool], margin,
                                max(dur + 10, n / (k * 8.0)), end_margin):
                pool.append({"kind": kd, "peak": float(i)})
        req = moments_request(pool, scores, kinds, k, n, msgs, lowres or full_src, work, dur)
        chosen = ui.ask_moments(req)
        if chosen is None:
            raise Cancelled()
        queue = [{"kind": c.get("kind", "melhor"), "peak": float(c["t"]), "manual": True} for c in chosen]
        spares = []
        if not queue:
            raise RuntimeError("Nenhum momento escolhido.")
    else:
        queue, spares = list(manual), []
        for kd in kinds:
            got = pick_peaks(scores[kd], k + max(3, k), dur, [c["peak"] for c in queue + spares], margin,
                             spread, end_margin)
            queue += [{"kind": kd, "peak": float(i)} for i in got[:k]]
            spares += [{"kind": kd, "peak": float(i)} for i in got[k:]]
    queue.sort(key=lambda c: (c["kind"] != "melhor", c["peak"]))
    log(f"   {len(queue)} momentos: " + ", ".join(hms(c["peak"]) for c in queue))

    def window(c):
        c["lo"] = max(0.0, c["peak"] - dur - 10)
        c["hi"] = min(float(n), c["peak"] + dur * 0.7 + 10)

    batch = datetime.now().strftime("%Y%m%d%H%M%S")
    PROJ_DIR.mkdir(parents=True, exist_ok=True)
    counter = {"i": 0}

    def prepare(c):
        """baixa/corta o trecho do momento"""
        window(c)
        counter["i"] += 1
        c["pid"] = f"{batch}_{counter['i']:02d}_{uuid.uuid4().hex[:4]}"
        pdir = PROJ_DIR / c["pid"]
        pdir.mkdir(parents=True, exist_ok=True)
        seg = pdir / "segment.mp4"
        if fast:
            got = ytdlp_download(url, work, vfmt, f"trecho_{int(c['lo'])}_{int(c['hi'])}", log,
                                 ranges=[(c["lo"], c["hi"])], check=check)
            shutil.copyfile(got, seg)
        else:
            sinfo = probe(full_src)
            g = max(1, int(round(sinfo["fps"])))
            run([ffmpeg_bin(), "-y", "-v", "error", "-ss", f"{c['lo']:.3f}", "-i", str(full_src),
                 "-t", f"{c['hi'] - c['lo']:.3f}", "-map", "0:v:0", "-map", "0:a:0?",
                 "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", "-g", str(g),
                 "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "256k", "-ar", "48000",
                 "-af", "aresample=async=1:first_pts=0", "-movflags", "+faststart", str(seg)])
        c["seg"] = seg

    log("Preparando os trechos...")
    for i, c in enumerate(queue):
        check()
        prepare(c)
        ui.progress(32 + 20 * (i + 1) / len(queue))

    import autolayout
    split = float(p.get("split") or autolayout.CAM_SHARE)
    key = safe_name(meta["streamer"] or "padrao")
    layouts = cfg.setdefault("layouts", {})
    saved = layouts.get(key)
    log("Procurando a câmera do streamer e a área do jogo...")
    cam = None
    try:
        cam = autolayout.detect_camera([(c["seg"], 0.0, probe(c["seg"])["duration"]) for c in queue], log,
                                       split=split)
    except Exception as e:
        import traceback
        log(f"   detecção automática falhou ({type(e).__name__}: {e}).")
        print(traceback.format_exc(), flush=True)
    if cam is None and saved and saved.get("cam"):
        cam = saved["cam"]
        log("   usando a câmera salva desse streamer.")
    layout = {"cam": cam, "game": None, "split": split}
    if p.get("review_layout"):
        png = work / "quadro.png"
        c0 = queue[0]
        extract_frame(c0["seg"], c0["peak"] - c0["lo"], png)
        got = ui.ask_layout(str(png), layout)
        if got is None:
            raise Cancelled()
        layout = got
    if layout.get("cam"):
        layouts[key] = {"cam": layout["cam"], "game": None, "split": split}
        save_config(cfg)
    check()

    trans = Transcriber(p.get("model", "small"), p.get("lang"), log, gpu=bool((p.get("export") or {}).get("gpu")),
                        check=check) if p.get("subs", True) else None
    style = dict(DEFAULT_STYLE, **(cfg.get("style") or {}), **(p.get("style") or {}))
    style["y"] = float(layout.get("split", 0.30)) if style.get("y_auto", True) else style["y"]
    pids = []
    total = len(queue)
    work_list = list(queue)
    idx = 0
    while work_list:
        check()
        c = work_list.pop(0)
        if "seg" not in c:
            log(f"   preparando o momento reserva {hms(c['peak'])}...")
            prepare(c)
        pdir, seg = PROJ_DIR / c["pid"], c["seg"]
        sinfo = probe(seg)
        words = []
        if trans:
            log(f"[{idx + 1}/{total}] Gerando legenda de {hms(c['peak'])}...")
            words = trans.transcribe(seg)
        off = c["lo"]
        t_in, t_out = refine_window(c["kind"], c["peak"] - off, dur, words, 0.0, sinfo["duration"])
        if words and not c.get("manual") and is_donation_talk(words, t_in, t_out):
            rep = next((x for x in spares if x["kind"] == c["kind"]), None)
            if rep:
                spares.remove(rep)
                log(f"   {hms(c['peak'])} é só leitura de doação/agradecimento; trocando por {hms(rep['peak'])}.")
                shutil.rmtree(pdir, ignore_errors=True)
                work_list.insert(0, rep)
                continue
        idx += 1
        clip_layout = dict(layout)
        if not p.get("review_layout") or not layout.get("game"):
            try:
                g = autolayout.detect_game(seg, t_in, t_out, layout.get("cam"), sinfo["width"] or 1920,
                                           sinfo["height"] or 1080, split=split)
                clip_layout["game"] = g
            except Exception:
                pass
        hook_text = random.choice(HOOKS_SEM_CONTEXTO) if c["kind"] == "sem_contexto" else ""
        game = game_at(info, c["peak"]) if info else ""
        game = (p.get("game") or "").strip() or game or meta.get("game", "")
        proj = {
            "id": c["pid"], "batch": batch, "index": idx, "kind": c["kind"], "name": "",
            "title": meta["title"], "streamer": meta["streamer"], "date": meta["date"], "game": game,
            "source_url": url, "src_offset": off, "peak": c["peak"] - off,
            "segment": "segment.mp4", "seg_dur": sinfo["duration"],
            "width": sinfo["width"], "height": sinfo["height"], "fps": sinfo["fps"],
            "t_in": t_in, "t_out": t_out, "orig_in": t_in, "orig_out": t_out,
            "layout": clip_layout, "words": words, "style": dict(style),
            "hook": {"enabled": bool(hook_text and p.get("hook", True)), "text": hook_text,
                     "bg": "#FCF6F0", "color": "#161210"},
            "audio": dict(DEFAULT_AUDIO), "export": dict(DEFAULT_EXPORT, **(p.get("export") or {})),
            "color": dict(DEFAULT_COLOR, **(cfg.get("color") or {})), "fx": dict(DEFAULT_FX),
            "post": post_text(c["kind"], " ".join(w["w"] for w in words if t_in <= w["s"] <= t_out),
                              meta["streamer"], game, hook_text),
            "created": time.time(), "exported": None,
        }
        save_project(proj)
        log(f"   corte pronto: {hms(off + t_in)} → {hms(off + t_out)} ({t_out - t_in:.0f}s)")
        make_strip_assets(seg, pdir, sinfo["duration"])
        refresh_poster(proj)
        pids.append(c["pid"])
        ui.progress(52 + 48 * idx / total)
    log(f"\nPRONTO! {len(pids)} cortes criados. Abra a Biblioteca ou o Editor para ajustar.")
    return {"batch": batch, "projects": pids}
