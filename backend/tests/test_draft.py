from datetime import date

from app import draft, extraction, llm

DATA = {"grievance_type": "defective_product", "product_or_service": "Realme 10 phone",
        "seller_name": "Amazon", "purchase_date": "23 November", "amount_paid": 14999.0,
        "payment_mode": "upi", "issue_description": "The phone is defective and no refund was given.",
        "evidence": "bill and screenshot", "relief_sought": "refund", "prior_complaint": None}
LAW = [{"source": "Consumer Protection Act, 2019", "section": "2(10)", "title": "Definition of defect"}]
TODAY = date(2026, 11, 29)


def test_english_draft_has_the_facts():
    en = draft.build_draft(DATA, LAW, {"name": "Ram Kumar", "place": "Indore"}, today=TODAY)["english"]
    assert "COMPLAINT UNDER THE CONSUMER PROTECTION ACT, 2019" in en
    assert "Amazon" in en and "₹14,999" in en and "23 November" in en and "paid by UPI" in en
    assert "a defect in the goods" in en
    assert "Section 2(10) (Definition of defect)" in en
    assert "bill and screenshot" in en and "(a) Refund;" in en
    assert "Ram Kumar" in en and "Indore" in en and "29 November 2026" in en


def test_hindi_draft_has_the_facts_and_hindi_dates():
    hi = draft.build_draft(DATA, LAW, {"name": "राम"}, {"issue_description": "फोन में खराबी निकली।"},
                           TODAY)["hindi"]
    assert "उपभोक्ता संरक्षण अधिनियम, 2019 के अंतर्गत शिकायत" in hi
    assert "23 नवंबर" in hi and "29 नवंबर 2026" in hi        # month names in Hindi
    assert "₹14,999" in hi and "Amazon" in hi
    assert "फोन में खराबी निकली।" in hi                        # translated field used
    assert "सामान में दोष" in hi


def test_no_translation_falls_back_to_english_text():
    hi = draft.build_draft(DATA, LAW, today=TODAY)["hindi"]
    assert "The phone is defective and no refund was given." in hi


def test_missing_details_become_blanks_not_invented_facts():
    en = draft.build_draft({"issue_description": "Something went wrong"}, [], today=TODAY)["english"]
    assert draft.BLANK in en
    assert "Amazon" not in en and "₹" not in en and "UPI" not in en
    assert "refer to the following provisions" not in en          # no law retrieved -> none cited
    assert "(a) redress the grievance of the complainant;" in en


def test_no_evidence_paragraph_when_user_has_none():
    en = draft.build_draft({**DATA, "evidence": "none"}, LAW, today=TODAY)["english"]
    assert "documents/evidence" not in en


def test_only_retrieved_law_is_cited():
    en = draft.build_draft(DATA, [], today=TODAY)["english"]
    assert "Section" not in en


def test_translate_failure_returns_empty_dict(monkeypatch):
    def boom(*a, **k):
        raise llm.KeyNotSet("no key")
    monkeypatch.setattr(draft.llm, "generate", boom)
    assert draft.translate_fields_hi({"issue_description": "x"}) == {}
    assert draft.translate_fields_hi({}) == {}


def test_translate_returns_only_requested_fields(monkeypatch):
    from types import SimpleNamespace
    text = '{"issue_description": "फोन खराब", "relief_sought": "रिफंड"}'
    monkeypatch.setattr(draft.llm, "generate",
                        lambda c, config=None, retries_per_model=2: (SimpleNamespace(parsed=None, text=text), "m"))
    out = draft.translate_fields_hi({"issue_description": "phone bad"})
    assert out == {"issue_description": "फोन खराब"}
