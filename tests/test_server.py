import http.client
import json
import os
import threading

import pytest

from comarca_audio import engine, paths, server


def test_process_elige_nombres_libres(tmp_path, monkeypatch):
    video = tmp_path / "entrevista.mp4"
    video.write_bytes(b"video")
    (tmp_path / "entrevista.mp3").write_bytes(b"de otro video")
    usados = {}

    def to_mp3(src, dst, norm, on_progress, cancelled=None):
        usados["mp3"] = dst
        open(dst, "wb").close()
        return dst

    def transcribe(audio, base, lang, emit, cancelled=None):
        usados["base"] = base
        with open(base + ".txt", "w", encoding="utf-8") as f:
            f.write("hola")
        open(base + ".srt", "w").close()
        return {"txt": base + ".txt", "srt": base + ".srt", "device": "CPU"}

    monkeypatch.setattr(engine, "to_mp3", to_mp3)
    monkeypatch.setattr(engine, "transcribe", transcribe)
    item = {"src": str(video), "text": "", "progress": 0.0}
    server.process(item, {"mp3": True, "txt": True, "norm": False, "lang": "auto"})
    assert item["state"] == "ok", item
    assert usados["mp3"] == str(tmp_path / "entrevista (1).mp3")
    assert usados["base"] == str(tmp_path / "entrevista (1)")
    assert (tmp_path / "entrevista.mp3").read_bytes() == b"de otro video"


@pytest.mark.parametrize("norm, creado", [(True, ["voz (1).mp3"]), (False, [])])
def test_un_mp3_solo_se_rehace_si_se_pide_volumen(tmp_path, monkeypatch, norm, creado):
    mp3 = tmp_path / "voz.mp3"
    mp3.write_bytes(b"original")

    def to_mp3(src, dst, n, on_progress, cancelled=None):
        assert src == str(mp3) and n is True
        with open(dst, "wb") as f:
            f.write(b"normalizado")
        return dst

    monkeypatch.setattr(engine, "to_mp3", to_mp3)
    item = {"src": str(mp3), "text": "", "progress": 0.0}
    server.process(item, {"mp3": True, "txt": False, "norm": norm, "lang": "auto"})
    assert item["state"] == "ok" and [os.path.basename(p) for p in item["outputs"]] == creado
    assert mp3.read_bytes() == b"original"


@pytest.fixture
def srv(tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "DROP_DIR", str(tmp_path / "arrastrados"))
    s = server.make_server()
    threading.Thread(target=s.serve_forever, daemon=True).start()
    yield s
    s.shutdown()
    s.server_close()


def _post(s, path, body=b"", origin=None, host=None):
    c = http.client.HTTPConnection("127.0.0.1", s.server_address[1], timeout=10)
    headers = {"Content-Length": str(len(body))}
    if origin:
        headers["Origin"] = origin
    if host:
        headers["Host"] = host
    c.request("POST", path, body=body, headers=headers)
    r = c.getresponse()
    return r.status, json.loads(r.read() or b"{}")


def _get(s, path, host=None):
    c = http.client.HTTPConnection("127.0.0.1", s.server_address[1], timeout=10)
    c.request("GET", path, headers={"Host": host} if host else {})
    r = c.getresponse()
    return r.status, r.getheader("Content-Type"), r.read()


def test_post_de_otro_origen_se_rechaza(srv):
    assert _post(srv, "/api/start", b"{}", origin="https://malicioso.example")[0] == 403


def test_upload_con_el_mismo_nombre_no_pisa(srv, tmp_path):
    st1, r1 = _post(srv, "/api/upload?name=clip.mp4", b"primero")
    st2, r2 = _post(srv, "/api/upload?name=clip.mp4", b"segundo")
    assert st1 == st2 == 200 and r1["path"] != r2["path"]
    assert open(r1["path"], "rb").read() == b"primero" and open(r2["path"], "rb").read() == b"segundo"
    assert os.path.basename(r2["path"]) == "clip (1).mp4"
    assert _post(srv, "/api/upload?name=script.exe", b"x")[0] == 400


def test_host_ajeno_se_rechaza(srv):
    # DNS rebinding: una web que hace que su dominio apunte a 127.0.0.1 llega con su propio Host
    port = srv.server_address[1]
    assert _get(srv, "/api/status", host=f"malicioso.example:{port}")[0] == 403
    assert _get(srv, "/", host=f"malicioso.example:{port}")[0] == 403
    assert _post(srv, "/api/start", b"{}", host=f"malicioso.example:{port}")[0] == 403
    assert _get(srv, "/", host=f"localhost:{port}")[0] == 200
    st, ctype, html = _get(srv, "/")
    assert st == 200 and b"fonts.googleapis" not in html


def test_fuente_incluida_sin_internet(srv):
    for name in server.FONTS:
        st, ctype, data = _get(srv, "/fonts/" + name)
        assert st == 200 and ctype.startswith("font/woff2") and data[:4] == b"wOF2"
    assert _get(srv, "/fonts/../index.html")[0] == 404
    assert _get(srv, "/fonts/OFL.txt")[0] == 404


def test_cuerpo_no_valido_responde_400(srv):
    assert _post(srv, "/api/start", b"[1, 2]")[0] == 400
    assert _post(srv, "/api/start", b"{no es json")[0] == 400
    assert _post(srv, "/api/cancel", b'{"id": ["x"]}')[0] == 404
    assert _post(srv, "/api/cancel", b'{"id": "no-existe"}')[0] == 404


def _item(path):
    return {"src": str(path), "name": path.name, "text": "", "progress": 0.0, "status": "En cola",
            "outputs": [], "state": "wait", "error": "", "device": ""}


def test_cancelar_trabajo(tmp_path, monkeypatch):
    videos = [tmp_path / f"v{i}.mp4" for i in range(3)]
    for v in videos:
        v.write_bytes(b"video")
    job = {"done": False, "opts": {"mp3": True, "txt": True, "norm": False, "lang": "auto"},
           "items": [_item(v) for v in videos]}

    def to_mp3(src, dst, norm, on_progress, cancelled=None):
        open(dst, "wb").close()
        return dst

    def transcribe(audio, base, lang, emit, cancelled=None):
        job["cancel"] = True             # el usuario cancela durante la transcripción del primero
        assert cancelled()
        raise engine.Cancelled()

    monkeypatch.setattr(engine, "to_mp3", to_mp3)
    monkeypatch.setattr(engine, "transcribe", transcribe)
    server.run_job(job)
    first, *rest = job["items"]
    assert job["done"] and first["state"] == "cancelled" and first["status"] == "Cancelado"
    # el MP3 ya terminado se conserva y se puede abrir desde la app
    assert first["outputs"] == [str(tmp_path / "v0.mp3")] and first["outputs"][0] in server.OUTPUTS
    assert all(it["state"] == "cancelled" for it in rest)
    assert not (tmp_path / "v1.mp3").exists()


def test_cancelar_por_http(srv, monkeypatch):
    job = {"done": False, "opts": {}, "items": []}
    monkeypatch.setitem(server.JOBS, "abc123", job)
    assert _post(srv, "/api/cancel", json.dumps({"id": "abc123"}).encode()) == (200, {"ok": True})
    assert job["cancel"] is True
