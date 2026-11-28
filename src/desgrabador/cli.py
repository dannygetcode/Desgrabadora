"""Interfaz de línea de comandos.

desgrabador clase.mp4 entrevista.m4a -f txt srt vtt
desgrabador https://youtu.be/... -m base -i es
desgrabador web
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from desgrabador import __version__
from desgrabador.audio import AudioError
from desgrabador.fuentes import FuenteError
from desgrabador.modelos import FORMATOS, MODELOS, Opciones
from desgrabador.pipeline import Evento, desgrabar


def crear_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="desgrabador",
        description="Transcribe audio y video a texto y subtítulos. Usa `desgrabador web` para la interfaz.",
    )
    p.add_argument("origenes", nargs="+", metavar="ARCHIVO_O_ENLACE", help="uno o varios archivos o enlaces")
    p.add_argument("-m", "--modelo", choices=MODELOS, default="small", help="más grande = más preciso y lento")
    p.add_argument("-i", "--idioma", default="auto", help="código como es o en; por defecto, detección automática")
    p.add_argument("-f", "--formatos", nargs="+", choices=FORMATOS, default=["txt", "srt"])
    p.add_argument("-o", "--salida", type=Path, default=Path("transcripciones"), help="carpeta de salida")
    p.add_argument("--dispositivo", choices=["auto", "cpu", "cuda"], default="auto")
    p.add_argument("--secuencial", action="store_true", help="desactiva el modo por lotes (usa menos memoria)")
    p.add_argument("--mejorar-audio", action="store_true", help="filtra ruido antes de transcribir")
    p.add_argument("--aislar-voz", action="store_true", help="separa la voz de la música (requiere el extra voz)")
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return p


def crear_parser_web() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="desgrabador web", description="Abre la interfaz web local.")
    p.add_argument("--puerto", type=int, default=8765)
    p.add_argument("--no-abrir", action="store_true", help="no abre el navegador automáticamente")
    p.add_argument("-o", "--salida", type=Path, default=Path("transcripciones"), help="carpeta de salida")
    return p


def opciones_desde(args: argparse.Namespace) -> Opciones:
    return Opciones(
        modelo=args.modelo,
        idioma=None if args.idioma == "auto" else args.idioma,
        formatos=tuple(dict.fromkeys(args.formatos)),
        dispositivo=args.dispositivo,
        lote=1 if args.secuencial else 4,
        mejorar_audio=args.mejorar_audio,
        aislar_voz=args.aislar_voz,
    )


class Progreso:
    """Muestra la etapa y una barra que se reescribe en la misma línea."""

    def __init__(self, salida=sys.stderr):
        self.salida = salida
        self.interactiva = salida.isatty()
        self.ultima_etapa = None

    def __call__(self, e: Evento) -> None:
        if e.etapa == "transcribir" and e.segmento is not None:
            if self.interactiva:
                lleno = int(e.progreso * 30)
                self.salida.write(f"\r  [{'#' * lleno}{'.' * (30 - lleno)}] {e.progreso:4.0%}")
                self.salida.flush()
            return
        if self.interactiva and self.ultima_etapa == "transcribir":
            self.salida.write("\n")
        self.ultima_etapa = e.etapa
        print(f"- {e.mensaje}", file=self.salida)


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["web"]:
        from desgrabador.web.app import ejecutar

        args = crear_parser_web().parse_args(argv[1:])
        ejecutar(puerto=args.puerto, abrir=not args.no_abrir, carpeta_salida=args.salida)
        return 0

    args = crear_parser().parse_args(argv)
    opciones = opciones_desde(args)
    fallos = 0
    for origen in args.origenes:
        print(f"\n{origen}", file=sys.stderr)
        try:
            r = desgrabar(origen, opciones, args.salida, al_evento=Progreso())
        except (FuenteError, AudioError) as e:
            print(f"  Error: {e}", file=sys.stderr)
            fallos += 1
            continue
        t = r.tiempos
        print(
            f"  Idioma: {r.transcripcion.idioma} ({r.transcripcion.probabilidad_idioma:.0%})"
            f" | audio {r.transcripcion.duracion:.0f} s | proceso {t.total:.1f} s"
            f" (preparar {t.preparar:.1f} s, transcribir {t.transcribir:.1f} s)",
            file=sys.stderr,
        )
        for archivo in r.archivos:
            print(archivo)
    return 1 if fallos else 0


if __name__ == "__main__":
    raise SystemExit(main())
