import os

import pytest

from comarca_audio import files


def test_free_base_respeta_todos_los_formatos(tmp_path):
    d = str(tmp_path)
    assert files.free_base(d, "entrevista", [".mp3", ".txt"]) == os.path.join(d, "entrevista")
    (tmp_path / "entrevista.txt").write_text("mío")
    assert files.free_base(d, "entrevista", [".mp3", ".txt"]) == os.path.join(d, "entrevista (1)")
    (tmp_path / "entrevista (1).mp3").write_text("mío")
    assert files.free_base(d, "entrevista", [".mp3", ".txt"]) == os.path.join(d, "entrevista (2)")
    # solo cuentan las extensiones que se van a crear
    assert files.free_base(d, "entrevista", [".srt"]) == os.path.join(d, "entrevista")


def test_free_path(tmp_path):
    p = tmp_path / "video.mp4"
    assert files.free_path(str(p)) == str(p)
    p.write_text("x")
    assert files.free_path(str(p)) == str(tmp_path / "video (1).mp4")


def test_write_text_new_no_sobrescribe(tmp_path):
    dest = tmp_path / "a.txt"
    dest.write_text("editado a mano", encoding="utf-8")
    final = files.write_text_new(str(dest), "nuevo")
    assert dest.read_text(encoding="utf-8") == "editado a mano"
    assert final == str(tmp_path / "a (1).txt")
    assert (tmp_path / "a (1).txt").read_text(encoding="utf-8") == "nuevo"
    assert sorted(os.listdir(tmp_path)) == ["a (1).txt", "a.txt"]   # sin temporales


def test_commit_new_si_el_destino_aparece_a_ultima_hora(tmp_path, monkeypatch):
    tmp = files.temp_beside(str(tmp_path / "b.mp3"))
    with open(tmp, "w") as f:
        f.write("nuevo")
    dest = tmp_path / "b.mp3"
    real = files.free_path

    def free_path_y_carrera(path):
        r = real(path)
        if not dest.exists():
            dest.write_text("otro proceso")   # aparece justo después de elegir el nombre
        return r

    monkeypatch.setattr(files, "free_path", free_path_y_carrera)
    final = files.commit_new(tmp, str(dest))
    assert dest.read_text() == "otro proceso"
    assert final == str(tmp_path / "b (1).mp3") and not os.path.exists(tmp)


def test_cleanup_temps_borra_solo_los_temporales_a_medias(tmp_path):
    a = files.temp_beside(str(tmp_path / "a.mp3"))
    b = files.temp_beside(str(tmp_path / "b.txt"))
    with open(b, "w") as f:
        f.write("terminado")
    final = files.commit_new(b, str(tmp_path / "b.txt"))
    files.cleanup_temps()
    assert not os.path.exists(a)
    assert sorted(os.listdir(tmp_path)) == ["b.txt"] and open(final).read() == "terminado"


def test_temp_beside_sin_permiso_avisa_enseguida(tmp_path, monkeypatch):
    intentos = []

    def denegado(ruta, *a, **k):
        intentos.append(ruta)
        raise PermissionError(13, "denegado", str(ruta))

    monkeypatch.setattr(files.os, "open", denegado)
    with pytest.raises(RuntimeError, match="permiso"):
        files.temp_beside(str(tmp_path / "a.mp3"))
    assert len(intentos) == 1
