"""Preparación de la primera vez: librerías de la GPU (NVIDIA) y modelo de transcripción.

Las DLL de CUDA salen de los wheels oficiales de NVIDIA publicados en PyPI y el
modelo de Hugging Face. Todo se guarda en la carpeta de datos (paths.DATA), así que
el instalador se mantiene ligero y, tras la primera vez, la app funciona sin internet.
"""
import json
import os
import shutil
import subprocess
import tempfile
import threading
import urllib.request
import zipfile

from . import __version__, paths

NOWIN = 0x08000000
UA = {"User-Agent": f"ComarcaAudio/{__version__}"}

# Versiones probadas con ctranslate2 4.x (CUDA 12 + cuDNN 9)
CUDA_WHEELS = [
    ("nvidia-cublas-cu12", "12.9.2.10"),
    ("nvidia-cudnn-cu12", "9.29.0.40"),
    ("nvidia-cuda-nvrtc-cu12", "12.9.86"),
]
REQUIRED_DLLS = ["cublas64_12.dll", "cublasLt64_12.dll", "cudnn64_9.dll", "cudnn_ops64_9.dll"]

MODEL_REPO = "mobiuslabsgmbh/faster-whisper-large-v3-turbo"
MODEL_FILES = ["config.json", "preprocessor_config.json", "tokenizer.json", "vocabulary.json", "model.bin"]

STATE = {"running": False, "label": "", "done": 0, "total": 0, "error": "", "finished": False}
_lock = threading.Lock()


def has_nvidia():
    try:
        r = subprocess.run(["nvidia-smi", "-L"], capture_output=True, timeout=10, creationflags=NOWIN)
        return r.returncode == 0 and b"GPU" in r.stdout
    except Exception:
        return False


def gpu_name():
    try:
        r = subprocess.run(["nvidia-smi", "--query-gpu=name", "--format=csv,noheader"],
                           capture_output=True, timeout=10, creationflags=NOWIN)
        return r.stdout.decode("utf-8", "replace").strip().splitlines()[0]
    except Exception:
        return ""


def cuda_ready():
    return all(os.path.isfile(os.path.join(paths.CUDA_DIR, d)) for d in REQUIRED_DLLS)


def model_ready():
    return all(os.path.isfile(os.path.join(paths.MODEL_DIR, f)) for f in MODEL_FILES)


def status():
    gpu = has_nvidia()
    need_cuda = gpu and not cuda_ready()
    return {"version": __version__, "gpu": gpu, "gpu_name": gpu_name() if gpu else "",
            "cuda": cuda_ready(), "model": model_ready(),
            "setup_needed": need_cuda or not model_ready(), "portable": paths.PORTABLE}


# ------------------------------------------------------------------ descargas
def _download(url, dest, label):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=60) as r, open(dest + ".part", "wb") as f:
        STATE["label"] = label
        while True:
            chunk = r.read(1 << 20)
            if not chunk:
                break
            f.write(chunk)
            STATE["done"] += len(chunk)
    os.replace(dest + ".part", dest)


def _size(url):
    req = urllib.request.Request(url, headers=UA, method="HEAD")
    with urllib.request.urlopen(req, timeout=60) as r:
        return int(r.headers.get("Content-Length") or 0)


def _wheel_url(pkg, ver):
    with urllib.request.urlopen(urllib.request.Request(
            f"https://pypi.org/pypi/{pkg}/{ver}/json", headers=UA), timeout=60) as r:
        info = json.load(r)
    for u in info["urls"]:
        if u["filename"].endswith("win_amd64.whl"):
            return u["url"], u["size"]
    raise RuntimeError(f"No hay paquete para Windows de {pkg} {ver}")


def _run(include_cuda):
    tmp = tempfile.mkdtemp(prefix="comarca-audio-")
    try:
        jobs = []  # (url, tamaño, destino, etiqueta, es_wheel)
        STATE["label"] = "Calculando descarga…"
        if include_cuda and not cuda_ready():
            for pkg, ver in CUDA_WHEELS:
                url, size = _wheel_url(pkg, ver)
                jobs.append((url, size, os.path.join(tmp, f"{pkg}.whl"), "Librerías de la GPU (NVIDIA)", True))
        if not model_ready():
            for name in MODEL_FILES:
                if os.path.isfile(os.path.join(paths.MODEL_DIR, name)):
                    continue
                url = f"https://huggingface.co/{MODEL_REPO}/resolve/main/{name}"
                jobs.append((url, _size(url), os.path.join(paths.MODEL_DIR, name),
                             "Modelo de transcripción (Whisper large-v3-turbo)", False))
        STATE["total"] = sum(j[1] for j in jobs)
        STATE["done"] = 0
        for url, _, dest, label, is_wheel in jobs:
            _download(url, dest, label)
            if is_wheel:
                STATE["label"] = "Instalando librerías de la GPU…"
                with zipfile.ZipFile(dest) as z:
                    for m in z.namelist():
                        if m.startswith("nvidia/") and m.lower().endswith(".dll"):
                            with z.open(m) as src, open(os.path.join(paths.CUDA_DIR, os.path.basename(m)), "wb") as out:
                                shutil.copyfileobj(src, out, 1 << 20)
                os.remove(dest)
        STATE["label"] = "¡Listo!"
        STATE["finished"] = True
    except Exception as e:
        STATE["error"] = f"No se pudo completar la descarga: {e}. Revisa tu conexión a internet y vuelve a intentar."
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        STATE["running"] = False


def start():
    with _lock:
        if STATE["running"]:
            return
        STATE.update(running=True, error="", finished=False, done=0, total=0, label="Preparando…")
        threading.Thread(target=_run, args=(has_nvidia(),), daemon=True).start()
