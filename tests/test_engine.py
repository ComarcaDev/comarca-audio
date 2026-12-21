import subprocess
import sys
import time
import types

import pytest

from comarca_audio import engine, files


def W(word, start, end):
    return types.SimpleNamespace(word=word, start=start, end=end)


def S(text, start, end, words=None):
    return types.SimpleNamespace(text=text, start=start, end=end, words=words)


def test_ts():
    assert engine._ts(0) == "00:00:00,000"
    assert engine._ts(3661.5) == "01:01:01,500"


def test_build_cues_corta_por_frase_y_parte_en_dos_lineas():
    words = [W(" Hola", 0, 0.5), W(" mundo.", 0.5, 1.0)] + [W(f" palabra{i}", 1 + i * 0.2, 1.2 + i * 0.2) for i in range(12)]
    cues = engine.build_cues(words)
    assert cues[0] == (0, 1.0, "Hola mundo.") or cues[0][2].startswith("Hola mundo.")
    for _, _, text in cues:
        assert all(len(line) <= 60 for line in text.split("\n")) and text.count("\n") <= 1


def test_parrafos_y_srt():
    segs = [S(" Uno.", 0, 1), S(" Dos.", 1.2, 2), S(" Tres.", 5, 6)]
    assert engine.paragraphs(segs) == ["Uno. Dos.", "Tres."]
    assert engine.srt_text([(0, 1.5, "Hola")]) == "1\n00:00:00,000 --> 00:00:01,500\nHola\n\n"


class FakeModel:
    def __init__(self, fail=None):
        self.fail = fail

    def transcribe(self, audio, **kw):
        def gen():
            if self.fail:
                raise self.fail
            yield S(" Hola mundo.", 0, 1, [W(" Hola", 0, 0.4), W(" mundo.", 0.4, 1)])
        return gen(), types.SimpleNamespace(duration=1.0, language="es")


def test_transcribe_no_sobrescribe(tmp_path, monkeypatch):
    monkeypatch.setattr(engine, "get_model", lambda emit=None, force_cpu=False: (FakeModel(), "CPU"))
    (tmp_path / "v.txt").write_text("mío", encoding="utf-8")
    r = engine.transcribe("audio", str(tmp_path / "v"))
    assert (tmp_path / "v.txt").read_text(encoding="utf-8") == "mío"
    assert r["txt"] == str(tmp_path / "v (1).txt") and r["srt"] == str(tmp_path / "v.srt")
    assert open(r["txt"], encoding="utf-8").read() == "Hola mundo.\n"


def test_gpu_falla_al_transcribir_reintenta_en_cpu(tmp_path, monkeypatch):
    llamadas = []

    def get_model(emit=None, force_cpu=False):
        llamadas.append(force_cpu)
        if force_cpu:
            return FakeModel(), "CPU"
        return FakeModel(RuntimeError("Library cudnn_ops64_9.dll is not found or cannot be loaded")), "GPU"

    eventos = []
    monkeypatch.setattr(engine, "get_model", get_model)
    r = engine.transcribe("audio", str(tmp_path / "v"), emit=lambda **k: eventos.append(k))
    assert llamadas == [False, True] and r["device"] == "CPU"
    assert any(e.get("reset_text") for e in eventos)


def test_error_que_no_es_de_gpu_no_cambia_a_cpu(tmp_path, monkeypatch):
    llamadas = []

    def get_model(emit=None, force_cpu=False):
        llamadas.append(force_cpu)
        return FakeModel(ValueError("archivo dañado")), "GPU"

    monkeypatch.setattr(engine, "get_model", get_model)
    with pytest.raises(ValueError):
        engine.transcribe("audio", str(tmp_path / "v"))
    assert llamadas == [False] and not list(tmp_path.iterdir())


def test_to_mp3_no_sobrescribe_y_limpia_si_falla(tmp_path, monkeypatch):
    def ffmpeg_falso(src, dst, norm, on_progress, cancelled=None):
        with open(dst, "wb") as f:
            f.write(b"ID3 nuevo")

    monkeypatch.setattr(engine, "_ffmpeg_mp3", ffmpeg_falso)
    (tmp_path / "v.mp3").write_bytes(b"editado a mano")
    final = engine.to_mp3("v.mp4", str(tmp_path / "v.mp3"), False, lambda p: None)
    assert (tmp_path / "v.mp3").read_bytes() == b"editado a mano"
    assert final == str(tmp_path / "v (1).mp3")

    def ffmpeg_que_falla(src, dst, norm, on_progress, cancelled=None):
        raise RuntimeError("ffmpeg: error")

    monkeypatch.setattr(engine, "_ffmpeg_mp3", ffmpeg_que_falla)
    with pytest.raises(RuntimeError):
        engine.to_mp3("w.mp4", str(tmp_path / "w.mp3"), False, lambda p: None)
    assert sorted(p.name for p in tmp_path.iterdir()) == ["v (1).mp3", "v.mp3"]


def test_transcribe_cancelado_no_escribe_nada(tmp_path, monkeypatch):
    monkeypatch.setattr(engine, "get_model", lambda emit=None, force_cpu=False: (FakeModel(), "GPU"))
    with pytest.raises(engine.Cancelled):
        engine.transcribe("audio", str(tmp_path / "v"), cancelled=lambda: True)
    assert not list(tmp_path.iterdir())


def test_to_mp3_cancelado_borra_el_temporal(tmp_path, monkeypatch):
    def ffmpeg_cancelado(src, dst, norm, on_progress, cancelled=None):
        with open(dst, "wb") as f:
            f.write(b"a medias")
        raise engine.Cancelled()

    monkeypatch.setattr(engine, "_ffmpeg_mp3", ffmpeg_cancelado)
    with pytest.raises(engine.Cancelled):
        engine.to_mp3("v.mp4", str(tmp_path / "v.mp3"), False, lambda p: None, lambda: True)
    assert not list(tmp_path.iterdir())


# Proceso que imita a ffmpeg con -progress pipe:1: escribe su avance cada 0,1 s durante ~30 s.
FAKE_FFMPEG = (
    "import sys, time\n"
    "sys.stderr.write('  Duration: 00:00:30.00, start: 0\\n'); sys.stderr.flush()\n"
    "for i in range(300):\n"
    "    print(f'out_time_ms={i * 100000}', flush=True)\n"
    "    time.sleep(0.1)\n"
)


def _fake_ffmpeg():
    return subprocess.Popen([sys.executable, "-c", FAKE_FFMPEG], stdin=subprocess.DEVNULL,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE)


def test_cancelar_detiene_ffmpeg():
    p = _fake_ffmpeg()
    avance = []
    t0 = time.time()
    with pytest.raises(engine.Cancelled):
        engine._wait_ffmpeg(p, avance.append, lambda: len(avance) >= 3)
    assert time.time() - t0 < 10 and p.poll() is not None
    assert 0 < avance[-1] < 0.5


def test_shutdown_detiene_ffmpeg_y_borra_temporales(tmp_path):
    tmp = files.temp_beside(str(tmp_path / "v.mp3"))
    p = _fake_ffmpeg()
    with engine._PROCS_LOCK:
        engine._PROCS.add(p)
    try:
        engine.shutdown()
        assert p.poll() is not None
        assert not list(tmp_path.iterdir())
    finally:
        with engine._PROCS_LOCK:
            engine._PROCS.discard(p)
        if p.poll() is None:
            p.kill()
