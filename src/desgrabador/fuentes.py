"""Obtiene el archivo a transcribir: una ruta local o la pista de audio de un enlace."""

from __future__ import annotations

from pathlib import Path
from urllib.parse import urlparse

EXTENSIONES = {
    ".wav",
    ".mp3",
    ".m4a",
    ".aac",
    ".flac",
    ".ogg",
    ".opus",
    ".wma",
    ".mp4",
    ".mkv",
    ".mov",
    ".avi",
    ".webm",
    ".m4v",
}


class FuenteError(ValueError):
    """La fuente no existe, no es soportada o no se pudo descargar."""


def es_enlace(origen: str) -> bool:
    partes = urlparse(origen.strip())
    return partes.scheme in {"http", "https"} and bool(partes.netloc)


def resolver(origen: str, carpeta_temporal: Path) -> tuple[Path, str]:
    """Devuelve (ruta local del medio, nombre base para los archivos de salida)."""
    if es_enlace(origen):
        return _descargar(origen.strip(), carpeta_temporal)

    ruta = Path(origen).expanduser()
    if not ruta.is_file():
        raise FuenteError(f"No existe el archivo: {ruta}")
    if ruta.suffix.lower() not in EXTENSIONES:
        raise FuenteError(f"Formato no soportado: {ruta.suffix or 'sin extensión'}")
    return ruta, ruta.stem


def _descargar(url: str, carpeta: Path) -> tuple[Path, str]:
    """Descarga solo la mejor pista de audio, sin convertir: FFmpeg la decodifica después."""
    from yt_dlp import YoutubeDL
    from yt_dlp.utils import DownloadError

    opciones = {
        "format": "bestaudio/best",
        "outtmpl": str(carpeta / "%(id)s.%(ext)s"),
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
    }
    try:
        with YoutubeDL(opciones) as ydl:
            info = ydl.extract_info(url, download=True)
            ruta = Path(ydl.prepare_filename(info))
    except DownloadError as e:
        raise FuenteError(f"No se pudo descargar el enlace: {e}") from e
    return ruta, info.get("title") or info.get("id") or "enlace"
