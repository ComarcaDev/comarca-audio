# Registro de cambios

Formato basado en [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/) y [versionado semántico](https://semver.org/lang/es/).

## [1.2.0] - 2026-12-21
Primera Release con los cambios de 1.1.0, que no se publicó por separado: **no se sobrescribe ningún archivo**, las **descargas del primer uso se comprueban con SHA-256**, **respaldo en CPU** si la GPU falla al transcribir y compilación y publicación automáticas en GitHub Actions. El detalle está en la sección 1.1.0 de este registro.

### Añadido
- **Botón Cancelar** mientras se trabaja: detiene ffmpeg o la transcripción en cuanto puede. Lo ya terminado (por ejemplo, el MP3 de un video cuya transcripción se cancela) se conserva y se puede abrir; los archivos siguientes de la lista quedan como «Cancelado».

### Corregido
- **«Volumen YouTube» con un archivo MP3** no hacía nada: ahora crea otro MP3 a −14 LUFS y el original no se toca.
- **Carpeta sin permiso de escritura:** el trabajo se quedaba en marcha para siempre; ahora termina con un aviso claro.
- Si falla la copia de un archivo arrastrado (por ejemplo, disco lleno), se avisa en vez de quedarse en «Copiando…».
- **Cerrar la ventana a mitad de una conversión** dejaba ffmpeg trabajando en segundo plano y un archivo temporal `.comarca-….part` junto al video. Ahora se detiene ffmpeg y se borran los temporales.
- **Librerías de la GPU incompletas:** se comprueba el tamaño exacto de las 16 DLL de NVIDIA (antes, solo que existieran 4). Una DLL cortada o que falta, por ejemplo de una primera configuración interrumpida con la versión 1.0.0, hace que se vuelvan a descargar en lugar de fallar al usar la GPU.
- La interfaz **ya no carga la fuente desde Google Fonts**: Figtree va incluida en la app, así que se ve igual sin internet y no se hace ninguna petición a Google al abrirla.
- Si falla un archivo, el MP3 que ya se había creado se puede abrir desde la app.
- El aviso tras arrastrar archivos indica la carpeta real de las copias (en la versión portátil es `data\archivos`), y el pie de la ventana aclara que los resultados de un archivo arrastrado se guardan junto a su copia.
- La barra de progreso de la transcripción de un archivo MP3 ya no empieza en el 25 %.

### Seguridad
- El servidor local solo atiende peticiones dirigidas a su propia dirección (`127.0.0.1:<puerto>`), lo que bloquea el *DNS rebinding* desde una página web. Un cuerpo JSON no válido se responde con un error 400 en lugar de cortar la conexión.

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
