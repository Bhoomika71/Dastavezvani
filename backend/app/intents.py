"""Yes/No detection for the confirmation step. Keywords only, no LLM call (saves free quota)."""
import re

_YES_ROMAN = {"haan", "han", "ha", "haa", "yes", "yeah", "sahi", "theek", "thik", "correct", "ok", "okay"}
_NO_ROMAN = {"nahi", "nahin", "nhi", "no", "galat", "wrong"}
_YES_DEV = ("हाँ", "हां", "सही", "ठीक")
_NO_DEV = ("नहीं", "नही", "गलत", "ग़लत")


def confirm_intent(text: str) -> str:
    """Return 'yes', 'no' or 'unclear'. 'No' wins: 'haan, par amount galat hai' is a no."""
    t = text.lower()
    tokens = set(re.findall(r"[a-z']+", t))   # Roman words
    if tokens & _NO_ROMAN or any(w in t for w in _NO_DEV):
        return "no"
    if tokens & _YES_ROMAN or any(w in t for w in _YES_DEV):
        return "yes"
    return "unclear"
