"""Where to file. Facts below come from official portals; re-verify before the demo:
  NCH:       https://consumerhelpline.gov.in   (toll-free 1915, WhatsApp/SMS 8800001915)
  e-Jagriti: https://e-jagriti.gov.in          (e-Daakhil was merged into it)
"""
from typing import Optional

# Pecuniary limits (rupees). TODO: verify against the current Consumer Commission jurisdiction rules.
DISTRICT_MAX = 50_00_000
STATE_MAX = 2_00_00_000


def commission_level(amount: Optional[float]) -> Optional[str]:
    if amount is None:
        return None
    if amount <= DISTRICT_MAX:
        return "district"
    return "state" if amount <= STATE_MAX else "national"


_LEVEL_HI = {"district": "जिला उपभोक्ता आयोग", "state": "राज्य उपभोक्ता आयोग",
             "national": "राष्ट्रीय उपभोक्ता आयोग"}


def recommend_channels(data: dict) -> list:
    """Ordered list: try the helpline first (pre-litigation), then the Consumer Commission."""
    level = commission_level(data.get("amount_paid"))
    commission = _LEVEL_HI.get(level, "उपभोक्ता आयोग")
    return [
        {"key": "nch", "name": "National Consumer Helpline (1915)",
         "name_hi": "राष्ट्रीय उपभोक्ता हेल्पलाइन (1915)",
         "why_hi": "पहला कदम: मुफ़्त टोल-फ़्री 1915 (सुबह 8 से रात 8), या WhatsApp/SMS 8800001915। "
                   "यह मुकदमे से पहले शिकायत सुलझाने का रास्ता है।",
         "url": "https://consumerhelpline.gov.in", "phone": "1915"},
        {"key": "e_jagriti", "name": "e-Jagriti (Consumer Commission)",
         "name_hi": "ई-जागृति पोर्टल",
         "why_hi": f"अगर हल न निकले: e-jagriti.gov.in पर {commission} में ऑनलाइन शिकायत दर्ज करें "
                   "और फ़ीस ऑनलाइन भरें।",
         "url": "https://e-jagriti.gov.in", "phone": ""},
    ]
