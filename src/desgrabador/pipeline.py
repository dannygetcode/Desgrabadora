"""Orquesta las etapas: obtener → preparar → transcribir → exportar.

Emite eventos de progreso para que el CLI y la interfaz web muestren el avance y los
segmentos a medida que salen. El motor se inyecta, así las pruebas no cargan Whisper.
"""

from __future__ import annotations

import tempfile
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal, Protocol

import numpy as np

from desgrabador import audio, exportar, fuentes
from desgrabador.modelos import Opciones, Segmento, Tiempos, Transcripcion

Etapa = Literal["obtener", "preparar", "transcribir", "exportar", "listo"]


@dataclass(frozen=True)
class Evento:
    etapa: Etapa
    progreso: float  # 0 a 1 dentro de la etapa
    mensaje: str
    segmento: Segmento | None = None


@dataclass
class Resultado:
    transcripcion: Transcripcion
    nombre: str
    archivos: list[Path]
    tiempos: Tiempos = field(default_factory=Tiempos)

    @property
    def velocidad(self) -> float:
        """Cuántas veces más rápido que la duración del audio."""
        return self.transcripcion.duracion / self.tiempos.total if self.tiempos.total else 0.0


class Motor(Protocol):
    def transcribir(
        self, audio: np.ndarray, opciones: Opciones, al_avanzar: Callable[[Segmento], None] | None = None
    ) -> Transcripcion: ...


def desgrabar(
    origen: str,
    opciones: Opciones,
    carpeta_salida: Path,
    motor: Motor | None = None,
    al_evento: Callable[[Evento], None] | None = None,
) -> Resultado:
    if motor is None:
        from desgrabador.motor import MotorWhisper

        motor = MotorWhisper()
    avisar = al_evento or (lambda _e: None)
    tiempos = Tiempos()

    with tempfile.TemporaryDirectory(prefix="desgrabador-") as temporal:
        t = time.perf_counter()
        avisar(Evento("obtener", 0, "Descargando el audio del enlace" if fuentes.es_enlace(origen) else "Leyendo"))
        ruta, nombre = fuentes.resolver(origen, Path(temporal))
        if opciones.aislar_voz:
            avisar(Evento("obtener", 0.5, "Separando la voz de la música (Demucs)"))
            ruta = audio.aislar_voz(ruta)
        tiempos.obtener = time.perf_counter() - t

        t = time.perf_counter()
        avisar(Evento("preparar", 0, "Convirtiendo y normalizando el audio"))
        pcm = audio.preparar(ruta, mejorar=opciones.mejorar_audio)
        duracion = len(pcm) / audio.FRECUENCIA
        tiempos.preparar = time.perf_counter() - t

    t = time.perf_counter()
    avisar(Evento("transcribir", 0, f"Transcribiendo {_minutos(duracion)} con el modelo {opciones.modelo}"))

    def al_avanzar(s: Segmento) -> None:
        avisar(Evento("transcribir", min(s.fin / duracion, 1.0), "Transcribiendo", s))

    transcripcion = motor.transcribir(pcm, opciones, al_avanzar)
    tiempos.transcribir = time.perf_counter() - t

    t = time.perf_counter()
    avisar(Evento("exportar", 0, "Guardando archivos"))
    archivos = exportar.escribir(transcripcion, carpeta_salida, nombre, opciones.formatos)
    tiempos.exportar = time.perf_counter() - t

    resultado = Resultado(transcripcion, nombre, archivos, tiempos)
    avisar(Evento("listo", 1, f"Listo en {tiempos.total:.1f} s ({resultado.velocidad:.1f}× tiempo real)"))
    return resultado


def _minutos(segundos: float) -> str:
    m, s = divmod(round(segundos), 60)
    return f"{m} min {s:02} s" if m else f"{s} s"
