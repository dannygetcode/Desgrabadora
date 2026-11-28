"""Exportadores a texto plano, subtítulos (SRT y WebVTT) y JSON."""

from __future__ import annotations

import json
import re
from pathlib import Path

from desgrabador.modelos import Formato, Palabra, Segmento, Transcripcion

# Reglas habituales de subtitulado: dos líneas de hasta 42 caracteres y hasta 6 s en pantalla.
MAX_LINEA = 42
MAX_DURACION = 6.0
FIN_DE_FRASE = (".", "?", "!", "…")
PAUSA = (",", ";", ":")


def subtitulos(t: Transcripcion) -> list[Segmento]:
    """Corta los segmentos del modelo (a veces de 30 s) en subtítulos legibles."""
    cues: list[Segmento] = []
    for s in t.segmentos:
        palabras = list(s.palabras) or _palabras_aproximadas(s)
        actual: list[Palabra] = []
        for p in palabras:
            if actual and _no_cabe(actual, p):
                # Si la frase termina con esta palabra, se lleva también las dos anteriores
                # para no dejar una palabra sola en pantalla.
                arrastre = actual[-2:] if p.texto.endswith(FIN_DE_FRASE) and len(actual) > 4 else []
                cues.append(_cue(actual[: len(actual) - len(arrastre)]))
                actual = arrastre
            actual.append(p)
            texto = " ".join(x.texto for x in actual)
            # Cierra al final de una frase, o en una pausa si ya hay buen tamaño.
            if p.texto.endswith(FIN_DE_FRASE) or (p.texto.endswith(PAUSA) and len(texto) > MAX_LINEA):
                cues.append(_cue(actual))
                actual = []
        if actual:
            cues.append(_cue(actual))
    return cues


def _no_cabe(actual: list[Palabra], siguiente: Palabra) -> bool:
    texto = " ".join(x.texto for x in [*actual, siguiente])
    return _cortes_validos(texto) is None or siguiente.fin - actual[0].inicio > MAX_DURACION


def _cue(palabras: list[Palabra]) -> Segmento:
    return Segmento(palabras[0].inicio, palabras[-1].fin, _en_dos_lineas(" ".join(p.texto for p in palabras)))


def _cortes_validos(texto: str) -> list[int] | None:
    """Posiciones donde partir el texto en dos líneas de hasta MAX_LINEA, o None si no cabe."""
    if len(texto) <= MAX_LINEA:
        return []
    cortes = [i for i, c in enumerate(texto) if c == " " and i <= MAX_LINEA and len(texto) - i - 1 <= MAX_LINEA]
    return cortes or None


def _en_dos_lineas(texto: str) -> str:
    """Parte en dos líneas equilibradas, cortando en el espacio válido más cercano al centro."""
    cortes = _cortes_validos(texto)
    if not cortes:  # cabe en una línea (o es una sola palabra larguísima)
        return texto
    corte = min(cortes, key=lambda i: abs(i - len(texto) // 2))
    return texto[:corte] + "\n" + texto[corte + 1 :]


def _palabras_aproximadas(s: Segmento) -> list[Palabra]:
    """Sin marcas por palabra, reparte el tiempo del segmento según la longitud de cada palabra."""
    textos = s.texto.split()
    total = sum(len(x) for x in textos) or 1
    palabras, t = [], s.inicio
    for x in textos:
        dur = (s.fin - s.inicio) * len(x) / total
        palabras.append(Palabra(round(t, 2), round(t + dur, 2), x))
        t += dur
    return palabras


def marca(segundos: float, separador: str = ",") -> str:
    """Convierte segundos a HH:MM:SS,mmm (SRT) o HH:MM:SS.mmm (WebVTT)."""
    milis = round(max(segundos, 0) * 1000)
    h, resto = divmod(milis, 3_600_000)
    m, resto = divmod(resto, 60_000)
    s, ms = divmod(resto, 1000)
    return f"{h:02}:{m:02}:{s:02}{separador}{ms:03}"


def a_txt(t: Transcripcion) -> str:
    return "\n".join(s.texto for s in t.segmentos) + "\n"


def a_srt(t: Transcripcion) -> str:
    bloques = [f"{i}\n{marca(s.inicio)} --> {marca(s.fin)}\n{s.texto}\n" for i, s in enumerate(subtitulos(t), start=1)]
    return "\n".join(bloques)


def a_vtt(t: Transcripcion) -> str:
    bloques = [f"{marca(s.inicio, '.')} --> {marca(s.fin, '.')}\n{s.texto}\n" for s in subtitulos(t)]
    return "WEBVTT\n\n" + "\n".join(bloques)


def a_json(t: Transcripcion) -> str:
    return json.dumps(t.a_dict(), ensure_ascii=False, indent=2) + "\n"


CONVERSORES = {"txt": a_txt, "srt": a_srt, "vtt": a_vtt, "json": a_json}


def nombre_seguro(nombre: str) -> str:
    """Nombre de archivo válido en cualquier sistema, a partir del título del medio."""
    limpio = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', " ", nombre).strip(" .")
    return re.sub(r"\s+", " ", limpio)[:120] or "transcripcion"


def ruta_libre(carpeta: Path, base: str, extension: str) -> Path:
    """No sobrescribe: si existe, agrega (2), (3)..."""
    ruta = carpeta / f"{base}.{extension}"
    n = 2
    while ruta.exists():
        ruta = carpeta / f"{base} ({n}).{extension}"
        n += 1
    return ruta


def escribir(t: Transcripcion, carpeta: Path, base: str, formatos: tuple[Formato, ...]) -> list[Path]:
    carpeta.mkdir(parents=True, exist_ok=True)
    base = nombre_seguro(base)
    rutas = []
    for formato in formatos:
        ruta = ruta_libre(carpeta, base, formato)
        ruta.write_text(CONVERSORES[formato](t), encoding="utf-8")
        rutas.append(ruta)
    return rutas
