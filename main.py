# -*- coding: utf-8 -*-
"""Clipado - abre a janela do app."""
import os
import sys
import time
import webbrowser
from pathlib import Path

# versão antiga (CortesVirais): leva cortes e configurações para a pasta nova
_old, _new = Path.home() / "CortesVirais", Path.home() / "Clipado"
if _old.is_dir() and not _new.exists():
    try:
        _old.rename(_new)
    except OSError:
        pass

# app sem console: manda saídas para um log (evita travar bibliotecas que escrevem no console)
if sys.stdout is None or sys.stderr is None:
    _log = Path.home() / "Clipado" / "log.txt"
    _log.parent.mkdir(parents=True, exist_ok=True)
    _f = open(_log, "a", encoding="utf-8", buffering=1)
    sys.stdout = sys.stdout or _f
    sys.stderr = sys.stderr or _f

import server

VIDEO_TYPES = ("Vídeos (*.mp4;*.mkv;*.mov;*.flv;*.webm;*.ts)", "Todos os arquivos (*.*)")
AUDIO_TYPES = ("Áudio (*.mp3;*.wav;*.m4a;*.ogg;*.aac;*.flac)", "Todos os arquivos (*.*)")


class Api:
    """Funções chamadas pela interface (window.pywebview.api.*).

    IMPORTANTE: nada de atributos públicos aqui. O pywebview percorre todos os
    atributos públicos deste objeto; guardar a janela num atributo público fazia
    ele entrar na janela (window.dom...), que executa JavaScript e esperava a
    própria página -> o app travava ("Não respondendo").
    """

    def __init__(self):
        self._window = None

    def pick_file(self, kind="video"):
        import webview
        dlg = getattr(getattr(webview, "FileDialog", None), "OPEN", None) or webview.OPEN_DIALOG
        res = self._window.create_file_dialog(dlg, allow_multiple=False,
                                              file_types=AUDIO_TYPES if kind == "audio" else VIDEO_TYPES)
        if not res:
            return None
        return res[0] if isinstance(res, (list, tuple)) else res


def selftest(url):
    """Clipado.exe --selftest URL : testa a leitura do link e grava no log.txt"""
    import core
    print("SELFTEST inicio", url, flush=True)
    print("SELFTEST ffmpeg:", core.ffmpeg_bin(), flush=True)
    t = time.time()
    try:
        info = core.ytdlp_info(url, log=lambda s: print(s, flush=True), timeout=150)
        print("SELFTEST OK:", info.get("title"), "| formatos:", len(info.get("formats") or []),
              "| jogo:", core.game_at(info), "|", round(time.time() - t, 1), "s", flush=True)
    except Exception as e:
        print("SELFTEST FALHOU:", repr(e)[:600], "|", round(time.time() - t, 1), "s", flush=True)


def selftest_job(src, n=2, dur=30, model="medium", lang="pt"):
    """Clipado.exe --selftest-job ARQUIVO_OU_LINK [n] [dur] [modelo] [idioma]: gera cortes completos e exporta"""
    import core
    t0 = time.time()
    print("SELFTEST-JOB inicio", src, flush=True)

    class UI:
        def log(self, s):
            print(time.strftime("%H:%M:%S"), s, flush=True)

        def progress(self, v):
            pass

        def check(self):
            pass

        def ask_layout(self, png, saved):
            return saved

        def ask_moments(self, req):
            sel = [c for c in req["cards"] if c.get("selected")]
            print("SELFTEST-JOB momentos sugeridos:", [(round(c["t"]), c["kind"], c["score"], c["chat"][:2]) for c in sel], flush=True)
            return sel
    params = {"n_clips": int(n), "duration": float(dur), "mode": "ambos" if int(n) > 1 else "melhores",
              "subs": True, "model": model, "lang": lang, "fast": True, "use_chat": True, "hook": True,
              "choose_moments": True, "scenes": True,
              "export": {"quality": "1080p", "fps": 30, "gpu": False}}
    params["url" if src.startswith("http") else "file"] = src
    try:
        r = core.run_job(params, UI())
        for pid in r["projects"]:
            p = core.load_project(pid)
            out = core.export_project(pid)
            inf = core.probe(out)
            print(f"SELFTEST-JOB CLIPE {out.name}: {inf['width']}x{inf['height']} {inf['duration']:.1f}s "
                  f"audio={inf['has_audio']} palavras={len(p['words'])} cam={p['layout'].get('cam')} "
                  f"jogo={p['layout'].get('game')}", flush=True)
            print("SELFTEST-JOB FALA:", " ".join(w["w"] for w in p["words"] if p["t_in"] <= w["s"] <= p["t_out"])[:300],
                  flush=True)
        print(f"SELFTEST-JOB OK em {time.time() - t0:.0f}s -> {core.OUT_DIR}", flush=True)
    except Exception as e:
        import traceback
        traceback.print_exc()
        print(f"SELFTEST-JOB FALHOU em {time.time() - t0:.0f}s: {e!r}"[:900], flush=True)


def main():
    if "--selftest-job" in sys.argv:
        a = sys.argv[sys.argv.index("--selftest-job") + 1:]
        selftest_job(*a)
        return
    if "--selftest" in sys.argv:
        for u in sys.argv[sys.argv.index("--selftest") + 1:]:
            selftest(u)
        return
    port = server.start(int(os.environ.get("CLIPADO_PORT", "0")))
    url = f"http://127.0.0.1:{port}/"
    print(time.strftime("%Y-%m-%d %H:%M:%S"), "Clipado iniciado em", url, flush=True)
    try:
        import webview
    except ImportError:
        webbrowser.open(url)
        while True:
            time.sleep(3600)
    api = Api()
    api._window = webview.create_window("Clipado", url, js_api=api, width=1440, height=900,
                                        min_size=(1180, 740), background_color="#F1E9DE")
    try:
        webview.start(gui="edgechromium" if os.name == "nt" else None, private_mode=False)
    except Exception as e:  # sem WebView2: abre no navegador
        print("Janela própria indisponível:", e, flush=True)
        webbrowser.open(url)
        while True:
            time.sleep(3600)


if __name__ == "__main__":
    main()
