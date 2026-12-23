<p align="center"><img src="assets/icon.png" width="96" alt="Comarca Audio"></p>

<h1 align="center">Comarca Audio</h1>
<p align="center"><b>Video a MP3 y transcripción profesional en dos clics.</b><br>
Todo en tu PC, gratis y sin subir nada a internet.</p>

<p align="center">
  <a href="https://github.com/ComarcaDev/comarca-audio/releases/latest"><img alt="Descargar" src="https://img.shields.io/github/v/release/ComarcaDev/comarca-audio?label=descargar&color=ff4d2e"></a>
  <img alt="Windows" src="https://img.shields.io/badge/Windows-10%20%7C%2011-0078d4">
  <img alt="Licencia MIT" src="https://img.shields.io/badge/licencia-MIT-2ea44f">
</p>

> **Proyecto archivado el 23-12-2026.** Queda para consulta y ya no recibe cambios. La última versión es la 1.2.0. Si tienes la 1.0.0, actualízala: sobrescribe sin avisar los archivos con el mismo nombre.

![Comarca Audio](docs/captura.png)

## Qué hace

- **MP3 320 kbps** a partir de MP4, MOV, MKV, AVI, WEBM o cualquier audio, con opción de volumen estándar de YouTube (−14 LUFS).
- **Transcripción profesional** con Whisper large-v3-turbo: texto ordenado en párrafos (`.txt`) y subtítulos listos para YouTube o DaVinci Resolve (`.srt`, 2 líneas).
- Usa tu **tarjeta NVIDIA** si la tienes (un video de 10 minutos se transcribe en menos de un minuto) y, si no, la CPU.
- Varios archivos a la vez, arrastrar y soltar, texto en vivo mientras transcribe y botón **Cancelar**.

## Descarga

En [**Releases**](https://github.com/ComarcaDev/comarca-audio/releases/latest):

| Archivo | Para quién |
|---|---|
| `ComarcaAudio-x.y.z-Setup.exe` | **Recomendado.** Instala la app con acceso en el menú Inicio (no pide permisos de administrador). |
| `ComarcaAudio-x.y.z-Portable.zip` | Sin instalar: descomprime y abre `Comarca Audio.exe`. Ideal para una memoria USB. |
| `SHA256SUMS.txt` | Sumas para comprobar las descargas. |

> Windows puede mostrar «Windows protegió su PC» porque la app no está firmada digitalmente: pulsa **Más información → Ejecutar de todas formas**.

## Cómo se usa

1. **Elige o arrastra** tus videos a la ventana.
2. Pulsa **Convertir y transcribir**.

Los archivos `nombre.mp3`, `nombre.txt` y `nombre.srt` se guardan **junto al video original** (los videos arrastrados se copian antes a `Videos\Comarca Audio`, ver abajo). Nunca se sobrescribe nada: si ya existen, los nuevos se llaman `nombre (1).mp3`, `nombre (1).txt`…

**La primera vez** la app descarga el modelo de transcripción (1,6 GB) y, si tienes una tarjeta NVIDIA, sus librerías (unos 1,3 GB). Cada descarga se comprueba con SHA-256. Después funciona sin internet.

Si la GPU falla al transcribir (por ejemplo, por falta de memoria de video), la app reintenta ese archivo con la CPU.

**Cancelar** detiene el trabajo en curso: lo que ya estaba terminado (por ejemplo, el MP3 de un video cuya transcripción se cancela) se conserva y no quedan archivos a medias. Lo mismo al cerrar la ventana a mitad de un trabajo.

## Requisitos

- Windows 10 u 11 de 64 bits (con Microsoft Edge WebView2, que ya viene en Windows 11).
- Recomendado: GPU NVIDIA con 4 GB de VRAM o más y drivers actualizados.
- Unos 4 GB libres en disco.

## Dónde guarda sus datos

| Modo | Modelos y librerías | Archivos arrastrados |
|---|---|---|
| Instalada | `%LOCALAPPDATA%\Comarca Audio` | `Videos\Comarca Audio` |
| Portátil | `data\` junto al `.exe` | `data\archivos` |

Al desinstalar, el asistente pregunta si quieres borrar también los modelos descargados.

## Compilar desde el código

Necesitas Python 3.13, [ffmpeg](https://www.gyan.dev/ffmpeg/builds/) en el PATH e [Inno Setup 6](https://jrsoftware.org/isinfo.php).

```powershell
powershell -ExecutionPolicy Bypass -File scripts\build.ps1
```

Genera en `release\` el instalador, el ZIP portátil y `SHA256SUMS.txt`. Para ejecutar en modo desarrollo: `.venv\Scripts\python.exe launcher.py`.

Pruebas: `pip install pytest` y `python -m pytest -q tests`.

Publicar una versión nueva:
1. Cambia `__version__` en `src/comarca_audio/__init__.py` y anota los cambios en `CHANGELOG.md`.
2. Crea y sube la etiqueta `vX.Y.Z`. GitHub Actions (`.github/workflows/ci.yml`) pasa las pruebas, compila en Windows y publica la Release con el instalador, el ZIP portátil y `SHA256SUMS.txt` (no sobrescribe una Release existente).
3. Alternativa local: `scripts\build.ps1` y luego `scripts\release.ps1`.

## Estructura

```
src/comarca_audio/   código de la app (servidor local, motor, interfaz en ui/)
assets/              icono
installer/           script de Inno Setup
scripts/             build.ps1 y release.ps1
docs/                capturas y LÉEME de la versión portátil
```

## Licencia

[MIT](LICENSE). Los componentes de terceros (FFmpeg, Whisper, NVIDIA…) tienen sus propias licencias: ver [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).
