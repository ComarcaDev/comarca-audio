"""Motor de transcripción (faster-whisper) y conversión a MP3 (ffmpeg)."""
import os
import re
import subprocess
import threading
import time

from . import paths, setup_gpu

NOWIN = 0x08000000
_MODEL = None
_MODEL_LOCK = threading.Lock()
_dll_handles = []


def _add_cuda_dlls():
    if os.path.isdir(paths.CUDA_DIR) and not _dll_handles:
        _dll_handles.append(os.add_dll_directory(paths.CUDA_DIR))
        os.environ["PATH"] = paths.CUDA_DIR + os.pathsep + os.environ.get("PATH", "")


def get_model(emit=lambda **k: None):
    """Carga el modelo una sola vez (se reutiliza entre archivos)."""
    global _MODEL
    with _MODEL_LOCK:
        if _MODEL is None:
            if not setup_gpu.model_ready():
                raise RuntimeError("Falta el modelo de transcripción. Reabre la app para descargarlo.")
            _add_cuda_dlls()
            from faster_whisper import WhisperModel
            emit(status="Cargando modelo de transcripción…")
            model = None
            if setup_gpu.cuda_ready() and setup_gpu.has_nvidia():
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


def transcribe(audio, out_base, lang=None, emit=lambda **k: None):
    model, device = get_model(emit)
    emit(status=f"Transcribiendo con {device}…")
    t0 = time.time()
    segments, info = model.transcribe(
        audio, language=lang, beam_size=5, vad_filter=True,
        vad_parameters={"min_silence_duration_ms": 500},
        word_timestamps=True, condition_on_previous_text=False,
    )
    segs, words = [], []
    for s in segments:
        segs.append(s)
        if s.words:
            words.extend(s.words)
        if info.duration:
            emit(progress=min(s.end / info.duration, 1.0), text=s.text.strip())

    # Texto en párrafos: nuevo párrafo tras pausa larga o ~6 frases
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
    with open(out_base + ".txt", "w", encoding="utf-8") as f:
        f.write("\n\n".join(paras) + "\n")

    cues = build_cues(words) if words else [(s.start, s.end, s.text.strip()) for s in segs]
    with open(out_base + ".srt", "w", encoding="utf-8") as f:
        for i, (a, b, t) in enumerate(cues, 1):
            f.write(f"{i}\n{_ts(a)} --> {_ts(b)}\n{t}\n\n")
    emit(progress=1.0)
    return {"txt": out_base + ".txt", "srt": out_base + ".srt", "device": device,
            "seconds": round(time.time() - t0, 1), "language": info.language}


def to_mp3(src, dst, norm, on_progress):
    args = [paths.ffmpeg(), "-hide_banner", "-y", "-i", src, "-vn", "-map", "0:a:0",
            "-c:a", "libmp3lame", "-b:a", "320k"]
    if norm:
        args += ["-af", "loudnorm=I=-14:TP=-1:LRA=11", "-ar", "48000"]
    args += ["-progress", "pipe:1", "-nostats", dst]
    p = subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                         stderr=subprocess.PIPE, creationflags=NOWIN)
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
    for raw in p.stdout:
        m = re.match(r"out_time_ms=(\d+)", raw.decode("ascii", "ignore"))
        if m and dur[0]:
            on_progress(min(1.0, int(m[1]) / 1e6 / dur[0]))
    p.wait()
    t.join(2)
    if p.returncode != 0:
        if re.search(r"matches no streams|does not contain any stream", tail[0]):
            raise RuntimeError("El archivo no tiene audio.")
        raise RuntimeError("ffmpeg: " + tail[0])
