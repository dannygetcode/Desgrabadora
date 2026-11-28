"""Cola de trabajos de la interfaz web.

Un solo hilo procesa los trabajos en orden: Whisper ya usa todos los núcleos, así que
transcribir dos a la vez sería más lento. El modelo queda cargado entre trabajos.
"""

from __future__ import annotations

import queue
import shutil
import threading
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

from desgrabador.audio import AudioError
from desgrabador.fuentes import FuenteError
from desgrabador.modelos import Opciones
from desgrabador.pipeline import Evento, Motor, desgrabar

Estado = Literal["en_cola", "procesando", "listo", "error"]


@dataclass
class Trabajo:
    id: str
    origen: str
    nombre: str
    opciones: Opciones
    estado: Estado = "en_cola"
    eventos: list[dict] = field(default_factory=list)
    archivos: dict[str, Path] = field(default_factory=dict)
    resumen: dict = field(default_factory=dict)
    error: str | None = None
    temporal: Path | None = None  # carpeta del archivo subido, se borra al terminar

    def publico(self) -> dict:
        return {
            "id": self.id,
            "nombre": self.nombre,
            "estado": self.estado,
            "formatos": list(self.archivos),
            "resumen": self.resumen,
            "error": self.error,
        }


class GestorTrabajos:
    def __init__(self, carpeta_salida: Path, motor: Motor | None = None):
        self.carpeta_salida = carpeta_salida
        self.motor = motor
        self.trabajos: dict[str, Trabajo] = {}
        self._cola: queue.Queue[str] = queue.Queue()
        self._cerrojo = threading.Lock()
        threading.Thread(target=self._procesar, daemon=True, name="desgrabador-cola").start()

    def crear(self, origen: str, nombre: str, opciones: Opciones, temporal: Path | None = None) -> Trabajo:
        t = Trabajo(uuid.uuid4().hex[:12], origen, nombre, opciones, temporal=temporal)
        with self._cerrojo:
            self.trabajos[t.id] = t
        self._agregar(t, {"tipo": "estado", "estado": "en_cola", "posicion": self._cola.qsize() + 1})
        self._cola.put(t.id)
        return t

    def _agregar(self, t: Trabajo, evento: dict) -> None:
        with self._cerrojo:
            t.eventos.append(evento)

    def _procesar(self) -> None:
        while True:
            t = self.trabajos[self._cola.get()]
            t.estado = "procesando"
            self._agregar(t, {"tipo": "estado", "estado": "procesando"})
            try:
                r = desgrabar(t.origen, t.opciones, self.carpeta_salida, self.motor, lambda e, t=t: self._evento(t, e))
                t.archivos = {p.suffix.lstrip("."): p for p in r.archivos}
                t.nombre = r.nombre
                t.resumen = {
                    "idioma": r.transcripcion.idioma,
                    "duracion": round(r.transcripcion.duracion, 1),
                    "proceso": round(r.tiempos.total, 1),
                    "velocidad": round(r.velocidad, 1),
                    "segmentos": len(r.transcripcion.segmentos),
                    "carpeta": str(self.carpeta_salida),
                }
                t.estado = "listo"
                self._agregar(t, {"tipo": "fin", **t.publico()})
            except (FuenteError, AudioError) as e:
                self._fallar(t, str(e))
            except Exception as e:  # no tumbar la cola por un error inesperado
                self._fallar(t, f"Error inesperado: {e}")
            finally:
                if t.temporal:
                    shutil.rmtree(t.temporal, ignore_errors=True)

    def _fallar(self, t: Trabajo, mensaje: str) -> None:
        t.estado, t.error = "error", mensaje
        self._agregar(t, {"tipo": "error", "mensaje": mensaje})

    def _evento(self, t: Trabajo, e: Evento) -> None:
        datos = {"tipo": "progreso", "etapa": e.etapa, "progreso": round(e.progreso, 3), "mensaje": e.mensaje}
        if e.segmento:
            datos = {"tipo": "segmento", "inicio": e.segmento.inicio, "fin": e.segmento.fin, "texto": e.segmento.texto,
                     "progreso": round(e.progreso, 3)}  # fmt: skip
        self._agregar(t, datos)
