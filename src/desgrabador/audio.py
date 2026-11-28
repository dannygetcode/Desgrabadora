"""Preparación del audio con FFmpeg en una sola pasada.

Decodifica cualquier formato, lo pasa a mono a 16 kHz (lo que espera Whisper), y,
si se pide, limpia el ruido. El resultado va directo a memoria como
float32, sin archivos intermedios.
"""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path

import numpy as np

FRECUENCIA = 16_000
# No se normaliza el volumen por defecto: Whisper ya normaliza su espectrograma y, medido
# con bench/, loudnorm costaba 5 a 7 s por cada 5 minutos sin mejorar el WER.
FILTRO_MEJORAR = "highpass=f=80,lowpass=f=8000,afftdn=nf=-25,dynaudnorm"


class AudioError(RuntimeError):
    pass


def verificar_ffmpeg() -> str:
    ruta = shutil.which("ffmpeg")
    if not ruta:
        raise AudioError("No se encontró FFmpeg. Instálalo y agrégalo al PATH: https://ffmpeg.org/download.html")
    return ruta


def preparar(ruta: Path, mejorar: bool = False) -> np.ndarray:
    """Devuelve el audio como arreglo float32 mono a 16 kHz."""
    comando = [
        verificar_ffmpeg(),
        "-nostdin",
        "-hide_banner",
        "-loglevel",
        "error",
        "-i",
        str(ruta),
        "-vn",
        *(["-af", FILTRO_MEJORAR] if mejorar else []),
        "-ac",
        "1",
        "-ar",
        str(FRECUENCIA),
        "-f",
        "s16le",
        "-",
    ]
    proceso = subprocess.run(comando, capture_output=True)
    if proceso.returncode != 0:
        detalle = proceso.stderr.decode("utf-8", "replace").strip().splitlines()
        raise AudioError(f"FFmpeg no pudo leer el archivo: {detalle[-1] if detalle else 'error desconocido'}")
    pcm = np.frombuffer(proceso.stdout, dtype=np.int16)
    if pcm.size == 0:
        raise AudioError("El archivo no tiene pista de audio.")
    return pcm.astype(np.float32) / 32768.0


def aislar_voz(ruta: Path) -> Path:
    """Separa la voz de la música con Demucs (extra opcional `desgrabador[voz]`)."""
    if not shutil.which("demucs"):
        raise AudioError("Para aislar la voz instala el extra: pip install 'desgrabador[voz]'")
    salida = Path(tempfile.mkdtemp(prefix="desgrabador-demucs-"))
    subprocess.run(
        ["demucs", "--two-stems", "vocals", "-n", "htdemucs", "-o", str(salida), str(ruta)],
        check=True,
        capture_output=True,
    )
    voces = next(salida.rglob("vocals.wav"), None)
    if voces is None:
        raise AudioError("Demucs no generó la pista de voz.")
    return voces
