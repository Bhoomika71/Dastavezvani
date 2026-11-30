import io
import math
import wave

import pytest

from app import audio


def make_wav(seconds=3.0, amp=8000, rate=16000, freq=440):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        n = int(seconds * rate)
        w.writeframes(b"".join(
            int(amp * math.sin(2 * math.pi * freq * i / rate)).to_bytes(2, "little", signed=True)
            for i in range(n)))
    return buf.getvalue()


def ffmpeg_ok():
    try:
        audio.ffmpeg_path()
        return True
    except audio.AudioError:
        return False


needs_ffmpeg = pytest.mark.skipif(not ffmpeg_ok(), reason="ffmpeg not available")


def test_analyze_tone_and_silence():
    tone = audio.analyze_wav(make_wav(2.0, amp=8000))
    assert abs(tone.seconds - 2.0) < 0.01 and tone.rms > 1000
    assert audio.analyze_wav(make_wav(1.0, amp=0)).rms == 0


@needs_ffmpeg
def test_convert_resamples_to_16k_mono():
    out = audio.to_wav16k(make_wav(1.0, rate=44100), "clip.wav")
    with wave.open(io.BytesIO(out)) as w:
        assert w.getframerate() == 16000 and w.getnchannels() == 1 and w.getsampwidth() == 2


@needs_ffmpeg
def test_convert_trims_to_max_seconds():
    info = audio.analyze_wav(audio.to_wav16k(make_wav(4.0), "clip.wav", max_seconds=2))
    assert 1.9 < info.seconds < 2.1


@needs_ffmpeg
def test_garbage_bytes_raise_audio_error():
    with pytest.raises(audio.AudioError):
        audio.to_wav16k(b"this is not audio at all", "x.webm")
