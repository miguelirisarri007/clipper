# -*- coding: utf-8 -*-
"""Monta o Clipado.exe com PyInstaller (usado pelo CRIAR_INSTALADOR.bat e pelo GitHub)."""
import importlib.util
import sys

import PyInstaller.__main__

PKGS = ["faster_whisper", "ctranslate2", "yt_dlp", "yt_dlp_ejs", "chat_downloader", "tokenizers",
        "webview", "av", "onnxruntime"]

args = ["--noconfirm", "--windowed", "--name", "Clipado", "--icon", "icon.ico",
        "--add-data", "ui;ui" if sys.platform == "win32" else "ui:ui",
        "--add-data", "assets;assets" if sys.platform == "win32" else "assets:assets",
        "--hidden-import", "autolayout", "--hidden-import", "cv2"]
for p in PKGS:
    if importlib.util.find_spec(p):
        args += ["--collect-all", p]
    else:
        print(f"[build] pacote ausente, ignorado: {p}")
PyInstaller.__main__.run(args + ["main.py"])
