"""Run only with the optional Kokoro environment, keeping ONNX out of FastAPI."""
from pathlib import Path
import sys


def main() -> None:
    import soundfile
    from kokoro_onnx import Kokoro

    folder = Path(__file__).resolve().parents[2] / "output" / "kokoro"
    voice, output = sys.argv[1:]
    language = {"am_michael": "en-us", "bm_george": "en-gb"}[voice]
    engine = Kokoro(str(folder / "kokoro-v1.0.int8.onnx"), str(folder / "voices-v1.0.bin"))
    samples, rate = engine.create(sys.stdin.read(), voice=voice, lang=language, speed=.95)
    soundfile.write(output, samples, rate)


if __name__ == "__main__":
    main()
