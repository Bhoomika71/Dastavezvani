"""Phase 2 live check: run the real Gemini extraction on sample transcripts.

  python backend/scripts/try_extraction.py              # 5 built-in samples
  python backend/scripts/try_extraction.py "your own text here"
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.stdout.reconfigure(encoding="utf-8")  # Windows consoles: allow Hindi text

from app.extraction import extract_story  # noqa: E402

SAMPLES = [
    "Maine online phone mangaya tha 15 October ko, 14999 ka, kharab nikla, company refund nahi de rahi.",
    "Maine kurti wapas ki saat din ho gaye, 1200 rupaye abhi tak wapas nahi aaye.",
    "Mera 599 ka recharge kat gaya par plan chalu nahi hua. Airtel wale sun nahi rahe.",
    "Health insurance claim chalis hazaar ka bina karan reject kar diya. UPI se premium bhara tha.",
    "Mere ghar mein chori ho gayi, mujhe FIR likhwani hai.",
]


def show(text: str) -> None:
    print("\nTRANSCRIPT:", text)
    r = extract_story(text)
    print(f"  (model: {r.model_used}, out_of_scope: {r.out_of_scope})")
    for k, v in r.data.items():
        print(f"  {'+' if v not in (None, '') else '-'} {k}: {v}")


if __name__ == "__main__":
    for t in (sys.argv[1:] or SAMPLES):
        show(t)
