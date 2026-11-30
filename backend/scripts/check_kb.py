"""Check the legal knowledge base and try searches.

  python backend/scripts/check_kb.py
  python backend/scripts/check_kb.py "phone defective refund not given"
  python backend/scripts/check_kb.py --type defective_product "phone defective refund not given"
  python backend/scripts/check_kb.py --debug --type defective_product "phone defective refund not given"

--type  builds the query the same way the app does (adds helper words for that grievance type)
--debug shows the score of EVERY entry, even below the cutoff, so you can see why a search missed
Types: defective_product, refund_not_received, deficient_service, billing_overcharge, insurance_claim
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.stdout.reconfigure(encoding="utf-8")

from app import knowledge  # noqa: E402
from app.config import settings  # noqa: E402


def show_debug(kb, query: str) -> None:
    tokens = knowledge.tokenize(query)
    print(f"  tokens: {tokens}")
    scores = kb.bm25.get_scores(tokens)
    for i in sorted(range(len(scores)), key=lambda i: scores[i], reverse=True):
        e = kb.entries[i]
        mark = "PASS" if scores[i] >= settings.kb_min_score else "    "
        print(f"  {mark} {scores[i]:6.2f}  {e.get('section', ''):7} {e.get('title', '')}")
    print(f"  (cutoff = {settings.kb_min_score})")


def main() -> int:
    args = sys.argv[1:]
    debug = "--debug" in args
    gtype = None
    if "--type" in args:
        gtype = args[args.index("--type") + 1]
        args = [a for i, a in enumerate(args) if a != "--type" and (i == 0 or args[i - 1] != "--type")]
    args = [a for a in args if a != "--debug"]

    entries = json.loads(Path(settings.kb_path).read_text(encoding="utf-8"))
    ids = [e["id"] for e in entries]
    problems = [f"duplicate id: {i}" for i in set(ids) if ids.count(i) > 1]
    ready = 0
    for e in entries:
        ok = knowledge._is_ready(e)
        ready += ok
        words = len((e.get("text") or "").split())
        print(f"{'READY      ' if ok else 'PLACEHOLDER'} {e['id']:16} {e.get('section', ''):7} "
              f"{words:4}w  {e.get('title', '')}")
        if ok and not e.get("url"):
            problems.append(f"{e['id']}: ready but no url")
        if ok and words > 250:
            problems.append(f"{e['id']}: text over 250 words, paste only the relevant sub-sections")
    print(f"\n{ready}/{len(entries)} entries ready")
    for p in problems:
        print("PROBLEM:", p)

    kb = knowledge.load_kb()
    queries = args or ["phone defective refund not given", "insurance claim rejected",
                       "recharge deducted plan not activated", "theft at home police"]
    for q in queries:
        full = knowledge.build_query({"grievance_type": gtype, "issue_description": q}) if gtype else q
        print(f"\nQUERY: {full}")
        if debug and kb.bm25:
            show_debug(kb, full)
        hits = kb.search(full)
        if not hits:
            print("  -> no match (UI would say: Pakki jankari nahi mili.)")
        for h in hits:
            print(f"  {h['score']:6.2f}  {knowledge.cite(h)} - {h['title']}")
        if hits:
            print("  filing guidance:", [p["section"] for p in kb.procedure_for(hits)])
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
