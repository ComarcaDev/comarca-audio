# Componentes de terceros

Comarca Audio se distribuye bajo licencia MIT (ver `LICENSE`). Incluye o descarga los siguientes componentes, cada uno con su propia licencia:

| Componente | Uso | Licencia |
|---|---|---|
| [FFmpeg](https://ffmpeg.org) (build de [gyan.dev](https://www.gyan.dev/ffmpeg/builds/)) | Conversión a MP3. Se incluye como programa independiente (`bin/ffmpeg.exe`). | GPL v3. Código fuente: https://ffmpeg.org/download.html y https://github.com/GyanD/codexffmpeg |
| [faster-whisper](https://github.com/SYSTRAN/faster-whisper) | Motor de transcripción | MIT |
| [CTranslate2](https://github.com/OpenNMT/CTranslate2) | Inferencia del modelo | MIT |
| Modelo [Whisper large-v3-turbo](https://huggingface.co/mobiuslabsgmbh/faster-whisper-large-v3-turbo) (OpenAI) | Se descarga en el primer uso | MIT |
| Silero VAD (incluido en faster-whisper) | Detección de voz | MIT |
| [PyAV](https://github.com/PyAV-Org/PyAV) | Lectura de audio | BSD-3-Clause |
| [ONNX Runtime](https://github.com/microsoft/onnxruntime) | VAD | MIT |
| [pywebview](https://github.com/r0x0r/pywebview) / [pythonnet](https://github.com/pythonnet/pythonnet) | Ventana de la app | BSD-3-Clause / MIT |
| NVIDIA cuBLAS, cuDNN, NVRTC | Aceleración por GPU. Se descargan en el primer uso desde los paquetes oficiales de NVIDIA en PyPI. | NVIDIA Software License Agreement |
| Python | Intérprete incluido por PyInstaller | PSF License |
| Fuente [Figtree](https://github.com/erikdkennedy/figtree) (subconjuntos de Google Fonts) | Tipografía de la interfaz, incluida en `ui/fonts/` para que se vea igual sin internet | SIL Open Font License 1.1 (`ui/fonts/OFL.txt`) |
