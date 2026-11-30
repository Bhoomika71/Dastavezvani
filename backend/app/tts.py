"""Natural Hindi voice from the server, so the app speaks on any browser or device.

Uses the `edge-tts` package (Microsoft Edge's online neural voices; no API key). It needs internet
access. If it is not installed or the service is unreachable, the endpoint returns 503 and the
frontend falls back to the browser's own speech synthesis.
"""
import asyncio
import re
from collections import OrderedDict

try:
    import edge_tts
except ImportError:  # pragma: no cover
    edge_tts = None

VOICE = "hi-IN-SwaraNeural"
MAX_CHARS = 600
_cache: "OrderedDict[str, bytes]" = OrderedDict()
_CACHE_MAX = 200


def available() -> bool:
    return edge_tts is not None


def clean(text: str) -> str:
    text = re.sub(r"_{2,}", " ", text)          # blanks in the draft
    text = re.sub(r"[\U00010000-\U0010ffff]", "", text)   # emoji
    return re.sub(r"\s+", " ", text).strip()[:MAX_CHARS]


async def synthesize(text: str) -> bytes:
    """Return MP3 bytes. Repeated lines (questions, greeting) are served from a small cache."""
    text = clean(text)
    if not text:
        raise ValueError("empty text")
    if not available():
        raise RuntimeError("edge-tts is not installed")
    if text in _cache:
        _cache.move_to_end(text)
        return _cache[text]

    async def run() -> bytes:
        parts = []
        async for chunk in edge_tts.Communicate(text, VOICE, rate="-4%").stream():
            if chunk["type"] == "audio":
                parts.append(chunk["data"])
        return b"".join(parts)

    data = await asyncio.wait_for(run(), timeout=12)
    if not data:
        raise RuntimeError("no audio returned")
    _cache[text] = data
    if len(_cache) > _CACHE_MAX:
        _cache.popitem(last=False)
    return data
