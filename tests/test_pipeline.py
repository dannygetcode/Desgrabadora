import pytest

from desgrabador import audio, fuentes
from desgrabador.modelos import Opciones
from desgrabador.pipeline import desgrabar
from tests.conftest import requiere_ffmpeg


@pytest.mark.parametrize(
    "origen,esperado",
    [
        ("https://youtu.be/abc", True),
        ("http://ejemplo.com/a.mp3", True),
        ("clase.mp4", False),
        ("C:\\audios\\clase.mp3", False),
        ("ftp://servidor/a.mp3", False),
    ],
)
def test_es_enlace(origen, esperado):
    assert fuentes.es_enlace(origen) is esperado


def test_resolver_rechaza_archivos_inexistentes_y_formatos_raros(tmp_path):
    with pytest.raises(fuentes.FuenteError, match="No existe"):
        fuentes.resolver(str(tmp_path / "nada.mp3"), tmp_path)
    (tmp_path / "notas.pdf").write_text("x")
    with pytest.raises(fuentes.FuenteError, match="no soportado"):
        fuentes.resolver(str(tmp_path / "notas.pdf"), tmp_path)


@requiere_ffmpeg
def test_preparar_devuelve_mono_16k(audio_wav):
    pcm = audio.preparar(audio_wav)
    assert pcm.dtype.name == "float32"
    assert len(pcm) == pytest.approx(2 * audio.FRECUENCIA, rel=0.01)
    assert abs(pcm).max() <= 1.0


@requiere_ffmpeg
def test_preparar_falla_con_un_archivo_que_no_es_audio(tmp_path):
    falso = tmp_path / "falso.mp3"
    falso.write_bytes(b"esto no es audio")
    with pytest.raises(audio.AudioError):
        audio.preparar(falso)


@requiere_ffmpeg
def test_pipeline_completo_con_motor_falso(audio_wav, tmp_path, motor):
    eventos = []
    opciones = Opciones(formatos=("txt", "srt", "json"))
    r = desgrabar(str(audio_wav), opciones, tmp_path / "salida", motor=motor, al_evento=eventos.append)

    assert [p.suffix for p in r.archivos] == [".txt", ".srt", ".json"]
    assert (tmp_path / "salida" / "tono.txt").read_text(encoding="utf-8") == "Hola a todos.\nGracias.\n"
    assert r.transcripcion.duracion == pytest.approx(2.0, rel=0.01)
    etapas = [e.etapa for e in eventos]
    assert etapas[0] == "obtener" and etapas[-1] == "listo"
    assert sum(1 for e in eventos if e.segmento) == 2
    assert r.tiempos.total > 0


def test_necesita_palabras_solo_con_subtitulos_o_json():
    assert not Opciones(formatos=("txt",)).necesita_palabras
    assert Opciones(formatos=("txt", "vtt")).necesita_palabras
