# Registro de cambios

Formato basado en [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/) y [versionado semántico](https://semver.org/lang/es/).

## [1.1.0] - 2026-12-17
### Corregido
- **Ya no se sobrescriben archivos.** Si junto al video ya existe `nombre.mp3`, `nombre.txt` o `nombre.srt` (por ejemplo, de otro video con el mismo nombre o un MP3 editado a mano), los resultados nuevos se guardan como `nombre (1).mp3`, `nombre (1).txt`… Los archivos se escriben completos antes de aparecer con su nombre final.
- Los archivos arrastrados a la ventana ya no pisan una copia anterior con el mismo nombre (que podía seguir en cola): se copian como `nombre (1).mp4`…; una copia interrumpida se descarta.

### Añadido
- **Respaldo en CPU:** si la transcripción falla en la GPU (falta una DLL de CUDA/cuDNN o se agota la memoria de video), el archivo se vuelve a transcribir en la CPU y el resto de la sesión sigue en la CPU.
- Integración continua en GitHub Actions: pruebas, compilación del instalador y del ZIP portátil en Windows, y publicación de la Release al crear la etiqueta.
- Pruebas automáticas (pytest).

### Seguridad
- Las descargas del primer uso se comprueban con **SHA-256**: las librerías de NVIDIA (huella publicada en PyPI) y el modelo Whisper large-v3-turbo, ahora fijado a un commit concreto de Hugging Face en lugar de la rama `main`. Una descarga dañada o distinta se descarta.
- Las DLL de la GPU se extraen a un temporal y se renombran al terminar: un corte ya no deja una DLL a medias.
- Dependencias de compilación fijadas (`pywebview==6.2.1`, `pyinstaller==6.22.3`, `pillow==13.0.0`) y FFmpeg 9.1 (gyan.dev) verificado con SHA-256 al compilar.

## [1.0.0] - 2026-12-04
### Añadido
- Conversión de video (MP4, MOV, MKV, AVI, WEBM…) y audio a **MP3 320 kbps**, con normalización opcional a −14 LUFS.
- **Transcripción profesional** local con Whisper large-v3-turbo en la GPU (NVIDIA) o la CPU: TXT en párrafos y SRT con subtítulos de 2 líneas.
- Idioma automático o fijo (español, inglés, portugués, francés).
- Varios archivos a la vez, arrastrar y soltar, texto en vivo mientras transcribe.
- Botones para copiar el texto, abrir el TXT, escuchar el MP3 y abrir la carpeta.
- Primera configuración guiada: descarga de las librerías de la GPU y del modelo con barra de progreso.
- Instalador para Windows (sin permisos de administrador) y versión portátil.
