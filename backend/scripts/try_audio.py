"""Phase 5: transcribe a recording from your phone/laptop with the real Gemini (no server needed).

  python backend/scripts/try_audio.py my_clip.m4a
Works with wav, mp3, m4a, aac, ogg, webm, flac...
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.stdout.reconfigure(encoding="utf-8")

from app import audio, transcribe  # noqa: E402
from app.config import settings  # noqa: E402


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 1
    path = Path(sys.argv[1])
    wav = audio.to_wav16k(path.read_bytes(), path.name, max_seconds=settings.max_record_seconds)
    info = audio.analyze_wav(wav)
    print(f"converted OK: {info.seconds:.1f}s, loudness (rms) {info.rms:.0f} "
          f"(below {settings.min_rms:.0f} counts as silence)")
    t = transcribe.transcribe_wav(wav)
    print("speech_detected:", t.speech_detected, "| low_confidence:", t.low_confidence)
    print("TRANSCRIPT:", t.transcript)
    return 0


if __name__ == "__main__":
    sys.exit(main())
