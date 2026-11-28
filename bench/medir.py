"""Compara motores de transcripción en velocidad y precisión (WER).

Uso (desde la raíz del repositorio, después de generar los audios):

    uv run python bench/medir.py --motor lotes --modelo small
    uv run --with openai-whisper python bench/medir.py --motor openai --modelo small

Motores:
    openai      openai-whisper sobre PyTorch (el motor de la versión 1)
    secuencial  faster-whisper int8, un trozo a la vez
    lotes       faster-whisper int8 en modo por lotes (el de la versión 2)

La referencia es el texto leído tres veces. El WER se calcula sin mayúsculas ni signos.
"""

from __future__ import annotations

import argparse
import json
import re
import time
import unicodedata
import wave
from pathlib import Path

import jiwer
import numpy as np

AQUI = Path(__file__).parent


def normalizar(texto: str) -> str:
    texto = unicodedata.normalize("NFC", texto.lower())
    texto = re.sub(r"[^\w\s]", " ", texto)
    return re.sub(r"\s+", " ", texto).strip()


def leer_wav(ruta: Path) -> np.ndarray:
    with wave.open(str(ruta)) as w:
        return np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768


def transcribir(motor: str, modelo: str, pcm: np.ndarray) -> tuple[str, float, float]:
    t0 = time.perf_counter()
    if motor == "openai":
        import whisper

        m = whisper.load_model(modelo, device="cpu")
        t1 = time.perf_counter()
        texto = m.transcribe(pcm, language="es", temperature=[0.0], fp16=False)["text"]
    else:
        from faster_whisper import BatchedInferencePipeline, WhisperModel

        m = WhisperModel(modelo, device="cpu", compute_type="int8")
        t1 = time.perf_counter()
        if motor == "lotes":
            segs, _ = BatchedInferencePipeline(model=m).transcribe(pcm, language="es", beam_size=1, batch_size=4)
        else:
            segs, _ = m.transcribe(pcm, language="es", beam_size=1, vad_filter=True)
        texto = " ".join(s.text for s in segs)
    return texto, t1 - t0, time.perf_counter() - t1


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--motor", choices=["openai", "secuencial", "lotes"], required=True)
    p.add_argument("--modelo", default="small")
    p.add_argument("--audios", nargs="+", default=["limpio", "ruido", "pausas"])
    args = p.parse_args()

    referencia = normalizar(" ".join([(AQUI / "referencia.txt").read_text(encoding="utf-8")] * 3))
    for nombre in args.audios:
        pcm = leer_wav(AQUI / "audios" / f"{nombre}.wav")
        texto, carga, proceso = transcribir(args.motor, args.modelo, pcm)
        print(json.dumps({
            "audio": nombre,
            "duracion_s": round(len(pcm) / 16000, 1),
            "motor": args.motor,
            "modelo": args.modelo,
            "carga_s": round(carga, 1),
            "transcripcion_s": round(proceso, 1),
            "wer": round(jiwer.wer(referencia, normalizar(texto)), 4),
        }, ensure_ascii=False))  # fmt: skip


if __name__ == "__main__":
    main()
