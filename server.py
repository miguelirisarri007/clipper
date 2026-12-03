# -*- coding: utf-8 -*-
"""Servidor local (só 127.0.0.1) que liga a interface ao motor."""
import os
import json
import queue
import shutil
import threading
import traceback
import mimetypes
from pathlib import Path
from urllib.parse import urlparse, unquote, quote
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler

import core

UI_DIR = core.HERE / "ui"
mimetypes.add_type("text/javascript", ".js")
mimetypes.add_type("text/css", ".css")


# ----------------------------------------------------------------- gerador de cortes
class Job:
    def __init__(self):
        self.lock = threading.Lock()
        self.reset()

    def reset(self):
        self.running = False
        self.progress = 0
        self.log = []
        self.layout_req = None
        self.moments_req = None
        self.moments_res = None
        self.layout_ev = threading.Event()
        self.layout_res = None
        self.cancel = threading.Event()
        self.result = None
        self.error = None

    def state(self):
        return {"running": self.running, "progress": round(self.progress, 1), "log": self.log[-400:],
                "layout_req": self.layout_req, "moments_req": self.moments_req, "result": self.result, "error": self.error}

    def start(self, params):
        with self.lock:
            if self.running:
                raise RuntimeError("Já existe uma geração em andamento.")
            self.reset()
            self.running = True
        threading.Thread(target=self._run, args=(params,), daemon=True).start()

    def _run(self, params):
        job = self

        class UI:
            def log(self, s):
                job.log.append(str(s))

            def progress(self, v):
                job.progress = float(v)

            def check(self):
                if job.cancel.is_set():
                    raise core.Cancelled()

            def ask_layout(self, png, saved):
                job.layout_ev.clear()
                job.layout_req = {"img": "/file?p=" + quote(png), "saved": saved}
                while not job.layout_ev.wait(0.25):
                    self.check()
                job.layout_req = None
                return job.layout_res

            def ask_moments(self, req):
                job.layout_ev.clear()
                job.moments_req = req
                while not job.layout_ev.wait(0.25):
                    self.check()
                job.moments_req = None
                return job.moments_res

        try:
            self.result = core.run_job(params, UI())
            if params.get("auto_export"):
                for pid in self.result["projects"]:
                    TASKS.add("export", pid)
                self.log.append("Exportação automática iniciada (veja na Biblioteca).")
            self.progress = 100
        except core.Cancelled:
            self.log.append("Cancelado.")
        except Exception as e:
            self.error = str(e)
            self.log.append("\nERRO: " + str(e))
            self.log.append(traceback.format_exc(limit=4))
        finally:
            self.running = False
            self.layout_req = None
            self.moments_req = None


JOB = Job()


# ----------------------------------------------------------------- fila de exportação
class Tasks:
    def __init__(self):
        self.q = queue.Queue()
        self.status = {}        # pid -> {state, progress, msg, kind}
        self.cancel = set()
        threading.Thread(target=self._worker, daemon=True).start()

    def add(self, kind, pid, extra=None):
        st = self.status.get(pid)
        if st and st["state"] in ("fila", "rodando"):
            return
        self.cancel.discard(pid)
        self.status[pid] = {"state": "fila", "progress": 0, "msg": "", "kind": kind}
        self.q.put((kind, pid, extra or {}))

    def _worker(self):
        while True:
            kind, pid, extra = self.q.get()
            st = self.status[pid]
            if pid in self.cancel:
                st.update(state="cancelado")
                continue
            st["state"] = "rodando"

            def prog(v):
                st["progress"] = round(v, 1)

            def check():
                if pid in self.cancel:
                    raise core.Cancelled()
            try:
                if kind == "export":
                    out = core.export_project(pid, prog, check)
                    st.update(state="ok", progress=100, msg=str(out))
                elif kind == "transcribe":
                    p = core.load_project(pid)
                    t = core.Transcriber(extra.get("model", "small"), extra.get("lang"), lambda s: None)
                    p2 = core.load_project(pid)
                    p2["words"] = t.transcribe(core.PROJ_DIR / pid / p["segment"])
                    core.save_project(p2)
                    st.update(state="ok", progress=100)
            except core.Cancelled:
                st.update(state="cancelado")
            except Exception as e:
                st.update(state="erro", msg=str(e))
                traceback.print_exc()


TASKS = Tasks()


# ----------------------------------------------------------------- HTTP
def _allowed_file(p):
    try:
        rp = Path(p).resolve()
    except Exception:
        return False
    return any(str(rp).startswith(str(base.resolve())) for base in (core.APP_DIR,))


class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    # util
    def _json(self, obj, code=200):
        b = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(b)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(b)

    def _body(self):
        n = int(self.headers.get("Content-Length") or 0)
        return json.loads(self.rfile.read(n).decode("utf-8")) if n else {}

    def _file(self, path, cache=False):
        path = Path(path)
        if not path.is_file():
            self.send_error(404)
            return
        size = path.stat().st_size
        ctype = mimetypes.guess_type(str(path))[0] or "application/octet-stream"
        rng = self.headers.get("Range")
        start, end = 0, size - 1
        if rng and rng.startswith("bytes="):
            a, _, b = rng[6:].partition("-")
            if a:
                start = int(a)
                end = int(b) if b else size - 1
            else:
                start = max(0, size - int(b))
            end = min(end, size - 1)
            self.send_response(206)
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        else:
            self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(end - start + 1))
        self.send_header("Cache-Control", "max-age=3600" if cache else "no-cache")
        self.end_headers()
        try:
            with open(path, "rb") as f:
                f.seek(start)
                left = end - start + 1
                while left > 0:
                    chunk = f.read(min(512 * 1024, left))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    left -= len(chunk)
        except (ConnectionResetError, BrokenPipeError, ConnectionAbortedError):
            pass

    # GET
    def do_GET(self):
        u = urlparse(self.path)
        path = unquote(u.path)
        q = dict(x.split("=", 1) for x in u.query.split("&") if "=" in x)
        try:
            if path == "/" or path == "/index.html":
                return self._file(UI_DIR / "index.html")
            if path.startswith("/ui/"):
                f = (UI_DIR / path[4:]).resolve()
                if str(f).startswith(str(UI_DIR.resolve())):
                    return self._file(f)
                return self.send_error(403)
            if path.startswith("/media/"):
                _, _, pid, name = path.split("/", 3)
                f = (core.PROJ_DIR / pid / name).resolve()
                if str(f).startswith(str(core.PROJ_DIR.resolve())):
                    return self._file(f)
                return self.send_error(403)
            if path == "/file":
                p = unquote(q.get("p", ""))
                if _allowed_file(p) or (p and os.path.isfile(p) and p.lower().endswith(
                        (".mp3", ".wav", ".m4a", ".ogg", ".aac", ".flac"))):
                    return self._file(p)
                return self.send_error(403)
            if path == "/api/state":
                cfg = core.load_config()
                return self._json({"config": cfg, "out_dir": str(core.OUT_DIR),
                                   "defaults": {"style": core.DEFAULT_STYLE, "audio": core.DEFAULT_AUDIO,
                                                "export": core.DEFAULT_EXPORT, "color": core.DEFAULT_COLOR,
                                                "fx": core.DEFAULT_FX},
                                   "hooks": core.HOOKS_SEM_CONTEXTO})
            if path == "/api/job":
                return self._json(JOB.state())
            if path == "/api/library":
                items = core.list_projects()
                for it in items:
                    st = TASKS.status.get(it["id"])
                    it["task"] = st
                return self._json({"items": items, "out_dir": str(core.OUT_DIR)})
            if path.startswith("/api/project/"):
                pid = path.split("/")[3]
                p = core.load_project(pid)
                p["task"] = TASKS.status.get(pid)
                p["target"] = str(core.export_target(p))
                return self._json(p)
            if path == "/api/tasks":
                return self._json(TASKS.status)
            self.send_error(404)
        except FileNotFoundError:
            self._json({"error": "Não encontrado."}, 404)
        except Exception as e:
            traceback.print_exc()
            self._json({"error": str(e)}, 500)

    # POST
    def do_POST(self):
        path = urlparse(self.path).path
        try:
            b = self._body()
            if path == "/api/info":
                try:
                    core.COOKIES_BROWSER["v"] = (b.get("cookies") or "").lower()
                    info = core.ytdlp_info(b["url"], timeout=120)
                except ImportError:
                    return self._json({"error": "yt-dlp não instalado."}, 400)
                return self._json(core.summarize_info(info))
            if path == "/api/job/start":
                params = b
                params["manual"] = [t for t in (core.parse_time(x) for x in
                                                 str(b.get("manual") or "").split(",")) if t is not None]
                cfg = core.load_config()
                cfg["last"] = {k: v for k, v in b.items() if k not in ("url", "file", "manual",
                                                                     "streamer", "game", "date", "title")}
                core.save_config(cfg)
                JOB.start(params)
                return self._json({"ok": True})
            if path == "/api/job/cancel":
                JOB.cancel.set()
                return self._json({"ok": True})
            if path == "/api/job/moments":
                JOB.moments_res = b.get("selected")
                JOB.layout_ev.set()
                return self._json({"ok": True})
            if path == "/api/job/layout":
                JOB.layout_res = b.get("layout")
                JOB.layout_ev.set()
                return self._json({"ok": True})
            if path.startswith("/api/project/"):
                parts = path.split("/")
                pid, action = parts[3], (parts[4] if len(parts) > 4 else "save")
                if action == "save":
                    old = core.load_project(pid)
                    for k in ("id", "segment", "seg_dur", "width", "height", "created", "exported"):
                        b.pop(k, None)
                    b.pop("task", None)
                    b.pop("target", None)
                    layout_changed = (b.get("layout") != old.get("layout") or b.get("t_in") != old.get("t_in")
                                      or b.get("color") != old.get("color"))
                    old.update(b)
                    core.save_project(old)
                    if layout_changed:
                        threading.Thread(target=core.refresh_poster, args=(old,), daemon=True).start()
                    return self._json({"ok": True, "target": str(core.export_target(old))})
                if action == "export":
                    TASKS.add("export", pid)
                    return self._json({"ok": True})
                if action == "loudness":
                    return self._json(core.measure_loudness(pid))
                if action == "cover":
                    out = core.export_cover(pid, float(b.get("t", 0)))
                    return self._json({"ok": True, "path": str(out)})
                if action == "cancel":
                    TASKS.cancel.add(pid)
                    return self._json({"ok": True})
                if action == "transcribe":
                    TASKS.add("transcribe", pid, b)
                    return self._json({"ok": True})
                if action == "delete":
                    core.delete_project(pid)
                    TASKS.status.pop(pid, None)
                    return self._json({"ok": True})
                if action == "save_layout_default":
                    p = core.load_project(pid)
                    cfg = core.load_config()
                    cfg.setdefault("layouts", {})[core.safe_name(p.get("streamer") or "padrao")] = p["layout"]
                    core.save_config(cfg)
                    return self._json({"ok": True})
                if action == "apply_batch":
                    p = core.load_project(pid)
                    keys = b.get("keys", ["layout"])
                    n = 0
                    for it in core.list_projects():
                        if it["batch"] == p["batch"] and it["id"] != pid:
                            q = core.load_project(it["id"])
                            for k in keys:
                                if k == "style":
                                    keep_words = q.get("words")
                                    q["style"] = dict(p["style"])
                                    q["words"] = keep_words
                                else:
                                    q[k] = p[k]
                            core.save_project(q)
                            if "layout" in keys:
                                threading.Thread(target=core.refresh_poster, args=(q,), daemon=True).start()
                            n += 1
                    return self._json({"ok": True, "count": n})
            if path == "/api/open":
                t = b.get("target", "cortes")
                if t == "cortes":
                    core.OUT_DIR.mkdir(parents=True, exist_ok=True)
                    core.open_path(core.OUT_DIR)
                elif t == "file" and b.get("path") and os.path.exists(b["path"]):
                    if os.name == "nt":
                        import subprocess
                        subprocess.Popen(["explorer", "/select,", os.path.normpath(b["path"])])
                    else:
                        core.open_path(os.path.dirname(b["path"]))
                elif t == "folder" and b.get("path"):
                    core.open_path(b["path"])
                return self._json({"ok": True})
            if path == "/api/color_default":
                cfg = core.load_config()
                cfg["color"] = b
                core.save_config(cfg)
                return self._json({"ok": True})
            if path == "/api/style_default":
                cfg = core.load_config()
                cfg["style"] = b
                core.save_config(cfg)
                return self._json({"ok": True})
            self.send_error(404)
        except Exception as e:
            traceback.print_exc()
            self._json({"error": str(e)}, 500)


class FastServer(ThreadingHTTPServer):
    daemon_threads = True

    def server_bind(self):
        # o padrão faz busca de DNS reverso (getfqdn), que no Windows pode demorar
        import socketserver
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = "127.0.0.1", self.server_address[1]


def start(port=0):
    core.APP_DIR.mkdir(parents=True, exist_ok=True)
    srv = FastServer(("127.0.0.1", port), H)
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv.server_address[1]
