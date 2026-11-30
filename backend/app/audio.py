"""Audio handling: any browser/phone format -> 16 kHz mono WAV, plus silence checks.

Gemini accepts WAV, MP3, AIFF, AAC, OGG and FLAC, but NOT the webm/opus that Chrome's
MediaRecorder produces, and phone .m4a files can fail too. So we always convert with ffmpeg.
ffmpeg comes from the `imageio-ffmpeg` pip package if it is not installed on the system.
"""
import array
import io
import math
import re
import shutil
import subprocess
import sys
import tempfile
import wave
from dataclasses import dataclass
from pathlib import Path
from typing import Optional


class AudioError(Exception):
    """The audio could not be decoded."""


def ffmpeg_path() -> str:
    found = shutil.which("ffmpeg")
    if found:
        return found
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception as e:  # noqa: BLE001
        raise AudioError("ffmpeg not found. Run: pip install imageio-ffmpeg") from e


def to_wav16k(data: bytes, filename: str = "", max_seconds: Optional[float] = None) -> bytes:
    """Convert any audio bytes to 16 kHz, mono, 16-bit WAV (trimmed to max_seconds)."""
    suffix = re.sub(r"[^a-zA-Z0-9.]", "", Path(filename).suffix)[:8] or ".bin"
    with tempfile.TemporaryDirectory() as d:
        src, dst = Path(d) / f"in{suffix}", Path(d) / "out.wav"
        src.write_bytes(data)
        cmd = [ffmpeg_path(), "-hide_banner", "-loglevel", "error", "-y", "-i", str(src),
               "-ac", "1", "-ar", "16000", "-sample_fmt", "s16"]
        if max_seconds:
            cmd += ["-t", str(max_seconds)]
        cmd.append(str(dst))
        try:
            result = subprocess.run(cmd, capture_output=True, timeout=60)
        except subprocess.TimeoutExpired as e:
            raise AudioError("ffmpeg timed out") from e
        if result.returncode != 0 or not dst.exists():
            raise AudioError(result.stderr.decode(errors="ignore")[-300:] or "could not decode audio")
        return dst.read_bytes()


@dataclass
class AudioInfo:
    seconds: float
    rms: float          # loudness on the 16-bit scale; near 0 means silence


def analyze_wav(wav_bytes: bytes) -> AudioInfo:
    with wave.open(io.BytesIO(wav_bytes)) as w:
        frames, rate, width = w.getnframes(), w.getframerate(), w.getsampwidth()
        raw = w.readframes(frames)
    if width != 2 or rate == 0:
        raise AudioError("expected 16-bit WAV")
    samples = array.array("h")
    samples.frombytes(raw)
    if sys.byteorder == "big":
        samples.byteswap()
    sampled = samples[::8] or samples          # every 8th sample is plenty for loudness
    rms = math.sqrt(sum(x * x for x in sampled) / len(sampled)) if len(sampled) else 0.0
    return AudioInfo(seconds=frames / rate, rms=rms)
