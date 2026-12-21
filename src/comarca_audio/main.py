"""Punto de entrada: servidor local + ventana nativa (WebView2).

Si la ventana nativa no puede abrirse, se usa Edge en modo app como respaldo y
la app se cierra sola cuando esa ventana deja de dar señales.
"""
import os
import subprocess
import threading
import time
import webbrowser

from . import APP_NAME, __version__, engine, paths, server, setup_gpu

FILE_TYPES = ("Videos y audios (" + ";".join("*." + e for e in server.EXTS) + ")",
              "Todos los archivos (*.*)")


def _preload_model():
    if setup_gpu.model_ready():
        try:
            engine.get_model()
        except Exception:
            pass  # el error se mostrará al transcribir


def _edge_fallback(url, srv):
    for edge in (r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
                 r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"):
        if os.path.isfile(edge):
            subprocess.Popen([edge, f"--app={url}", f"--user-data-dir={paths.WEBVIEW_DIR}-edge",
                              "--window-size=900,880", "--no-first-run"])
            break
    else:
        webbrowser.open(url)
    server.STATE["last_ping"] = time.time()
    while True:  # sin ventana nativa: cerrar cuando la página deja de hacer ping
        time.sleep(5)
        if not server.STATE["working"] and time.time() - server.STATE["last_ping"] > 20:
            srv.shutdown()
            return


def main():
    srv = server.make_server()
    url = server.Handler.origin + "/"
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    threading.Thread(target=_preload_model, daemon=True).start()

    try:
        import webview
    except Exception:
        return _edge_fallback(url, srv)

    window = webview.create_window(f"{APP_NAME} {__version__}", url, width=920, height=900,
                                   min_size=(480, 640), background_color="#121316")

    def picker():
        kind = getattr(getattr(webview, "FileDialog", None), "OPEN", None) or webview.OPEN_DIALOG
        return window.create_file_dialog(kind, allow_multiple=True, file_types=FILE_TYPES) or []

    server.PICKER = picker
    try:
        webview.start(gui="edgechromium", private_mode=False, storage_path=paths.WEBVIEW_DIR)
    except Exception:
        return _edge_fallback(url, srv)
    srv.shutdown()
    engine.shutdown()  # detiene ffmpeg y borra los temporales si se cierra a mitad de un trabajo
    os._exit(0)  # cierra también los hilos de trabajo pendientes


if __name__ == "__main__":
    main()
