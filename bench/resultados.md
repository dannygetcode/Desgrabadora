# Resultados del benchmark

Medido el 28 de noviembre de 2026 en un portátil con **Intel Core i5-9300H (4 núcleos, 8 hilos) y 16 GB de RAM, solo CPU**. Python 3.12, `openai-whisper` 20250625, `faster-whisper` 1.2.1.

Los audios son la lectura de [`referencia.txt`](referencia.txt) con la voz en español de Windows, repetida tres veces. Se generan con [`generar_audio.ps1`](generar_audio.ps1):

| Audio | Duración | Qué simula |
|---|---|---|
| `limpio` | 4 min 38 s | Grabación clara |
| `ruido` | 4 min 38 s | Ruido rosa de fondo (ventilador, tráfico) |
| `pausas` | 6 min 8 s | Tres silencios de 30 s, como una clase con pausas |

WER es la tasa de error por palabra frente al texto original (menos es mejor). El tiempo es solo la transcripción, sin cargar el modelo. Entre ejecuciones el tiempo varió hasta un 15 % (por ejemplo, `limpio` con lotes dio 33,2 s y luego 28,0 s); el WER no cambió.

## Modelo `small` (el predeterminado)

| Audio | openai-whisper (v1) | faster-whisper secuencial | **faster-whisper por lotes (v2)** | Mejora |
|---|---|---|---|---|
| Limpio | 75,8 s · WER 1,15 % | 41,5 s · 1,01 % | **33,2 s · 1,15 %** | 2,3× |
| Con ruido | 84,0 s · WER 1,30 % | 40,9 s · 0,87 % | **28,1 s · 1,15 %** | 3,0× |
| Con pausas | 119,0 s · WER **7,50 %** | 47,6 s · 1,15 % | **27,9 s · 1,30 %** | 4,3× |

Con pausas, openai-whisper inventa texto en los silencios (alucinaciones) y por eso su WER sube a 7,5 %. El modo por lotes corta el audio con un detector de voz antes de transcribir, así que salta los silencios.

## Modelo `base`

| Audio | openai-whisper (v1) | **faster-whisper por lotes (v2)** | Mejora |
|---|---|---|---|
| Limpio | 30,1 s · WER 0,87 % | **9,6 s · 1,15 %** | 3,1× |
| Con ruido | 27,6 s · WER 1,88 % | 13,7 s · 1,88 % (secuencial) | 2,0× |

## Otras decisiones medidas

| Pregunta | Medición | Decisión |
|---|---|---|
| ¿Normalizar el volumen con `loudnorm` ayuda? | Mismo WER con y sin filtro; cuesta 4,9 a 6,6 s por audio | Se quitó del flujo normal. Queda en `--mejorar-audio`, con `dynaudnorm` (0,1 s) |
| ¿Cuánto cuestan las marcas de tiempo por palabra? | 12 % a 14 % más de tiempo de transcripción | Solo se piden si se exporta SRT, VTT o JSON |
| ¿Lote de 4 u 8? | 33,2 s frente a 33,8 s en CPU | Lote de 4: igual de rápido y usa menos memoria |

## De punta a punta con la versión 2

`desgrabador clase.wav -f srt` sobre el audio con pausas (6 min 8 s), incluyendo la preparación del audio y las marcas por palabra: **36,9 s en total, 10× más rápido que el tiempo real**. La versión 1 además transcribía cada audio dos veces por un error, así que tardaba más de 4 minutos en el mismo archivo.

Los subtítulos resultantes: 78 bloques, ninguna línea pasa de 42 caracteres, ningún bloque dura más de 6 s y no quedan palabras sueltas.
