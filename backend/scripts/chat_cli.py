"""Phase 3: talk to the agent in the terminal (typed input, real Gemini).

  python backend/scripts/chat_cli.py
Type your story first (e.g. the Hinglish sentence), then answer the questions. 'quit' exits.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.stdout.reconfigure(encoding="utf-8")

from app import knowledge, llm  # noqa: E402
from app.agent import new_state, run_turn  # noqa: E402
from app.config import settings  # noqa: E402
from app.forms.consumer_complaint import FORM  # noqa: E402


def checklist(state) -> str:
    return "  ".join(
        f"{'✓' if state['data'].get(f.name) not in (None, '') else '·'}{f.name}"
        for f in FORM.fields
    )


def main():
    state = new_state()
    print("BOT:", state["reply"])
    while True:
        text = input("\nYOU: ").strip()
        if text.lower() in ("quit", "exit"):
            break
        if not text:
            continue
        state = run_turn(state, text)
        print("\nBOT:", state["reply"])
        print(f"  [step={state['step']} asked={len(state['asked'])}/{settings.max_followups} "
              f"skipped={state['skipped']} llm_calls={llm.stats['calls']}]")
        print("  ", checklist(state))
        if state["step"] in ("done", "done_out_of_scope"):
            if state["step"] == "done":
                print("\n--- law (from knowledge base) ---")
                for h in state["law"] or []:
                    print(f"  {knowledge.cite(h)}")
                if not state["law"]:
                    print("  Pakki jankari nahi mili. (KB empty or no match)")
                print("--- channels ---")
                for c in state["channels"]:
                    print(f"  {c['name']}: {c['url']}")
            print("\n--- final data ---")
            for k, v in state["data"].items():
                print(f"  {k}: {v}")
            break


if __name__ == "__main__":
    main()
