import hashlib
import os
import pathlib

import pytest

from comarca_audio import paths, setup_gpu


def _url(p):
    return pathlib.Path(p).as_uri()


def test_download_comprueba_sha256(tmp_path):
    src = tmp_path / "origen.bin"
    src.write_bytes(b"contenido")
    dest = str(tmp_path / "destino.bin")
    with pytest.raises(setup_gpu.IntegrityError):
        setup_gpu._download(_url(src), dest, "prueba", "0" * 64)
    assert not os.path.exists(dest) and not os.path.exists(dest + ".part")
    setup_gpu._download(_url(src), dest, "prueba", hashlib.sha256(b"contenido").hexdigest())
    assert open(dest, "rb").read() == b"contenido"


def test_modelo_fijado_y_completo():
    assert len(setup_gpu.MODEL_REVISION) == 40
    assert set(setup_gpu.MODEL_FILES) == {"config.json", "preprocessor_config.json", "tokenizer.json",
                                          "vocabulary.json", "model.bin"}
    for size, sha in setup_gpu.MODEL_FILES.values():
        assert size > 0 and len(sha) == 64
    for _, _, sha in setup_gpu.CUDA_WHEELS:
        assert len(sha) == 64


def test_model_ready_detecta_archivo_cortado(monkeypatch, tmp_path):
    monkeypatch.setattr(paths, "MODEL_DIR", str(tmp_path))
    monkeypatch.setattr(setup_gpu, "MODEL_FILES", {"a.bin": (3, "x" * 64)})
    assert not setup_gpu.model_ready()
    (tmp_path / "a.bin").write_bytes(b"ab")
    assert not setup_gpu.model_ready()
    (tmp_path / "a.bin").write_bytes(b"abc")
    assert setup_gpu.model_ready()


def test_cuda_ready_comprueba_el_tamano_exacto_de_todas_las_dll(monkeypatch, tmp_path):
    for d in ("cublas64_12.dll", "cublasLt64_12.dll", "cudnn64_9.dll", "cudnn_ops64_9.dll", "cudnn_cnn64_9.dll"):
        assert setup_gpu.CUDA_DLLS[d] > 0
    monkeypatch.setattr(paths, "CUDA_DIR", str(tmp_path))
    monkeypatch.setattr(setup_gpu, "CUDA_DLLS", {"a.dll": 3, "b.dll": 2})
    (tmp_path / "a.dll").write_bytes(b"abc")
    assert not setup_gpu.cuda_ready()            # falta b.dll
    (tmp_path / "b.dll").write_bytes(b"b")
    assert not setup_gpu.cuda_ready()            # b.dll cortada
    (tmp_path / "b.dll").write_bytes(b"bc")
    assert setup_gpu.cuda_ready()
