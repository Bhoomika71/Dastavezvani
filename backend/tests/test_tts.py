import asyncio

import pytest

from app import tts


def test_clean_removes_blanks_emoji_and_extra_space():
    assert tts.clean("नाम: ____________   राम 😀  कुमार") == "नाम: राम कुमार"
    assert len(tts.clean("क" * 2000)) == tts.MAX_CHARS


def test_empty_text_rejected():
    with pytest.raises(ValueError):
        asyncio.run(tts.synthesize("   "))


def test_cache_serves_repeats(monkeypatch):
    calls = []

    class FakeComm:
        def __init__(self, text, voice, rate=None):
            calls.append(text)
        async def stream(self):
            yield {"type": "audio", "data": b"abc"}
            yield {"type": "WordBoundary"}
    monkeypatch.setattr(tts, "edge_tts", type("M", (), {"Communicate": FakeComm}))
    tts._cache.clear()
    assert asyncio.run(tts.synthesize("नमस्ते")) == b"abc"
    assert asyncio.run(tts.synthesize("नमस्ते")) == b"abc"
    assert len(calls) == 1


def test_no_audio_is_an_error(monkeypatch):
    class Silent:
        def __init__(self, *a, **k): pass
        async def stream(self):
            if False:
                yield
    monkeypatch.setattr(tts, "edge_tts", type("M", (), {"Communicate": Silent}))
    tts._cache.clear()
    with pytest.raises(RuntimeError):
        asyncio.run(tts.synthesize("नमस्ते"))
