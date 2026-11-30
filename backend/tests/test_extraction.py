"""Offline tests: the LLM call is replaced by a fake, so no API key or network is needed."""
from datetime import date
from types import SimpleNamespace

from app import extraction
from app.extraction import is_skip, parse_answer, extract_story
from app.forms.consumer_complaint import ConsumerComplaint, ConsumerExtraction


def fake_generate(parsed=None, text=""):
    def _gen(contents, config=None, retries_per_model=2):
        return SimpleNamespace(parsed=parsed, text=text), "fake-model"
    return _gen


def test_extract_story_fills_fields(monkeypatch):
    fake = ConsumerExtraction(complaint=ConsumerComplaint(
        product_or_service="phone", amount_paid=14999, purchase_date="15 October"))
    monkeypatch.setattr(extraction.llm, "generate", fake_generate(parsed=fake))
    r = extract_story("phone mangaya tha", today=date(2026, 11, 27))
    assert r.data["amount_paid"] == 14999
    assert r.data["seller_name"] is None      # not stated -> stays empty
    assert len(r.data) == 10 and r.out_of_scope is None


def test_extract_story_parses_json_text(monkeypatch):
    text = '{"out_of_scope": "criminal", "complaint": {"issue_description": "theft"}}'
    monkeypatch.setattr(extraction.llm, "generate", fake_generate(text=text))
    r = extract_story("chori ho gayi")
    assert r.out_of_scope == "criminal"


def test_parse_answer_amount_is_number(monkeypatch):
    monkeypatch.setattr(extraction.llm, "generate",
                        fake_generate(text='{"value": "14999", "unclear": false}'))
    value, unclear, extras = parse_answer("amount_paid", "chaudah hazaar nau sau ninyanve")
    assert value == 14999.0 and unclear is False


def test_parse_answer_unclear(monkeypatch):
    monkeypatch.setattr(extraction.llm, "generate",
                        fake_generate(text='{"value": null, "unclear": true}'))
    assert parse_answer("purchase_date", "umm") == (None, True, {})


def test_parse_answer_bad_number_is_unclear(monkeypatch):
    monkeypatch.setattr(extraction.llm, "generate",
                        fake_generate(text='{"value": "bahut paisa", "unclear": false}'))
    assert parse_answer("amount_paid", "bahut paisa") == (None, True, {})


def test_is_skip():
    assert is_skip("pata nahi")
    assert is_skip("मुझे पता नहीं")
    assert is_skip("Chhodein")
    assert not is_skip("15 October")


def test_parse_answer_returns_extras(monkeypatch):
    text = ('{"value": "Flipkart", "unclear": false, "other": '
            '{"issue_description": "phone defective", "seller_name": "ignored", "amount_paid": 500}}')
    monkeypatch.setattr(extraction.llm, "generate", fake_generate(text=text))
    value, unclear, extras = parse_answer("seller_name", "Flipkart, kharab nikla")
    assert value == "Flipkart" and not unclear
    assert extras == {"issue_description": "phone defective", "amount_paid": 500.0}
