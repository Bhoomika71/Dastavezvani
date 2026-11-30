"""Retrieval tests use a SYNTHETIC knowledge base (made-up passages, not real law)."""
import json

from app import channels, knowledge
from app.knowledge import KnowledgeBase, cite, tokenize


def synthetic_kb(status="ready"):
    def e(i, sec, title, tags, role=None):
        d = {"id": i, "source": "Test Act", "section": sec, "title": title, "url": "http://x",
             "tags": tags, "text": f"synthetic passage about {title.lower()}", "status": status}
        if role:
            d["role"] = role
        return d
    return KnowledgeBase([
        e("t-defect", "2(10)", "Definition of defect",
          "defect defective faulty damaged not working goods product phone appliance"),
        e("t-defic", "2(11)", "Definition of deficiency",
          "deficiency service fault shortcoming insurance telecom recharge claim"),
        e("t-utp", "2(47)", "Definition of unfair trade practice",
          "unfair trade practice refund not given refuse return replace overcharge"),
        e("t-file", "35", "Manner of complaint", "complaint file filing online", role="procedure"),
        e("t-limit", "69", "Limitation period", "limitation time limit two years", role="procedure"),
    ])


def test_stemming_matches_defective_to_defect():
    assert tokenize("defective")[0] == tokenize("defect")[0]
    assert tokenize("refunded")[0] == tokenize("refund")[0]


def test_defective_phone_finds_defect():
    kb = synthetic_kb()
    hits, proc = knowledge.search_for(
        {"grievance_type": "defective_product", "product_or_service": "Phone",
         "issue_description": "phone defective and refund was not given"}, kb)
    assert hits and hits[0]["id"] == "t-defect"
    assert {p["id"] for p in proc} == {"t-file", "t-limit"}


def test_service_problem_finds_deficiency():
    hits, _ = knowledge.search_for(
        {"grievance_type": "deficient_service", "issue_description": "recharge deducted, plan not activated"},
        synthetic_kb())
    assert hits[0]["id"] == "t-defic"


def test_no_match_returns_nothing_and_no_procedure():
    hits, proc = knowledge.search_for({"issue_description": "theft at home, I want to file an FIR"},
                                      synthetic_kb())
    assert hits == [] and proc == []


def test_placeholders_are_never_returned():
    kb = synthetic_kb(status="placeholder")
    assert len(kb) == 0
    assert kb.search("defective phone refund") == []


def test_todo_text_is_not_ready():
    e = {"id": "x", "source": "s", "status": "ready", "text": "TODO: paste text", "tags": "defect"}
    assert len(KnowledgeBase([e])) == 0


def test_hits_only_contain_kb_entries():
    kb = synthetic_kb()
    ids = {e["id"] for e in kb.entries} | {e["id"] for e in kb.procedure}
    hits, proc = knowledge.search_for({"grievance_type": "defective_product",
                                       "issue_description": "phone defective"}, kb)
    assert all(h["id"] in ids for h in hits + proc)


def test_cite():
    assert cite({"source": "Test Act", "section": "2(10)"}) == "Test Act, Section 2(10)"


def test_missing_file_gives_empty_kb(tmp_path):
    assert len(knowledge.load_kb(tmp_path / "nope.json")) == 0


def test_shipped_kb_file_is_valid_json_with_unique_ids():
    entries = json.loads(open(knowledge.settings.kb_path, encoding="utf-8").read())
    ids = [e["id"] for e in entries]
    assert len(ids) == len(set(ids)) and all(e.get("url") for e in entries)


def test_commission_level_and_channels():
    assert channels.commission_level(45999) == "district"
    assert channels.commission_level(None) is None
    out = channels.recommend_channels({"amount_paid": 45999})
    assert [c["key"] for c in out] == ["nch", "e_jagriti"]
    assert "जिला" in out[1]["why_hi"]
