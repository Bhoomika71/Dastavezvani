from app.forms.base import merge_data
from app.forms.consumer_complaint import FORM, ConsumerComplaint


def test_schema_accepts_partial():
    c = ConsumerComplaint(seller_name="Amazon")
    assert c.amount_paid is None and c.seller_name == "Amazon"


def test_specs_match_model_fields():
    assert set(FORM.field_names()) == set(ConsumerComplaint.model_fields)


def test_ten_fields():
    assert len(FORM.fields) == 10


def test_ask_order():
    names = [f.name for f in FORM.askable()]
    assert names[:6] == ["product_or_service", "seller_name", "purchase_date",
                         "amount_paid", "evidence", "relief_sought"]


def test_missing_skips_filled_and_skipped():
    data = FORM.empty_data()
    data.update(seller_name="Amazon", purchase_date="15 October")
    missing = [f.name for f in FORM.missing(data, skipped={"evidence"})]
    assert "seller_name" not in missing
    assert "purchase_date" not in missing
    assert "evidence" not in missing
    assert missing[0] == "product_or_service"
    assert "amount_paid" in missing


def test_merge_never_overwrites():
    merged = merge_data({"seller_name": "Amazon", "amount_paid": None},
                        {"seller_name": "Flipkart", "amount_paid": 500.0})
    assert merged["seller_name"] == "Amazon"
    assert merged["amount_paid"] == 500.0


def test_merge_ignores_empty_new_values():
    assert merge_data({"seller_name": "Amazon"}, {"seller_name": None})["seller_name"] == "Amazon"
