import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest

from desgrabador.modelos import Opciones, Palabra, Segmento, Transcripcion


class MotorFalso:
    """Devuelve una transcripción fija sin cargar Whisper."""

    def __init__(self):
        self.llamadas = []

    def transcribir(self, audio: np.ndarray, opciones: Opciones, al_avanzar=None) -> Transcripcion:
        self.llamadas.append((len(audio), opciones))
        segmentos = [
            Segmento(
                0.0,
                1.5,
                "Hola a todos.",
                (Palabra(0.0, 0.5, "Hola"), Palabra(0.5, 0.9, "a"), Palabra(0.9, 1.5, "todos.")),
            ),
            Segmento(1.6, 2.0, "Gracias.", (Palabra(1.6, 2.0, "Gracias."),)),
        ]
        for s in segmentos:
            if al_avanzar:
                al_avanzar(s)
        return Transcripcion(segmentos, "es", 0.98, len(audio) / 16000)


@pytest.fixture
def motor():
    return MotorFalso()


requiere_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="FFmpeg no está instalado")


@pytest.fixture
def audio_wav(tmp_path: Path) -> Path:
    """Dos segundos de tono generados con FFmpeg."""
    ruta = tmp_path / "tono.wav"
    subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-loglevel",
            "error",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440:duration=2",
            "-ac",
            "2",
            "-ar",
            "44100",
            str(ruta),
        ],
        check=True,
    )
    return ruta
