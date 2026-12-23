"""Servidor local (solo 127.0.0.1) que conecta la interfaz con el motor."""
import json
import os
import re
import subprocess
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlparse

from . import engine, files, paths, setup_gpu

EXTS = ["mp4", "mov", "mkv", "avi", "webm", "m4v", "m4a", "wav", "mp3", "flac", "ogg", "aac"]
LANGS = ("auto", "es", "en", "pt", "fr")
JOBS = {}
OUTPUTS = set()              # rutas que la app creó (las únicas que puede abrir)
WORK_LOCK = threading.Lock()  # un trabajo a la vez (una sola GPU)
STATE = {"last_ping": time.time(), "working": False}
PICKER = None                # función que abre el selector nativo (la pone main.py)


# ---------------------------------------------------------------- trabajo
def run_job(job):
    cancelled = lambda: job.get("cancel", False)  # noqa: E731
    with WORK_LOCK:
        STATE["working"] = True
        try:
            for item in job["items"]:
                if cancelled():
                    item.update(state="cancelled", status="Cancelado")
                    continue
                process(item, job["opts"], cancelled)
        finally:
            STATE["working"] = False
            job["done"] = True


def process(item, o, cancelled=lambda: False):
    t0 = time.time()
    src = item["src"]
    folder, name = os.path.split(src)
    is_mp3 = name.lower().endswith(".mp3")
    # Un MP3 se deja como está, salvo que se pida «Volumen YouTube»: entonces sale otro MP3 a −14 LUFS
    new_mp3 = o["mp3"] and (not is_mp3 or o["norm"])
    # Nunca se sobrescribe: si ya existe «nombre.mp3/.txt/.srt», se usa «nombre (1)…»
    exts = ([".mp3"] if new_mp3 else []) + ([".txt", ".srt"] if o["txt"] else [])
    base = files.free_base(folder, os.path.splitext(name)[0], exts)
    mp3 = base + ".mp3" if new_mp3 else src
    made = []
    try:
        if not os.path.isfile(src):
            raise RuntimeError("No encuentro el archivo.")
        if new_mp3:
            item["status"] = "Extrayendo audio…"
            share = 0.25 if o["txt"] else 1.0
            mp3 = engine.to_mp3(src, mp3, o["norm"], lambda p: item.__setitem__("progress", p * share), cancelled)
            made.append(mp3)
        if o["txt"]:
            start = 0.25 if new_mp3 else 0.0

            def emit(**kw):
                if "status" in kw:
                    item["status"] = kw["status"]
                if kw.get("reset_text"):
                    item["text"] = ""
                if kw.get("progress") is not None:
                    item["progress"] = start + (1 - start) * kw["progress"]
                if kw.get("text"):
                    item["text"] += (" " if item["text"] else "") + kw["text"]

            r = engine.transcribe(mp3 if o["mp3"] else src, base,
                                  None if o["lang"] == "auto" else o["lang"], emit, cancelled)
            with open(r["txt"], encoding="utf-8") as f:
                item["text"] = f.read().strip()
            item["device"] = r["device"]
            made += [r["txt"], r["srt"]]
        item.update(progress=1.0, outputs=made, state="ok",
                    status=f"✓ Listo en {round(time.time() - t0)} s")
        OUTPUTS.update(made)
    except engine.Cancelled:
        # Lo ya terminado de este archivo (p. ej. el MP3) se conserva y se puede abrir.
        OUTPUTS.update(made)
        item.update(state="cancelled", status="Cancelado", outputs=made)
    except Exception as e:
        OUTPUTS.update(made)
        item.update(state="error", status="Error", error=str(e), outputs=made)


# ---------------------------------------------------------------- HTTP
FONTS = {"figtree-latin.woff2", "figtree-latin-ext.woff2"}   # fuente de la interfaz, incluida (sin internet)


class BadRequest(Exception):
    pass


class Handler(BaseHTTPRequestHandler):
    origin = ""
    hosts = ()      # cabeceras Host válidas: la dirección del propio servidor

    def log_message(self, *a):
        pass

    def send(self, code=200, body=b"", ctype="application/json"):
        if isinstance(body, (dict, list)):
            body = json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def body(self):
        try:
            n = int(self.headers.get("Content-Length") or 0)
            b = json.loads(self.rfile.read(n) or b"{}")
        except ValueError:
            raise BadRequest("JSON no válido")
        if not isinstance(b, dict):
            raise BadRequest("Se esperaba un objeto JSON")
        return b

    def host_ok(self):
        """Solo se atiende a peticiones dirigidas a 127.0.0.1:<puerto>: una página de internet que
        consiga que su dominio apunte a 127.0.0.1 (DNS rebinding) llega con otra cabecera Host."""
        if (self.headers.get("Host") or "").lower() in self.hosts:
            return True
        self.send(403, {"error": "host no permitido"})
        return False

    def do_GET(self):
        if not self.host_ok():
            return
        u = urlparse(self.path)
        if u.path.startswith("/fonts/") and u.path[7:] in FONTS:
            with open(paths.ui_file(u.path[1:]), "rb") as f:
                return self.send(200, f.read(), "font/woff2")
        if u.path == "/":
            with open(paths.ui_file("index.html"), "rb") as f:
                return self.send(200, f.read(), "text/html")
        if u.path == "/icon.png":
            with open(paths.ui_file("icon.png"), "rb") as f:
                return self.send(200, f.read(), "image/png")
        if u.path == "/api/ping":
            STATE["last_ping"] = time.time()
            return self.send(200, {"ok": True})
        if u.path == "/api/status":
            return self.send(200, setup_gpu.status())
        if u.path == "/api/setup":
            return self.send(200, setup_gpu.STATE)
        m = re.match(r"/api/job/([\w-]+)$", u.path)
        if m and m[1] in JOBS:
            return self.send(200, JOBS[m[1]])
        self.send(404, {"error": "no encontrado"})

    def do_POST(self):
        if not self.host_ok():
            return
        u = urlparse(self.path)
        if self.headers.get("Origin") not in (None, self.origin):
            return self.send(403, {"error": "origen no permitido"})
        try:
            return self.post(u)
        except BadRequest as e:
            return self.send(400, {"error": str(e)})

    def post(self, u):
        if u.path == "/api/setup":
            setup_gpu.start()
            return self.send(200, {"ok": True})
        if u.path == "/api/pick":
            picked = PICKER() if PICKER else []
            return self.send(200, {"files": [f for f in picked or [] if os.path.isfile(f)]})
        if u.path == "/api/upload":
            name = os.path.basename(unquote(parse_qs(u.query).get("name", ["archivo"])[0]))
            if name.rsplit(".", 1)[-1].lower() not in EXTS:
                return self.send(400, {"error": "Formato no admitido"})
            os.makedirs(paths.DROP_DIR, exist_ok=True)
            # Se copia a un temporal y se renombra a un nombre libre: un archivo con el
            # mismo nombre (otro video, o uno que sigue en cola) no se pisa.
            dest = os.path.join(paths.DROP_DIR, name)
            tmp = files.temp_beside(dest)
            left = int(self.headers.get("Content-Length") or 0)
            try:
                with open(tmp, "wb") as f:
                    while left > 0:
                        chunk = self.rfile.read(min(left, 1 << 20))
                        if not chunk:
                            break
                        f.write(chunk)
                        left -= len(chunk)
                if left > 0:
                    files.remove_quietly(tmp)
                    return self.send(400, {"error": "La copia se interrumpió"})
                dest = files.commit_new(tmp, dest)
            except BaseException:
                files.remove_quietly(tmp)
                raise
            return self.send(200, {"path": dest})
        if u.path == "/api/start":
            b = self.body()
            given = b.get("files")
            opts = {k: bool(b.get(k)) for k in ("mp3", "txt", "norm")}
            opts["lang"] = b.get("lang") if b.get("lang") in LANGS else "auto"
            jid = uuid.uuid4().hex[:10]
            JOBS[jid] = {"done": False, "opts": opts, "items": [
                {"src": p, "name": os.path.basename(p), "status": "En cola", "progress": 0.0,
                 "text": "", "outputs": [], "state": "wait", "error": "", "device": ""}
                for p in (given if isinstance(given, list) else []) if isinstance(p, str)]}
            threading.Thread(target=run_job, args=(JOBS[jid],), daemon=True).start()
            return self.send(200, {"id": jid})
        if u.path == "/api/cancel":
            jid = self.body().get("id")
            job = JOBS.get(jid) if isinstance(jid, str) else None
            if not job:
                return self.send(404, {"error": "trabajo no encontrado"})
            job["cancel"] = True     # el trabajo se detiene en cuanto puede (ffmpeg o entre segmentos)
            return self.send(200, {"ok": True})
        if u.path == "/api/open":
            b = self.body()
            path = b.get("path", "")
            if path not in OUTPUTS:
                return self.send(403, {"error": "ruta no permitida"})
            if b.get("folder"):
                subprocess.Popen(["explorer", "/select,", path])
            else:
                os.startfile(path)
            return self.send(200, {"ok": True})
        self.send(404, {"error": "no encontrado"})


def make_server():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    port = srv.server_address[1]
    Handler.origin = f"http://127.0.0.1:{port}"
    Handler.hosts = (f"127.0.0.1:{port}", f"localhost:{port}")
    return srv
