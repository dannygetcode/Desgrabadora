"""Tipos de datos que comparten todas las capas."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Literal

Formato = Literal["txt", "srt", "vtt", "json"]
FORMATOS: tuple[Formato, ...] = ("txt", "srt", "vtt", "json")
MODELOS = ("tiny", "base", "small", "medium", "large-v3", "large-v3-turbo")


@dataclass(frozen=True)
class Palabra:
    inicio: float
    fin: float
    texto: str


@dataclass(frozen=True)
class Segmento:
    inicio: float  # segundos
    fin: float
    texto: str
    palabras: tuple[Palabra, ...] = ()


@dataclass
class Transcripcion:
    segmentos: list[Segmento]
    idioma: str
    probabilidad_idioma: float
    duracion: float  # duración del audio, en segundos

    @property
    def texto(self) -> str:
        return " ".join(s.texto for s in self.segmentos).strip()

    def a_dict(self) -> dict:
        return {
            "idioma": self.idioma,
            "probabilidad_idioma": round(self.probabilidad_idioma, 3),
            "duracion": round(self.duracion, 2),
            "texto": self.texto,
            "segmentos": [asdict(s) for s in self.segmentos],
        }


@dataclass(frozen=True)
class Opciones:
    modelo: str = "small"
    idioma: str | None = None  # None = detección automática
    formatos: tuple[Formato, ...] = ("txt", "srt")
    dispositivo: Literal["auto", "cpu", "cuda"] = "auto"
    lote: int = 4  # 1 = secuencial; >1 = modo por lotes (más rápido en CPU)
    mejorar_audio: bool = False
    aislar_voz: bool = False

    @property
    def necesita_palabras(self) -> bool:
        """Las marcas por palabra cuestan ~13 % más; solo se piden si hay subtítulos o JSON."""
        return any(f in ("srt", "vtt", "json") for f in self.formatos)


@dataclass
class Tiempos:
    """Segundos que tomó cada etapa."""

    obtener: float = 0.0
    preparar: float = 0.0
    transcribir: float = 0.0
    exportar: float = 0.0

    @property
    def total(self) -> float:
        return self.obtener + self.preparar + self.transcribir + self.exportar
