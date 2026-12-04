"""Lanzador de Comarca Audio (lo usa PyInstaller y sirve para ejecutar en desarrollo)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "src"))

from comarca_audio.main import main  # noqa: E402

if __name__ == "__main__":
    main()
