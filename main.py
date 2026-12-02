# -*- coding: utf-8 -*-
"""CortesVirais - abre a janela do app."""
import os
import sys
import time
import webbrowser
from pathlib import Path

# app sem console: manda saídas para um log (evita travar bibliotecas que escrevem no console)
if sys.stdout is None or sys.stderr is None:
    _log = Path.home() / "CortesVirais" / "log.txt"
    _log.parent.mkdir(parents=True, exist_ok=True)
    _f = open(_log, "a", encoding="utf-8", buffering=1)
    sys.stdout = sys.stdout or _f
    sys.stderr = sys.stderr or _f

import server

VIDEO_TYPES = ("Vídeos (*.mp4;*.mkv;*.mov;*.flv;*.webm;*.ts)", "Todos os arquivos (*.*)")
AUDIO_TYPES = ("Áudio (*.mp3;*.wav;*.m4a;*.ogg;*.aac;*.flac)", "Todos os arquivos (*.*)")


class Api:
    """Funções chamadas pela interface (window.pywebview.api.*)."""
    window = None

    def pick_file(self, kind="video"):
        import webview
        dlg = getattr(getattr(webview, "FileDialog", None), "OPEN", None) or webview.OPEN_DIALOG
        res = self.window.create_file_dialog(dlg, allow_multiple=False,
                                             file_types=AUDIO_TYPES if kind == "audio" else VIDEO_TYPES)
        if not res:
            return None
        return res[0] if isinstance(res, (list, tuple)) else res


def main():
    port = server.start(int(os.environ.get("CORTESVIRAIS_PORT", "0")))
    url = f"http://127.0.0.1:{port}/"
    try:
        import webview
    except ImportError:
        webbrowser.open(url)
        print("Aberto no navegador:", url)
        while True:
            time.sleep(3600)
    api = Api()
    api.window = webview.create_window("CortesVirais", url, js_api=api, width=1440, height=900,
                                       min_size=(1180, 740), background_color="#EFE7DA")
    try:
        webview.start(gui="edgechromium" if os.name == "nt" else None, private_mode=False)
    except Exception as e:  # sem WebView2: abre no navegador
        print("Janela própria indisponível:", e)
        webbrowser.open(url)
        while True:
            time.sleep(3600)


if __name__ == "__main__":
    main()
