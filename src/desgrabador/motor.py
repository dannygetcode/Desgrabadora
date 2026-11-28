"""Motor de transcripción: faster-whisper (CTranslate2).

Frente a openai-whisper sobre PyTorch, en CPU es entre 2 y 4 veces más rápido con la
misma precisión (ver bench/resultados.md), porque usa enteros de 8 bits y, en modo por
lotes, corta el audio con un detector de voz y transcribe varios trozos a la vez.
"""

from __future__ import annotations

import threading
from collections.abc import Callable, Iterator

import numpy as np

from desgrabador.audio import FRECUENCIA
from desgrabador.modelos import Opciones, Palabra, Segmento, Transcripcion

_cache: dict[tuple[str, str, str], object] = {}
_cerrojo = threading.Lock()


def _resolver_dispositivo(dispositivo: str) -> tuple[str, str]:
    """Elige dispositivo y precisión. int8 en CPU; float16 en GPU."""
    if dispositivo == "auto":
        try:
            import ctranslate2

            dispositivo = "cuda" if ctranslate2.get_cuda_device_count() > 0 else "cpu"
        except Exception:  # sin CUDA o sin drivers compatibles
            dispositivo = "cpu"
    return dispositivo, ("float16" if dispositivo == "cuda" else "int8")


def cargar_modelo(nombre: str, dispositivo: str = "auto"):
    """Carga el modelo una sola vez por proceso (la interfaz web lo reutiliza)."""
    from faster_whisper import WhisperModel

    disp, precision = _resolver_dispositivo(dispositivo)
    clave = (nombre, disp, precision)
    with _cerrojo:
        if clave not in _cache:
            _cache[clave] = WhisperModel(nombre, device=disp, compute_type=precision)
        return _cache[clave]


class MotorWhisper:
    def transcribir(
        self, audio: np.ndarray, opciones: Opciones, al_avanzar: Callable[[Segmento], None] | None = None
    ) -> Transcripcion:
        from faster_whisper import BatchedInferencePipeline

        modelo = cargar_modelo(opciones.modelo, opciones.dispositivo)
        comunes = {
            "language": opciones.idioma,
            "beam_size": 1,
            "temperature": 0.0,
            "word_timestamps": opciones.necesita_palabras,
        }
        if opciones.lote > 1:
            flujo, info = BatchedInferencePipeline(model=modelo).transcribe(audio, batch_size=opciones.lote, **comunes)
        else:
            # Secuencial con detector de voz: evita que el modelo invente texto en los silencios.
            flujo, info = modelo.transcribe(audio, vad_filter=True, **comunes)

        segmentos = []
        for s in _limpiar(flujo):
            segmentos.append(s)
            if al_avanzar:
                al_avanzar(s)
        return Transcripcion(segmentos, info.language, info.language_probability, len(audio) / FRECUENCIA)


def _limpiar(flujo) -> Iterator[Segmento]:
    for s in flujo:
        texto = s.text.strip()
        if texto:
            palabras = tuple(
                Palabra(round(p.start, 2), round(p.end, 2), p.word.strip()) for p in (s.words or []) if p.word.strip()
            )
            yield Segmento(round(s.start, 2), round(s.end, 2), texto, palabras)
