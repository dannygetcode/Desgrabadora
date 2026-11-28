import json
import time

import pytest
from fastapi.testclient import TestClient

from desgrabador.web.app import crear_app
from tests.conftest import requiere_ffmpeg


@pytest.fixture
def cliente(tmp_path, motor):
    with TestClient(crear_app(tmp_path / "salida", motor=motor)) as c:
        yield c


def _esperar(cliente, id_, limite=10):
    fin = time.time() + limite
    while time.time() < fin:
        t = next(x for x in cliente.get("/api/trabajos").json() if x["id"] == id_)
        if t["estado"] in ("listo", "error"):
            return t
        time.sleep(0.05)
    raise AssertionError("El trabajo no terminó")


def test_pagina_e_info(cliente):
    assert "Desgrabador" in cliente.get("/").text
    info = cliente.get("/api/info").json()
    assert "small" in info["modelos"] and info["formatos"] == ["txt", "srt", "vtt", "json"]


def test_rechaza_formatos_y_peticiones_vacias(cliente):
    assert cliente.post("/api/trabajos", files={"archivo": ("x.exe", b"MZ")}).status_code == 415
    assert cliente.post("/api/trabajos", data={"enlace": "no es un enlace"}).status_code == 422
    assert cliente.post("/api/trabajos", data={"enlace": "https://a.com/x", "modelo": "gigante"}).status_code == 422


@requiere_ffmpeg
def test_subir_transcribir_y_descargar(cliente, audio_wav):
    r = cliente.post(
        "/api/trabajos",
        files={"archivo": ("Clase 1.wav", audio_wav.read_bytes(), "audio/wav")},
        data={"formatos": ["txt", "vtt"], "idioma": "es"},
    )
    assert r.status_code == 201
    t = _esperar(cliente, r.json()["id"])
    assert t["estado"] == "listo" and t["formatos"] == ["txt", "vtt"]
    assert t["resumen"]["idioma"] == "es"

    eventos = [json.loads(linea[6:]) for linea in cliente.get(f"/api/trabajos/{t['id']}/eventos").text.splitlines()
               if linea.startswith("data: ")]  # fmt: skip
    assert [e["tipo"] for e in eventos][-1] == "fin"
    assert sum(e["tipo"] == "segmento" for e in eventos) == 2

    vtt = cliente.get(f"/api/trabajos/{t['id']}/archivos/vtt")
    assert vtt.status_code == 200 and vtt.text.startswith("WEBVTT")
    assert cliente.get(f"/api/trabajos/{t['id']}/archivos/json").status_code == 404


@requiere_ffmpeg
def test_un_error_no_detiene_la_cola(cliente, audio_wav):
    malo = cliente.post("/api/trabajos", files={"archivo": ("roto.mp3", b"no es audio", "audio/mpeg")}).json()
    bueno = cliente.post("/api/trabajos", files={"archivo": ("ok.wav", audio_wav.read_bytes(), "audio/wav")}).json()
    assert _esperar(cliente, malo["id"])["estado"] == "error"
    assert _esperar(cliente, bueno["id"])["estado"] == "listo"
