# Desgrabador

Herramienta de línea de comandos que convierte a texto cualquier video o audio, ya sea un archivo local o una URL (YouTube, Drive, etc.). Usa [Whisper](https://github.com/openai/whisper) para transcribir y genera la transcripción en `.txt` y subtítulos en `.srt`.

## Cómo funciona

1. **Obtiene el audio**: descarga la pista de audio de la URL con `yt-dlp` o convierte el archivo local a WAV con FFmpeg.
2. **Normaliza el volumen** con el filtro `loudnorm` de FFmpeg.
3. **Aísla la voz** (opcional) con Demucs, separando la voz de la música y el fondo.
4. **Mejora el audio** (opcional) con filtros de FFmpeg para reducir ruido y comprimir.
5. **Transcribe** con Whisper y guarda los resultados.

Los pasos 3 y 4 se preguntan durante la ejecución (`s/n`).

## Requisitos

- Python 3.10 o superior
- [FFmpeg](https://ffmpeg.org/download.html) instalado y en el `PATH`
- [Demucs](https://github.com/facebookresearch/demucs), solo si se quiere aislar la voz (ver instalación)
- GPU con CUDA (opcional, para transcribir más rápido)

## Instalación

```bash
git clone https://github.com/dannygetcode/Desgrabadora.git
cd Desgrabadora
python -m venv venv
# Windows: venv\Scripts\activate   |   Linux/macOS: source venv/bin/activate
pip install -r requirements.txt
pip install -e .
```

Con esto queda disponible el comando `desgrabador`.

Para poder aislar la voz, instalar también Demucs:

```bash
pip install -e ".[voz]"
```

## Uso

```bash
# Archivo local
desgrabador -s "clase.mp4"

# URL de YouTube con un modelo más preciso
desgrabador -s "https://youtu.be/XXXXXXXX" -m small

# Usando GPU y otra carpeta de salida
desgrabador -s "entrevista.mp3" -m medium --device cuda -o resultados
```

### Opciones

| Opción | Descripción | Por defecto |
|---|---|---|
| `-s`, `--source` | URL o ruta del archivo (obligatorio) | — |
| `-m`, `--model` | Modelo de Whisper: `tiny`, `base`, `small`, `medium`, `large` | `base` |
| `-o`, `--output-dir` | Carpeta de salida | `outputs` |
| `--language` | Idioma del audio | `es` |
| `--device` | `cpu` o `cuda` | `cpu` |
| `--temperature` | Temperatura de Whisper | `0.0` |
| `--no-txt` | No generar el `.txt` | — |
| `--no-srt` | No generar el `.srt` | — |

Los modelos más grandes son más precisos pero más lentos y usan más memoria.

### Formatos soportados

- Audio: `.wav`, `.mp3`, `.m4a`, `.flac`, `.ogg`
- Video: `.mp4`, `.mkv`, `.mov`, `.avi`, `.webm`

## Resultados

En la carpeta de salida (`outputs/` por defecto) quedan:

- `transcripcion.txt`: el texto completo.
- `transcripcion.srt`: subtítulos con marcas de tiempo.
- Los archivos de audio intermedios (`media.wav`, `media_normalized.wav`, etc.).

## Estructura

```
src/desgrabador/
├── cli.py          # Comando principal y argumentos
├── downloader.py   # Descarga, conversión y procesamiento de audio (yt-dlp, FFmpeg, Demucs)
└── parser.py       # Transcripción con Whisper y exportación a TXT/SRT
```
