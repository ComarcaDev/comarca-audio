"""Preparación de la primera vez: librerías de la GPU (NVIDIA) y modelo de transcripción.

Las DLL de CUDA salen de los wheels oficiales de NVIDIA publicados en PyPI y el
modelo de Hugging Face. Todo se guarda en la carpeta de datos (paths.DATA), así que
el instalador se mantiene ligero y, tras la primera vez, la app funciona sin internet.
"""
import hashlib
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

# Versiones probadas con ctranslate2 4.x (CUDA 12 + cuDNN 9), con el SHA-256 del wheel
# win_amd64 tal como lo publica PyPI. Una descarga distinta se rechaza.
CUDA_WHEELS = [
    ("nvidia-cublas-cu12", "12.9.2.10", "623f43027d40d44ceadf0043f002bd25cf353e8f13ce90b9a87057019f560661"),
    ("nvidia-cudnn-cu12", "9.29.0.40", "69e3b98a4307d9981cdb9503e252a9c7d1d760ded838b5728db98b714ba97088"),
    ("nvidia-cuda-nvrtc-cu12", "12.9.86", "72972ebdcf504d69462d3bcd67e7b81edd25d0fb85a2c46d3ea3517666636349"),
]
# Todas las DLL que traen esos wheels, con su tamaño exacto (leído del índice ZIP de cada wheel
# fijado arriba). Comprobar el tamaño de todas detecta una extracción cortada, también las que
# dejó la versión 1.0.0 (extraía directamente con el nombre final y solo miraba 4 DLL).
CUDA_DLLS = {
    # nvidia-cublas-cu12 12.9.2.10
    "cublas64_12.dll": 102518272,
    "cublasLt64_12.dll": 668673536,
    "nvblas64_12.dll": 334848,
    # nvidia-cudnn-cu12 9.29.0.40
    "cudnn64_9.dll": 275056,
    "cudnn_adv64_9.dll": 229649008,
    "cudnn_cnn64_9.dll": 2873456,
    "cudnn_engines_precompiled64_9.dll": 524801136,
    "cudnn_engines_runtime_compiled64_9.dll": 41131632,
    "cudnn_engines_tensor_ir64_9.dll": 156784,
    "cudnn_ext64_9.dll": 130672,
    "cudnn_graph64_9.dll": 100056688,
    "cudnn_heuristic64_9.dll": 97306224,
    "cudnn_ops64_9.dll": 89940080,
    # nvidia-cuda-nvrtc-cu12 12.9.86
    "nvrtc-builtins64_129.dll": 7217664,
    "nvrtc64_120_0.alt.dll": 89899520,
    "nvrtc64_120_0.dll": 89832960,
}

# Modelo fijado a un commit de Hugging Face (no a la rama «main», que puede cambiar),
# con el tamaño y el SHA-256 de cada archivo en ese commit.
MODEL_REPO = "mobiuslabsgmbh/faster-whisper-large-v3-turbo"
MODEL_REVISION = "0a363e9161cbc7ed1431c9597a8ceaf0c4f78fcf"
MODEL_FILES = {
    "config.json": (2263, "b0253ea6c0d3bea6b1e19e91a02acfd3b53f4467362efcb5a3e6b16c9b3a9b7e"),
    "preprocessor_config.json": (340, "7ccc62c6f2765af1f3b46c00c9b5894426835a05021c8b9c01eecb6dfb542711"),
    "tokenizer.json": (2710337, "297b13372ac43916285644fb9687add3cc62ee2a1adb60da3dc25cc94c1871fd"),
    "vocabulary.json": (1068114, "c69260f2ab26d659b7c398f9a2b2b48ed0df16c3b47d7326782fd9cba71690c1"),
    "model.bin": (1617884929, "e76620f83d5f5b69efd3d87e3dc180c1bd21df9fbebacfd4335e5e1efcc018da"),
}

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


def _size_ok(path, size=None):
    try:
        actual = os.path.getsize(path)
    except OSError:
        return False
    return actual == size if size is not None else actual > 0


def cuda_ready():
    # Tamaño exacto de cada DLL: una DLL truncada o que falta hace que se vuelvan a descargar
    return all(_size_ok(os.path.join(paths.CUDA_DIR, d), size) for d, size in CUDA_DLLS.items())


def model_ready():
    # Tamaño exacto: detecta una descarga cortada sin tener que leer 1,6 GB en cada arranque
    return all(_size_ok(os.path.join(paths.MODEL_DIR, f), size) for f, (size, _) in MODEL_FILES.items())


def status():
    gpu = has_nvidia()
    need_cuda = gpu and not cuda_ready()
    return {"version": __version__, "gpu": gpu, "gpu_name": gpu_name() if gpu else "",
            "cuda": cuda_ready(), "model": model_ready(),
            "setup_needed": need_cuda or not model_ready(), "portable": paths.PORTABLE}


# ------------------------------------------------------------------ descargas
class IntegrityError(RuntimeError):
    pass


def _download(url, dest, label, sha256):
    """Descarga a dest.part, comprueba el SHA-256 y solo entonces lo renombra a dest."""
    req = urllib.request.Request(url, headers=UA)
    h = hashlib.sha256()
    part = dest + ".part"
    try:
        with urllib.request.urlopen(req, timeout=60) as r, open(part, "wb") as f:
            STATE["label"] = label
            while True:
                chunk = r.read(1 << 20)
                if not chunk:
                    break
                f.write(chunk)
                h.update(chunk)
                STATE["done"] += len(chunk)
        if h.hexdigest() != sha256:
            raise IntegrityError(f"{os.path.basename(dest)} no coincide con la huella esperada (descarga dañada)")
        os.replace(part, dest)
    except BaseException:
        try:
            os.remove(part)
        except OSError:
            pass
        raise


def _wheel_url(pkg, ver, sha256):
    with urllib.request.urlopen(urllib.request.Request(
            f"https://pypi.org/pypi/{pkg}/{ver}/json", headers=UA), timeout=60) as r:
        info = json.load(r)
    for u in info["urls"]:
        if u["filename"].endswith("win_amd64.whl") and u.get("digests", {}).get("sha256") == sha256:
            return u["url"], u["size"]
    raise IntegrityError(f"PyPI no ofrece el paquete esperado de {pkg} {ver} para Windows")


def _extract_dlls(wheel):
    """Extrae las DLL a .part y las renombra: un corte no deja una DLL truncada."""
    with zipfile.ZipFile(wheel) as z:
        for m in z.namelist():
            if m.startswith("nvidia/") and m.lower().endswith(".dll"):
                dest = os.path.join(paths.CUDA_DIR, os.path.basename(m))
                with z.open(m) as src, open(dest + ".part", "wb") as out:
                    shutil.copyfileobj(src, out, 1 << 20)
                os.replace(dest + ".part", dest)


def _run(include_cuda):
    tmp = None
    try:
        tmp = tempfile.mkdtemp(prefix="comarca-audio-")
        jobs = []  # (url, tamaño, destino, etiqueta, es_wheel)
        STATE["label"] = "Calculando descarga…"
        if include_cuda and not cuda_ready():
            for pkg, ver, sha in CUDA_WHEELS:
                url, size = _wheel_url(pkg, ver, sha)
                jobs.append((url, size, sha, os.path.join(tmp, f"{pkg}.whl"), "Librerías de la GPU (NVIDIA)", True))
        if not model_ready():
            for name, (size, sha) in MODEL_FILES.items():
                if _size_ok(os.path.join(paths.MODEL_DIR, name), size):
                    continue
                url = f"https://huggingface.co/{MODEL_REPO}/resolve/{MODEL_REVISION}/{name}"
                jobs.append((url, size, sha, os.path.join(paths.MODEL_DIR, name),
                             "Modelo de transcripción (Whisper large-v3-turbo)", False))
        STATE["total"] = sum(j[1] for j in jobs)
        STATE["done"] = 0
        for url, _, sha, dest, label, is_wheel in jobs:
            _download(url, dest, label, sha)
            if is_wheel:
                STATE["label"] = "Instalando librerías de la GPU…"
                _extract_dlls(dest)
                os.remove(dest)
        STATE["label"] = "¡Listo!"
        STATE["finished"] = True
    except IntegrityError as e:
        STATE["error"] = f"La descarga no superó la comprobación de integridad: {e}. Vuelve a intentar."
    except Exception as e:
        STATE["error"] = f"No se pudo completar la descarga: {e}. Revisa tu conexión a internet y vuelve a intentar."
    finally:
        if tmp:
            shutil.rmtree(tmp, ignore_errors=True)
        STATE["running"] = False


def start():
    with _lock:
        if STATE["running"]:
            return
        STATE.update(running=True, error="", finished=False, done=0, total=0, label="Preparando…")
        threading.Thread(target=_run, args=(has_nvidia(),), daemon=True).start()
