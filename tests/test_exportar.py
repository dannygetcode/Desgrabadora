import json

import pytest

from desgrabador import exportar
from desgrabador.modelos import Palabra, Segmento, Transcripcion


def _t(*segmentos):
    return Transcripcion(list(segmentos), "es", 0.99, 10.0)


@pytest.mark.parametrize(
    "segundos,esperado",
    [(0, "00:00:00,000"), (1.2345, "00:00:01,234"), (61.5, "00:01:01,500"), (3725.009, "01:02:05,009")],
)
def test_marca_srt(segundos, esperado):
    assert exportar.marca(segundos) == esperado


def test_marca_redondea_sin_pasar_de_999_ms():
    assert exportar.marca(59.9996) == "00:01:00,000"
    assert exportar.marca(2.5, ".") == "00:00:02.500"


def test_srt_y_vtt_tienen_formato_valido():
    t = _t(Segmento(0, 1.5, "Hola.", (Palabra(0, 1.5, "Hola."),)))
    assert exportar.a_srt(t) == "1\n00:00:00,000 --> 00:00:01,500\nHola.\n"
    assert exportar.a_vtt(t) == "WEBVTT\n\n00:00:00.000 --> 00:00:01.500\nHola.\n"


def test_json_incluye_idioma_y_segmentos():
    datos = json.loads(exportar.a_json(_t(Segmento(0, 1, "Hola"))))
    assert datos["idioma"] == "es" and datos["texto"] == "Hola" and datos["segmentos"][0]["fin"] == 1


def _palabras(texto, inicio=0.0, paso=0.3):
    return tuple(
        Palabra(round(inicio + i * paso, 2), round(inicio + (i + 1) * paso, 2), w) for i, w in enumerate(texto.split())
    )


def test_subtitulos_respetan_lineas_duracion_y_sin_huerfanas():
    texto = (
        "Buenas tardes a todos y bienvenidos a esta sesión del curso de herramientas digitales. "
        "Hoy vamos a hablar de cómo transcribir automáticamente una clase, una entrevista o una reunión "
        "con marcas de tiempo exactas para cada frase y subtítulos legibles."
    )
    palabras = _palabras(texto)
    cues = exportar.subtitulos(_t(Segmento(palabras[0].inicio, palabras[-1].fin, texto, palabras)))
    assert len(cues) > 2
    for c in cues:
        lineas = c.texto.split("\n")
        assert len(lineas) <= 2 and all(len(x) <= exportar.MAX_LINEA for x in lineas)
        assert c.fin - c.inicio <= exportar.MAX_DURACION
        assert len(c.texto.split()) > 1
    assert " ".join(c.texto.replace("\n", " ") for c in cues) == texto


def test_subtitulos_sin_marcas_por_palabra_reparten_el_tiempo():
    cues = exportar.subtitulos(_t(Segmento(10.0, 12.0, "Uno dos tres.")))
    assert cues[0].inicio == 10.0 and cues[-1].fin == pytest.approx(12.0, abs=0.02)


def test_escribir_no_sobrescribe_y_limpia_el_nombre(tmp_path):
    t = _t(Segmento(0, 1, "Hola"))
    primero = exportar.escribir(t, tmp_path, 'Clase: "1/3"?', ("txt",))
    segundo = exportar.escribir(t, tmp_path, 'Clase: "1/3"?', ("txt",))
    assert primero[0].name == "Clase 1 3.txt"
    assert segundo[0].name == "Clase 1 3 (2).txt"
