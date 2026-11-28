# Desgrabador

Transcribe audio y video a texto y subtítulos, **en tu propio equipo**, desde la terminal o desde una interfaz web local. Acepta archivos (MP3, M4A, WAV, MP4, MKV...) o enlaces (YouTube, Vimeo, Drive) y exporta TXT, SRT, VTT y JSON.

La versión 2 reescribe la herramienta con un motor **entre 2,3 y 4,3 veces más rápido** que el original, medido con un benchmark reproducible, y con subtítulos que respetan las reglas de legibilidad.

[![CI](https://github.com/dannygetcode/Desgrabadora/actions/workflows/ci.yml/badge.svg)](https://github.com/dannygetcode/Desgrabadora/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![faster-whisper](https://img.shields.io/badge/faster--whisper-CTranslate2-444444)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![FFmpeg](https://img.shields.io/badge/FFmpeg-007808?logo=ffmpeg&logoColor=white)

![Resultado de una transcripción en la interfaz web](docs/capturas/04-resultado.png)

## Qué hace

- **Rápido en CPU:** faster-whisper con pesos de 8 bits y modo por lotes. Una clase de 6 minutos queda lista en unos 37 s en un portátil sin GPU (10× más rápido que el tiempo real).
- **No inventa texto en los silencios:** un detector de voz salta las pausas, que es donde el motor original alucinaba.
- **Subtítulos usables:** hasta 2 líneas de 42 caracteres y 6 s por bloque, cortando en la puntuación y sin palabras sueltas.
- **Detecta el idioma** automáticamente, o lo fijas con `-i es`.
- **Privado:** todo se procesa en tu equipo; la interfaz web solo escucha en `127.0.0.1`.
- **Sin sobrescribir:** si ya existe `clase.srt`, guarda `clase (2).srt`.

## Instalación

Requisitos: Python 3.10 o superior y [FFmpeg](https://ffmpeg.org/download.html) en el `PATH`.

```bash
git clone https://github.com/dannygetcode/Desgrabadora.git
cd Desgrabadora
pip install .            # o: uv sync
```

La primera transcripción descarga el modelo elegido (`small` pesa unos 480 MB) y lo deja en caché.

## Uso desde la terminal

```bash
desgrabador clase.mp4                          # TXT y SRT en ./transcripciones
desgrabador clase.mp4 entrevista.m4a -f txt srt vtt json
desgrabador "https://youtu.be/..." -m base -i es
desgrabador grabacion.wav --mejorar-audio      # filtra ruido de fondo
```

| Opción | Para qué | Por defecto |
|---|---|---|
| `-m, --modelo` | `tiny`, `base`, `small`, `medium`, `large-v3-turbo`, `large-v3` | `small` |
| `-i, --idioma` | Código del idioma (`es`, `en`...) o `auto` | `auto` |
| `-f, --formatos` | `txt`, `srt`, `vtt`, `json` | `txt srt` |
| `-o, --salida` | Carpeta de salida | `transcripciones` |
| `--dispositivo` | `auto`, `cpu` o `cuda` | `auto` |
| `--secuencial` | Desactiva el modo por lotes (usa menos memoria) | |
| `--mejorar-audio` | Filtro de ruido y normalización dinámica | |
| `--aislar-voz` | Separa la voz de la música con Demucs (`pip install ".[voz]"`) | |

## Interfaz web local

```bash
desgrabador web                 # abre http://127.0.0.1:8765
```

Arrastras un archivo o pegas un enlace, eliges modelo, idioma y formatos, y la transcripción aparece por tandas mientras se procesa. Al terminar puedes copiar el texto o descargar cada formato. Los trabajos se procesan en orden con el modelo ya cargado.

| Inicio | Transcribiendo (48 %) |
|---|---|
| ![Pantalla de inicio](docs/capturas/01-inicio.png) | ![Transcripción en curso](docs/capturas/03-en-vivo.png) |

| Archivo elegido | Celular |
|---|---|
| ![Archivo elegido con formatos](docs/capturas/02-archivo-elegido.png) | ![Vista en celular](docs/capturas/05-movil.png) |

## Rendimiento

Medido en un Intel Core i5-9300H, solo CPU, con el modelo `small`. Detalle y método en [`bench/resultados.md`](bench/resultados.md).

| Audio | Versión 1 (openai-whisper) | **Versión 2** | Mejora |
|---|---|---|---|
| Limpio, 4 min 38 s | 75,8 s · WER 1,15 % | **33,2 s · WER 1,15 %** | 2,3× |
| Con ruido, 4 min 38 s | 84,0 s · WER 1,30 % | **28,1 s · WER 1,15 %** | 3,0× |
| Con pausas, 6 min 8 s | 119,0 s · WER **7,50 %** | **27,9 s · WER 1,30 %** | 4,3× |

WER es la tasa de error por palabra frente al texto original. La versión 1 además transcribía cada archivo dos veces por un error, así que en la práctica tardaba el doble de lo que muestra la tabla.

Para reproducirlo (Windows, por la voz de prueba):

```bash
powershell -File bench/generar_audio.ps1
uv run python bench/medir.py --motor lotes --modelo small
uv run --with openai-whisper python bench/medir.py --motor openai --modelo small
```

## Arquitectura

El CLI y la interfaz web son dos entradas sobre el mismo núcleo. El `pipeline` coordina cuatro módulos y recibe el motor por parámetro, así las pruebas corren sin cargar Whisper.

![Diagrama de componentes](docs/diagramas/01-componentes.svg)

Cada archivo pasa por cinco etapas. El audio se decodifica con FFmpeg **una sola vez y directo a memoria**, sin archivos intermedios.

![Recorrido de un archivo](docs/diagramas/02-recorrido.svg)

En la web, la API crea el trabajo, un hilo lo procesa y el navegador recibe el avance por *Server-Sent Events*.

![Secuencia en la interfaz web](docs/diagramas/03-secuencia-web.svg)

### Decisiones tomadas con mediciones

| Decisión | Por qué |
|---|---|
| faster-whisper en lugar de openai-whisper | 2,3× a 4,3× más rápido con la misma precisión; además no depende de PyTorch (unos 2 GB menos) |
| Modo por lotes de 4 | Lote 8 no fue más rápido en CPU y usa más memoria |
| Sin `loudnorm` por defecto | No cambió el WER y costaba 5 a 7 s por archivo |
| Marcas por palabra solo para SRT, VTT o JSON | Cuestan 12 % a 14 % más; el TXT no las necesita |
| Decodificar con FFmpeg y pasar el arreglo al motor | Evita una incompatibilidad de PyAV y un segundo paso de conversión |

## Desarrollo

```bash
uv sync
uv run pytest            # 27 pruebas: exportadores, subtítulos, pipeline, CLI y API web
uv run ruff check . && uv run ruff format --check .
```

```
src/desgrabador/
├── cli.py          Comandos `desgrabador` y `desgrabador web`
├── pipeline.py     Etapas y eventos de progreso
├── fuentes.py      Archivos locales y enlaces (yt-dlp)
├── audio.py        FFmpeg y Demucs
├── motor.py        faster-whisper, caché del modelo
├── exportar.py     TXT, SRT, VTT, JSON y cortes de subtítulos
├── modelos.py      Tipos compartidos
└── web/            FastAPI, cola de trabajos e interfaz (HTML, CSS y JS sin compilación)
bench/              Benchmark reproducible y resultados
```

## Limitaciones y siguientes pasos

- La GPU necesita CUDA 12 y cuDNN 9. Con drivers antiguos, `auto` usa la CPU.
- No separa hablantes (diarización). Es el siguiente paso natural, con pyannote.
- Las mediciones usan voz sintética; con grabaciones reales el WER será mayor, aunque la diferencia de velocidad se mantiene.
- La versión original está en la etiqueta [`v0.1-original`](https://github.com/dannygetcode/Desgrabadora/tree/v0.1-original).
