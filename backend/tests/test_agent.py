"""Agent tests: extraction/parsing are faked, so no API key or network is needed."""
import pytest

from app import extraction
from app.agent import new_state, run_turn
from app.extraction import ExtractionResult
from app.forms.consumer_complaint import FORM
from app.intents import confirm_intent
from app.text import format_inr, summary_text


@pytest.fixture
def fake(monkeypatch):
    """story: dict of fields the 'LLM' extracts. answers: field -> value for parse_answer."""
    class Fake:
        story = {}
        answers = {}
        extras = {}
        out_of_scope = None
        parse_calls = 0

    f = Fake()

    def extract_story(text, form=FORM, today=None):
        data = form.empty_data()
        data.update(f.story)
        return ExtractionResult(data=data, out_of_scope=f.out_of_scope, model_used="fake")

    def parse_answer(field, text, form=FORM):
        f.parse_calls += 1
        if field in f.answers:
            return f.answers[field], False, dict(f.extras)
        return None, True, dict(f.extras)

    monkeypatch.setattr(extraction, "extract_story", extract_story)
    monkeypatch.setattr(extraction, "parse_answer", parse_answer)
    return f


STORY = {"product_or_service": "phone", "seller_name": "Amazon",
         "purchase_date": "15 October", "amount_paid": 14999.0,
         "issue_description": "phone defective"}


def test_story_then_asks_only_missing_in_order(fake):
    fake.story = STORY                       # missing: evidence, relief
    s = run_turn(new_state(), "story")
    assert s["step"] == "await_answer" and s["current_field"] == "evidence"
    fake.answers = {"evidence": "bill hai"}
    s = run_turn(s, "haan bill hai")
    assert s["data"]["evidence"] == "bill hai" and s["current_field"] == "relief_sought"


def test_all_answered_goes_to_confirm_with_readback(fake):
    fake.story = STORY
    fake.answers = {"evidence": "bill", "relief_sought": "refund"}
    s = run_turn(new_state(), "story")
    s = run_turn(s, "bill hai")
    s = run_turn(s, "refund chahiye")
    assert s["step"] == "await_confirm"
    assert "14,999" in s["reply"] and "15 October" in s["reply"]          # shown with digits
    assert "चौदह हज़ार नौ सौ निन्यानवे" in s["speech"] and "अक्टूबर" in s["speech"]  # spoken as words
    assert "फोन" in s["speech"] and "अमेज़न" in s["speech"]


def test_skip_needs_no_llm_call(fake):
    fake.story = STORY
    s = run_turn(new_state(), "story")
    s = run_turn(s, "pata nahi")
    assert "evidence" in s["skipped"] and fake.parse_calls == 0
    assert s["current_field"] == "relief_sought"


def test_unclear_reasks_once_then_skips(fake):
    fake.story = STORY
    s = run_turn(new_state(), "story")
    s = run_turn(s, "umm")                    # unclear -> re-ask with example
    assert s["step"] == "await_answer" and s["current_field"] == "evidence" and s["retried"]
    assert "जैसे" in s["reply"]
    s = run_turn(s, "hmm")                    # unclear again -> skipped, next question
    assert "evidence" in s["skipped"] and s["current_field"] == "relief_sought"


def test_max_followups_cap(fake):
    fake.story = {"issue_description": "problem"}   # product, seller, date, amount, evidence, relief missing
    s = run_turn(new_state(), "story")
    for _ in range(4):
        assert s["step"] == "await_answer"
        s = run_turn(s, "pata nahi")
    assert s["step"] == "await_confirm" and len(s["asked"]) == 4


def test_confirm_yes_finishes(fake):
    fake.story = STORY
    s = run_turn(new_state(), "story")
    s = run_turn(s, "pata nahi")
    s = run_turn(s, "pata nahi")
    assert s["step"] == "await_confirm"
    s = run_turn(s, "haan")
    assert s["step"] == "done" and "ड्राफ्ट" in s["reply"]


def test_confirm_no_reasks_only_that_field(fake):
    fake.story = STORY
    s = run_turn(new_state(), "story")
    s = run_turn(s, "pata nahi"); s = run_turn(s, "pata nahi")
    asked_before = list(s["asked"])
    s = run_turn(s, "nahi, amount galat hai")
    assert s["current_field"] == "amount_paid" and s["data"]["amount_paid"] is None
    fake.answers = {"amount_paid": 15999.0}
    s = run_turn(s, "pandrah hazaar nau sau ninyanve")
    assert s["step"] == "await_confirm"               # straight back to confirm
    assert s["data"]["amount_paid"] == 15999.0 and s["asked"] == asked_before
    assert "15,999" in s["reply"]


def test_confirm_no_without_field_asks_which(fake):
    fake.story = STORY
    s = run_turn(new_state(), "story")
    s = run_turn(s, "pata nahi"); s = run_turn(s, "pata nahi")
    s = run_turn(s, "nahi")
    assert s["step"] == "await_wrong_field"
    s = run_turn(s, "seller")
    assert s["current_field"] == "seller_name"


def test_unclear_confirm_asks_again(fake):
    fake.story = STORY
    s = run_turn(new_state(), "story")
    s = run_turn(s, "pata nahi"); s = run_turn(s, "pata nahi")
    s = run_turn(s, "hmm")
    assert s["step"] == "await_confirm" and "हाँ" in s["reply"]


def test_out_of_scope_stops(fake):
    fake.out_of_scope = "criminal"
    s = run_turn(new_state(), "chori ho gayi")
    assert s["step"] == "done_out_of_scope" and s["asked"] == []


def test_confirm_intent():
    assert confirm_intent("haan sahi hai") == "yes"
    assert confirm_intent("हाँ") == "yes"
    assert confirm_intent("nahi, amount galat hai") == "no"
    assert confirm_intent("haan par amount galat hai") == "no"
    assert confirm_intent("गलत है") == "no"
    assert confirm_intent("hmm") == "unclear"


def test_find_field():
    assert FORM.find_field("amount galat hai") == "amount_paid"
    assert FORM.find_field("tarikh galat") == "purchase_date"
    assert FORM.find_field("kuch nahi") is None


def test_format_inr():
    assert format_inr(14999.0) == "14,999"
    assert format_inr(150000) == "1,50,000"
    assert format_inr(599) == "599"
    assert "599" in summary_text({"amount_paid": 599.0})


def test_greeting_does_not_start_questions(fake):
    fake.story = {}                                   # "namaste" has no facts
    s = run_turn(new_state(), "namaste")
    assert s["step"] == "await_story" and s["asked"] == [] and "बताइए" in s["reply"]
    fake.story = STORY                                # now the real story
    s = run_turn(s, "phone kharab nikla")
    assert s["step"] == "await_answer"


def test_extra_facts_in_an_answer_are_kept(fake):
    fake.story = {"product_or_service": "phone"}
    s = run_turn(new_state(), "story")
    assert s["current_field"] == "seller_name"
    fake.answers = {"seller_name": "Flipkart"}
    fake.extras = {"issue_description": "phone defective", "relief_sought": "refund",
                   "amount_paid": 50000.0}
    s = run_turn(s, "Flipkart se, kharab nikla, refund chahiye, 50000 ka tha")
    assert s["data"]["seller_name"] == "Flipkart"
    assert s["data"]["issue_description"] == "phone defective"
    assert s["data"]["relief_sought"] == "refund"
    assert s["data"]["amount_paid"] == 50000.0
    assert s["current_field"] == "purchase_date"      # amount no longer asked


def test_extras_never_overwrite(fake):
    fake.story = {"product_or_service": "phone", "seller_name": "Amazon"}
    s = run_turn(new_state(), "story")
    fake.answers = {"purchase_date": "15 October"}
    fake.extras = {"seller_name": "Flipkart"}
    s = run_turn(s, "15 October")
    assert s["data"]["seller_name"] == "Amazon"
