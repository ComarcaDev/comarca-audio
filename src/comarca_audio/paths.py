"""Rutas de la app: recursos empaquetados, carpeta de datos y modo portátil.

- Instalada: datos en %LOCALAPPDATA%\\Comarca Audio
- Portátil (existe portable.txt junto al .exe): datos en .\\data
"""
import os
import shutil
import sys

from . import APP_NAME

FROZEN = getattr(sys, "frozen", False)

# Recursos de solo lectura (ui/, bin/ffmpeg.exe)
RES = sys._MEIPASS if FROZEN else os.path.dirname(os.path.abspath(__file__))

# Carpeta del ejecutable (o raíz del proyecto en desarrollo)
EXE_DIR = (os.path.dirname(sys.executable) if FROZEN
           else os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

PORTABLE = os.path.isfile(os.path.join(EXE_DIR, "portable.txt"))

if PORTABLE:
    DATA = os.path.join(EXE_DIR, "data")
else:
    DATA = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), APP_NAME)

CUDA_DIR = os.path.join(DATA, "cuda")
MODEL_DIR = os.path.join(DATA, "models", "large-v3-turbo")
WEBVIEW_DIR = os.path.join(DATA, "webview")
DROP_DIR = (os.path.join(DATA, "archivos") if PORTABLE
            else os.path.join(os.path.expanduser("~"), "Videos", APP_NAME))

for _d in (DATA, CUDA_DIR, MODEL_DIR):
    os.makedirs(_d, exist_ok=True)


def ui_file(name):
    return os.path.join(RES, "ui", name)


def ffmpeg():
    bundled = os.path.join(RES, "bin", "ffmpeg.exe")
    if os.path.isfile(bundled):
        return bundled
    return shutil.which("ffmpeg") or "ffmpeg"
