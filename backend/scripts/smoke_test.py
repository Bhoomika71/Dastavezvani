"""Phase 1 check: does my Gemini key work?

Run from the project root:
  python backend/scripts/smoke_test.py          # test Gemini (with retry + fallback)
  python backend/scripts/smoke_test.py --list   # list models your key can use
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import llm  # noqa: E402
from app.config import settings  # noqa: E402


def main() -> int:
    if not settings.gemini_api_key:
        print("FAIL: GEMINI_API_KEY missing in .env")
        return 1

    if "--list" in sys.argv:
        for m in llm.client().models.list():
            print(m.name, getattr(m, "supported_actions", ""))
        return 0

    print("Models to try, in order:", ", ".join(settings.gemini_models))
    try:
        resp, model = llm.generate("Reply with one short Hindi greeting.")
        print(f"OK Gemini ({model}):", resp.text.strip())
        return 0
    except Exception as e:  # noqa: BLE001
        print("FAIL: all models failed. Last error:", e)
        print("If it says 503/429, wait a minute and retry. Otherwise run with --list.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
