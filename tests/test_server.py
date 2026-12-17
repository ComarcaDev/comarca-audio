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

    def to_mp3(src, dst, norm, on_progress):
        usados["mp3"] = dst
        open(dst, "wb").close()
        return dst

    def transcribe(audio, base, lang, emit):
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


@pytest.fixture
def srv(tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "DROP_DIR", str(tmp_path / "arrastrados"))
    s = server.make_server()
    threading.Thread(target=s.serve_forever, daemon=True).start()
    yield s
    s.shutdown()
    s.server_close()


def _post(s, path, body=b"", origin=None):
    c = http.client.HTTPConnection("127.0.0.1", s.server_address[1], timeout=10)
    headers = {"Content-Length": str(len(body))}
    if origin:
        headers["Origin"] = origin
    c.request("POST", path, body=body, headers=headers)
    r = c.getresponse()
    return r.status, json.loads(r.read() or b"{}")


def test_post_de_otro_origen_se_rechaza(srv):
    assert _post(srv, "/api/start", b"{}", origin="https://malicioso.example")[0] == 403


def test_upload_con_el_mismo_nombre_no_pisa(srv, tmp_path):
    st1, r1 = _post(srv, "/api/upload?name=clip.mp4", b"primero")
    st2, r2 = _post(srv, "/api/upload?name=clip.mp4", b"segundo")
    assert st1 == st2 == 200 and r1["path"] != r2["path"]
    assert open(r1["path"], "rb").read() == b"primero" and open(r2["path"], "rb").read() == b"segundo"
    assert os.path.basename(r2["path"]) == "clip (1).mp4"
    assert _post(srv, "/api/upload?name=script.exe", b"x")[0] == 400
