"""Nombres de salida libres y escritura sin sobrescribir archivos del usuario.

Si ya existe «entrevista.mp3», el resultado nuevo se llama «entrevista (1).mp3»,
«entrevista (2).mp3»…, como hace el Explorador de Windows.
"""
import os
import threading
import uuid

# Temporales creados por temp_beside que aún no se han renombrado ni borrado: si la app se
# cierra a mitad de un trabajo, cleanup_temps() los borra para no dejar «.comarca-….part».
_PENDING = set()
_PENDING_LOCK = threading.Lock()


def free_base(folder, stem, exts):
    """Ruta base (sin extensión) para la que no existe ningún «base + ext» de exts."""
    n = 0
    while True:
        base = os.path.join(folder, stem if n == 0 else f"{stem} ({n})")
        if not any(os.path.lexists(base + e) for e in exts):
            return base
        n += 1


def free_path(path):
    """La misma ruta si no existe; si existe, «nombre (1).ext», «nombre (2).ext»…"""
    folder, name = os.path.split(path)
    stem, ext = os.path.splitext(name)
    return free_base(folder, stem, [ext]) + ext


def temp_beside(dest, suffix=None):
    """Archivo temporal vacío en la misma carpeta que dest (para renombrarlo después)."""
    folder = os.path.dirname(dest) or "."
    # Sin tempfile.mkstemp: en Windows, en una carpeta sin permiso, reintenta 2^31 veces y no termina nunca.
    tmp = os.path.join(folder, f".comarca-{uuid.uuid4().hex}{suffix or os.path.splitext(dest)[1] + '.part'}")
    try:
        os.close(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600))
    except PermissionError as e:
        raise RuntimeError(f"No hay permiso para guardar en la carpeta «{folder}».") from e
    with _PENDING_LOCK:
        _PENDING.add(tmp)
    return tmp


def _forget(tmp):
    with _PENDING_LOCK:
        _PENDING.discard(tmp)


def commit_new(tmp, dest):
    """Mueve tmp a dest sin sobrescribir: si dest apareció mientras tanto, usa un nombre libre.
    Devuelve la ruta final."""
    while True:
        dest = free_path(dest)
        try:
            if os.name == "nt":
                os.rename(tmp, dest)       # en Windows falla si dest ya existe
            else:
                os.link(tmp, dest)         # falla si dest ya existe
                os.unlink(tmp)
            _forget(tmp)
            return dest
        except FileExistsError:
            continue


def write_text_new(dest, text):
    """Escribe un archivo de texto completo (temporal + renombrado) sin pisar nada. Devuelve la ruta final."""
    tmp = temp_beside(dest)
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(text)
        return commit_new(tmp, dest)
    except BaseException:
        remove_quietly(tmp)
        raise


def remove_quietly(path):
    try:
        os.remove(path)
    except FileNotFoundError:
        pass
    except OSError:
        return
    _forget(path)


def cleanup_temps():
    """Borra los temporales que siguen a medias (al cerrar la app). Devuelve cuántos borró."""
    with _PENDING_LOCK:
        pending = list(_PENDING)
    for tmp in pending:
        remove_quietly(tmp)
    return len(pending)
