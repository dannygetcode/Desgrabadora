"""Servidor de la interfaz web local (FastAPI)."""

from __future__ import annotations

import asyncio
import json
import shutil
import tempfile
import threading
import webbrowser
from importlib.resources import files
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from desgrabador import __version__
from desgrabador.exportar import nombre_seguro
from desgrabador.fuentes import EXTENSIONES, es_enlace
from desgrabador.modelos import FORMATOS, MODELOS, Opciones
from desgrabador.pipeline import Motor
from desgrabador.web.trabajos import GestorTrabajos

ESTATICOS = files("desgrabador.web") / "static"
MAX_SUBIDA = 4 * 1024**3  # 4 GB


def crear_app(carpeta_salida: Path = Path("transcripciones"), motor: Motor | None = None) -> FastAPI:
    app = FastAPI(title="Desgrabador", version=__version__, docs_url="/api/docs")
    gestor = GestorTrabajos(carpeta_salida, motor)
    app.state.gestor = gestor
    app.mount("/static", StaticFiles(directory=str(ESTATICOS)), name="static")

    @app.get("/", response_class=HTMLResponse)
    def inicio():
        return (ESTATICOS / "index.html").read_text(encoding="utf-8")

    @app.get("/api/info")
    def info():
        return {
            "version": __version__,
            "modelos": list(MODELOS),
            "formatos": list(FORMATOS),
            "ffmpeg": shutil.which("ffmpeg") is not None,
            "carpeta": str(carpeta_salida),
        }

    @app.post("/api/trabajos", status_code=201)
    def crear(
        archivo: Annotated[UploadFile | None, File()] = None,
        enlace: Annotated[str, Form()] = "",
        modelo: Annotated[str, Form()] = "small",
        idioma: Annotated[str, Form()] = "auto",
        formatos: Annotated[list[str] | None, Form()] = None,
        mejorar: Annotated[bool, Form()] = False,
    ):
        if modelo not in MODELOS:
            raise HTTPException(422, "Modelo no válido")
        elegidos = tuple(f for f in (formatos or ["txt", "srt"]) if f in FORMATOS) or ("txt",)
        opciones = Opciones(modelo=modelo, idioma=None if idioma == "auto" else idioma, formatos=elegidos,
                            mejorar_audio=mejorar)  # fmt: skip

        if archivo and archivo.filename:
            nombre = Path(archivo.filename).name
            if Path(nombre).suffix.lower() not in EXTENSIONES:
                raise HTTPException(415, "Formato no soportado")
            temporal = Path(tempfile.mkdtemp(prefix="desgrabador-subida-"))
            destino = temporal / nombre_seguro(Path(nombre).stem)
            destino = destino.with_suffix(Path(nombre).suffix.lower())
            try:
                _guardar(archivo, destino)
            except HTTPException:
                shutil.rmtree(temporal, ignore_errors=True)
                raise
            t = gestor.crear(str(destino), Path(nombre).stem, opciones, temporal)
        elif es_enlace(enlace):
            t = gestor.crear(enlace.strip(), enlace.strip(), opciones)
        else:
            raise HTTPException(422, "Sube un archivo o pega un enlace válido")
        return t.publico()

    @app.get("/api/trabajos")
    def listar():
        return [t.publico() for t in reversed(list(gestor.trabajos.values()))]

    @app.get("/api/trabajos/{id_}/eventos")
    async def eventos(id_: str):
        t = _buscar(gestor, id_)

        async def flujo():
            enviados = 0
            while True:
                nuevos = t.eventos[enviados:]
                for e in nuevos:
                    yield f"data: {json.dumps(e, ensure_ascii=False)}\n\n"
                enviados += len(nuevos)
                if t.estado in ("listo", "error") and enviados >= len(t.eventos):
                    return
                await asyncio.sleep(0.25)

        return StreamingResponse(flujo(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})

    @app.get("/api/trabajos/{id_}/archivos/{formato}")
    def descargar(id_: str, formato: str):
        t = _buscar(gestor, id_)
        ruta = t.archivos.get(formato)
        if ruta is None or not ruta.exists():
            raise HTTPException(404, "Ese archivo no existe para este trabajo")
        return FileResponse(ruta, filename=ruta.name)

    return app


def _buscar(gestor: GestorTrabajos, id_: str):
    t = gestor.trabajos.get(id_)
    if t is None:
        raise HTTPException(404, "Trabajo no encontrado")
    return t


def _guardar(archivo: UploadFile, destino: Path) -> None:
    total = 0
    with destino.open("wb") as salida:
        while bloque := archivo.file.read(1024 * 1024):
            total += len(bloque)
            if total > MAX_SUBIDA:
                raise HTTPException(413, "El archivo supera los 4 GB")
            salida.write(bloque)


def ejecutar(puerto: int = 8765, abrir: bool = True, carpeta_salida: Path = Path("transcripciones")) -> None:
    import uvicorn

    url = f"http://127.0.0.1:{puerto}"
    print(f"Desgrabador {__version__} en {url}  (Ctrl+C para salir)")
    if abrir:
        threading.Timer(1.0, webbrowser.open, args=(url,)).start()
    # Solo escucha en la máquina local: no expone tus archivos a la red.
    uvicorn.run(crear_app(carpeta_salida), host="127.0.0.1", port=puerto, log_level="warning")
