"""Gemini wrapper: retries with backoff, then falls back to the next model.

Every LLM/audio call in the app should go through here, so free-tier
503 (overloaded) and 429 (rate limit) errors are handled in one place.
"""
import logging
import time

from google import genai

from .config import settings

log = logging.getLogger("dastavezvani.llm")
_client = None
stats = {"calls": 0}   # counts API attempts, shown in the terminal chat
_RETRYABLE = ("503", "429", "UNAVAILABLE", "RESOURCE_EXHAUSTED", "overloaded")


class KeyNotSet(RuntimeError):
    """GEMINI_API_KEY is missing. The app still starts; voice/AI features show a message."""


def client() -> genai.Client:
    global _client
    if _client is None:
        if not settings.gemini_api_key:
            raise KeyNotSet("GEMINI_API_KEY is not set")
        _client = genai.Client(api_key=settings.gemini_api_key)
    return _client


def generate(contents, config=None, retries_per_model: int = 1):
    """Return (response, model_used). Raises the last error if all models fail.

    Note: do not pass temperature/top_p/top_k, newer Gemini models reject them.
    """
    if not settings.gemini_api_key:
        raise KeyNotSet("GEMINI_API_KEY is not set")
    last_error = None
    for model in settings.gemini_models:
        for attempt in range(retries_per_model):
            try:
                stats["calls"] += 1
                t0 = time.time()
                resp = client().models.generate_content(
                    model=model, contents=contents, config=config
                )
                log.info("gemini %s ok in %.1fs", model, time.time() - t0)
                return resp, model
            except Exception as e:  # noqa: BLE001
                last_error = e
                if not any(tag in str(e) for tag in _RETRYABLE):
                    raise  # real error (bad key, bad request): do not retry
                log.warning("gemini %s failed (%s), trying next", model, str(e)[:80])
                if attempt + 1 < retries_per_model:
                    time.sleep(2 ** attempt)   # only wait if we will retry the same model
        # this model is still failing, move on to the next one
    raise last_error
