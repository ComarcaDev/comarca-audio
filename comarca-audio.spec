# PyInstaller: compila Comarca Audio en una carpeta (onedir) con «Comarca Audio.exe».
# Uso: scripts\build.ps1  (no llamar directamente: ese script prepara ffmpeg y la versión)
import os
from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs, collect_submodules

ROOT = os.path.abspath(SPECPATH)
SRC = os.path.join(ROOT, "src", "comarca_audio")
FFMPEG = os.environ["COMARCA_FFMPEG"]  # ruta a ffmpeg.exe (la pone build.ps1)

datas = [
    (os.path.join(SRC, "ui"), "ui"),
    (os.path.join(ROOT, "LICENSE"), "."),
    (os.path.join(ROOT, "THIRD-PARTY-NOTICES.md"), "."),
]
datas += collect_data_files("faster_whisper")   # modelo VAD (silero)
datas += collect_data_files("webview")
binaries = [(FFMPEG, "bin")]
binaries += collect_dynamic_libs("ctranslate2")
binaries += collect_dynamic_libs("onnxruntime")

a = Analysis(
    [os.path.join(ROOT, "launcher.py")],
    pathex=[os.path.join(ROOT, "src")],
    binaries=binaries,
    datas=datas,
    hiddenimports=collect_submodules("comarca_audio") + ["webview.platforms.edgechromium", "clr"],
    excludes=["tkinter", "matplotlib", "IPython", "pytest", "nvidia"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, [],
    exclude_binaries=True,
    name="Comarca Audio",
    icon=os.path.join(ROOT, "assets", "icon.ico"),
    version=os.path.join(ROOT, "build", "version_info.txt"),
    console=False,
    upx=False,
)
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name="Comarca Audio")
