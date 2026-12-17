import os
import sys
import tempfile

# Carpeta de datos de la app en un temporal (paths crea carpetas al importarse)
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="comarca-audio-pruebas-")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
