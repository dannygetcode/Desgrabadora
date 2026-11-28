from desgrabador import cli


def test_opciones_por_defecto():
    o = cli.opciones_desde(cli.crear_parser().parse_args(["clase.mp4"]))
    assert o.modelo == "small" and o.idioma is None and o.formatos == ("txt", "srt") and o.lote == 4


def test_opciones_personalizadas():
    args = cli.crear_parser().parse_args(
        ["a.mp3", "b.mp3", "-m", "base", "-i", "es", "-f", "vtt", "vtt", "json", "--secuencial", "--mejorar-audio"]
    )
    o = cli.opciones_desde(args)
    assert args.origenes == ["a.mp3", "b.mp3"]
    assert (o.modelo, o.idioma, o.formatos, o.lote, o.mejorar_audio) == ("base", "es", ("vtt", "json"), 1, True)


def test_un_archivo_inexistente_devuelve_error(tmp_path, capsys):
    assert cli.main([str(tmp_path / "no-existe.mp3"), "-o", str(tmp_path)]) == 1
    assert "No existe el archivo" in capsys.readouterr().err
