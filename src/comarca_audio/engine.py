"""Motor de transcripción (faster-whisper) y conversión a MP3 (ffmpeg)."""
import os
import re
import subprocess
import threading
import time

from . import files, paths, setup_gpu

NOWIN = 0x08000000
_MODEL = None
_MODEL_LOCK = threading.Lock()
_dll_handles = []
_PROCS = set()               # procesos de ffmpeg en marcha (para cerrarlos al salir)
_PROCS_LOCK = threading.Lock()


class Cancelled(Exception):
    """El usuario canceló el trabajo."""


def _never():
    return False


def shutdown():
    """Al cerrar la app: detiene ffmpeg (si no, sigue en segundo plano) y borra los temporales a medias."""
    with _PROCS_LOCK:
        procs = list(_PROCS)
    for p in procs:
        try:
            p.kill()
            p.wait(5)
        except Exception:
            pass
    files.cleanup_temps()


def _add_cuda_dlls():
    if os.path.isdir(paths.CUDA_DIR) and not _dll_handles:
        _dll_handles.append(os.add_dll_directory(paths.CUDA_DIR))
        os.environ["PATH"] = paths.CUDA_DIR + os.pathsep + os.environ.get("PATH", "")


def get_model(emit=lambda **k: None, force_cpu=False):
    """Carga el modelo una sola vez (se reutiliza entre archivos).
    force_cpu: descarta el modelo de GPU (si lo hay) y carga el de CPU."""
    global _MODEL
    with _MODEL_LOCK:
        if force_cpu and _MODEL is not None and _MODEL[1] != "CPU":
            _MODEL = None
        if _MODEL is None:
            if not setup_gpu.model_ready():
                raise RuntimeError("Falta el modelo de transcripción. Reabre la app para descargarlo.")
            _add_cuda_dlls()
            from faster_whisper import WhisperModel
            emit(status="Cargando modelo de transcripción…")
            model = None
            if not force_cpu and setup_gpu.cuda_ready() and setup_gpu.has_nvidia():
                try:
                    model = (WhisperModel(paths.MODEL_DIR, device="cuda", compute_type="float16"), "GPU")
                except Exception as e:
                    emit(status=f"GPU no disponible ({e.__class__.__name__}), usando CPU…")
            if model is None:
                model = (WhisperModel(paths.MODEL_DIR, device="cpu", compute_type="int8"), "CPU")
            _MODEL = model
        return _MODEL


def _ts(t):
    ms = int(round(t * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"


def build_cues(words, max_chars=84, max_dur=6.0):
    """Agrupa palabras en subtítulos legibles (máx. 2 líneas de ~42)."""
    cues, cur = [], []
    for w in words:
        cur.append(w)
        text = "".join(x.word for x in cur).strip()
        dur = cur[-1].end - cur[0].start
        ends_sentence = w.word.strip().endswith((".", "?", "!", "…"))
        if len(text) >= max_chars or dur >= max_dur or (ends_sentence and len(text) > 25):
            cues.append(cur)
            cur = []
    if cur:
        cues.append(cur)
    out = []
    for c in cues:
        text = "".join(x.word for x in c).strip()
        if len(text) > 42:
            mid = len(text) // 2
            cut = min((i for i, ch in enumerate(text) if ch == " "), key=lambda i: abs(i - mid), default=None)
            if cut:
                text = text[:cut] + "\n" + text[cut + 1:]
        out.append((c[0].start, c[-1].end, text))
    return out


# Errores que indican un problema de la GPU (DLL de CUDA/cuDNN que falta o está dañada,
# memoria de video agotada…) y no del archivo: con ellos se reintenta en la CPU.
_GPU_ERROR_HINTS = ("cuda", "cublas", "cudnn", "nvrtc", "out of memory", ".dll", "gpu")


def _is_gpu_error(e):
    text = f"{e.__class__.__name__} {e}".lower()
    return any(h in text for h in _GPU_ERROR_HINTS)


def _run_model(model, audio, lang, emit, cancelled=_never):
    segments, info = model.transcribe(
        audio, language=lang, beam_size=5, vad_filter=True,
        vad_parameters={"min_silence_duration_ms": 500},
        word_timestamps=True, condition_on_previous_text=False,
    )
    segs, words = [], []
    for s in segments:          # la inferencia ocurre aquí, al recorrer los segmentos
        if cancelled():
            raise Cancelled()
        segs.append(s)
        if s.words:
            words.extend(s.words)
        if info.duration:
            emit(progress=min(s.end / info.duration, 1.0), text=s.text.strip())
    return segs, words, info


def paragraphs(segs):
    """Texto en párrafos: nuevo párrafo tras pausa larga o ~6 frases."""
    paras, cur, prev_end = [], [], None
    for s in segs:
        t = s.text.strip()
        if not t:
            continue
        if cur and ((prev_end is not None and s.start - prev_end > 1.8) or len(cur) >= 6):
            paras.append(" ".join(cur))
            cur = []
        cur.append(t)
        prev_end = s.end
    if cur:
        paras.append(" ".join(cur))
    return paras


def srt_text(cues):
    return "".join(f"{i}\n{_ts(a)} --> {_ts(b)}\n{t}\n\n" for i, (a, b, t) in enumerate(cues, 1))


def transcribe(audio, out_base, lang=None, emit=lambda **k: None, cancelled=_never):
    """Transcribe y escribe out_base.txt y out_base.srt sin sobrescribir archivos existentes
    (si ya existen, usa «nombre (1)…»). Devuelve las rutas reales.
    cancelled(): si devuelve True, se para entre segmentos con Cancelled (sin escribir nada)."""
    model, device = get_model(emit)
    emit(status=f"Transcribiendo con {device}…")
    t0 = time.time()
    try:
        segs, words, info = _run_model(model, audio, lang, emit, cancelled)
    except Cancelled:
        raise
    except Exception as e:
        if device == "CPU" or not _is_gpu_error(e):
            raise
        # La GPU falló al transcribir (no al cargar): se reintenta este archivo en la CPU
        # y los siguientes ya usan la CPU durante esta sesión.
        emit(status=f"La GPU falló ({e.__class__.__name__}); reintentando con CPU…",
             progress=0.0, reset_text=True)
        model, device = get_model(emit, force_cpu=True)
        emit(status=f"Transcribiendo con {device}…")
        segs, words, info = _run_model(model, audio, lang, emit, cancelled)

    txt = files.write_text_new(out_base + ".txt", "\n\n".join(paragraphs(segs)) + "\n")
    cues = build_cues(words) if words else [(s.start, s.end, s.text.strip()) for s in segs]
    srt = files.write_text_new(out_base + ".srt", srt_text(cues))
    emit(progress=1.0)
    return {"txt": txt, "srt": srt, "device": device,
            "seconds": round(time.time() - t0, 1), "language": info.language}


def to_mp3(src, dst, norm, on_progress, cancelled=_never):
    """Convierte a MP3 sin sobrescribir: escribe en un temporal y lo renombra a dst
    (o a «nombre (1).mp3»… si dst ya existe). Devuelve la ruta final.
    cancelled(): si devuelve True, se detiene ffmpeg y se lanza Cancelled (sin dejar el temporal)."""
    tmp = files.temp_beside(dst)
    try:
        _ffmpeg_mp3(src, tmp, norm, on_progress, cancelled)
        return files.commit_new(tmp, dst)
    except BaseException:
        files.remove_quietly(tmp)
        raise


def _ffmpeg_mp3(src, dst, norm, on_progress, cancelled=_never):
    # -y solo afecta al temporal propio (vacío) que creó to_mp3
    args = [paths.ffmpeg(), "-hide_banner", "-y", "-i", src, "-vn", "-map", "0:a:0",
            "-c:a", "libmp3lame", "-b:a", "320k"]
    if norm:
        args += ["-af", "loudnorm=I=-14:TP=-1:LRA=11", "-ar", "48000"]
    args += ["-progress", "pipe:1", "-nostats", "-f", "mp3", dst]
    p = subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                         stderr=subprocess.PIPE, creationflags=NOWIN)
    with _PROCS_LOCK:
        _PROCS.add(p)
    try:
        _wait_ffmpeg(p, on_progress, cancelled)
    finally:
        with _PROCS_LOCK:
            _PROCS.discard(p)


def _wait_ffmpeg(p, on_progress, cancelled):
    dur, tail = [0.0], [""]

    def read_err():
        for raw in p.stderr:
            line = raw.decode("utf-8", "replace").strip()
            m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", line)
            if m:
                dur[0] = int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3])
            if line:
                tail[0] = line
    t = threading.Thread(target=read_err, daemon=True)
    t.start()
    stopped = False
    for raw in p.stdout:        # ffmpeg escribe su progreso unas dos veces por segundo
        if not stopped and cancelled():
            stopped = True
            p.kill()
        m = re.match(r"out_time_ms=(\d+)", raw.decode("ascii", "ignore"))
        if m and dur[0]:
            on_progress(min(1.0, int(m[1]) / 1e6 / dur[0]))
    p.wait()
    t.join(2)
    if stopped or (p.returncode != 0 and cancelled()):
        raise Cancelled()
    if p.returncode != 0:
        if re.search(r"matches no streams|does not contain any stream", tail[0]):
            raise RuntimeError("El archivo no tiene audio.")
        raise RuntimeError("ffmpeg: " + tail[0])
