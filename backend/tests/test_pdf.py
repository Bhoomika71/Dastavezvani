import pymupdf  # noqa: F401  (only used to read the PDF back in these tests)
import pytest

from app import draft, pdf

pymupdf = pytest.importorskip("pymupdf")


def test_pdf_is_valid_with_two_sections():
    d = draft.build_draft({"product_or_service": "phone", "seller_name": "Amazon", "amount_paid": 500.0,
                           "issue_description": "defective"}, [], {"name": "राम कुमार"})
    data = pdf.render_pdf(d["hindi"], d["english"])
    assert data.startswith(b"%PDF")
    doc = pymupdf.open(stream=data, filetype="pdf")
    assert len(doc) >= 2
    all_text = "".join(p.get_text() for p in doc)
    assert "COMPLAINT UNDER THE CONSUMER PROTECTION ACT" in all_text
    assert "Amazon" in all_text and "500" in all_text
    assert "not legal advice" in all_text                       # footer on the pages


def test_long_text_flows_onto_more_pages():
    long_text = "\n".join(f"{i}. यह कि शिकायतकर्ता ने Amazon से सामान खरीदा।" for i in range(200))
    doc = pymupdf.open(stream=pdf.render_pdf(long_text, ""), filetype="pdf")
    assert len(doc) >= 3


def test_english_only_and_odd_characters_do_not_crash():
    data = pdf.render_pdf("", "Title\nplain text with emoji 😀 and ₹100")
    assert data.startswith(b"%PDF")
