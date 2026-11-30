"""Central settings. Everything else imports from here."""
import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")

_DEFAULT_MODELS = "gemini-3.6-flash,gemini-3.8-flash,gemini-3.5-flash-lite"


@dataclass(frozen=True)
class Settings:
    gemini_api_key: str = os.getenv("GEMINI_API_KEY", "")
    gemini_models: tuple = tuple(
        m.strip() for m in os.getenv("GEMINI_MODELS", _DEFAULT_MODELS).split(",") if m.strip()
    )
    kb_path: Path = ROOT / "data" / "legal_kb.json"
    kb_top_k: int = 3               # max provisions shown
    kb_min_score: float = 1.0       # below this, we say "Pakki jankari nahi mili"
    max_upload_bytes: int = 10 * 1024 * 1024
    min_story_seconds: float = 2.0   # first story shorter than this = "Awaaz saaf nahi aayi"
    min_answer_seconds: float = 0.5  # short answers like "haan" are fine
    min_rms: float = 80.0            # quieter than this = silence (16-bit scale, max 32768)
    max_sessions: int = 500
    max_followups: int = 4          # max spoken follow-up questions
    max_record_seconds: int = 90    # recording cap


settings = Settings()
