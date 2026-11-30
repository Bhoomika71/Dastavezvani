from app.text import (hindi_amount, hindi_date, hindi_number, hindi_spoken, spoken_summary,
                      summary_text)


def test_hindi_numbers():
    assert hindi_number(0) == "शून्य"
    assert hindi_number(21) == "इक्कीस"
    assert hindi_number(99) == "निन्यानवे"
    assert hindi_number(599) == "पाँच सौ निन्यानवे"
    assert hindi_number(1200) == "एक हज़ार दो सौ"
    assert hindi_number(14999) == "चौदह हज़ार नौ सौ निन्यानवे"
    assert hindi_number(45999) == "पैंतालीस हज़ार नौ सौ निन्यानवे"
    assert hindi_number(150000) == "एक लाख पचास हज़ार"
    assert hindi_number(10_000_000) == "एक करोड़"
    assert hindi_number(2026) == "दो हज़ार छब्बीस"


def test_hindi_amount():
    assert hindi_amount(14999.0) == "चौदह हज़ार नौ सौ निन्यानवे रुपये"
    assert hindi_amount(10.5) == "दस रुपये पचास पैसे"


def test_hindi_date():
    assert hindi_date("23 November") == "तेईस नवंबर"
    assert hindi_date("23 november ko") == "तेईस नवंबर"
    assert hindi_date("15 October 2026") == "पंद्रह अक्टूबर दो हज़ार छब्बीस"
    assert hindi_date("2026-11-23") == "तेईस नवंबर दो हज़ार छब्बीस"


def test_hindi_spoken_words():
    assert hindi_spoken("Flipkart") == "फ्लिपकार्ट"
    assert hindi_spoken("health insurance") == "स्वास्थ्य बीमा"
    assert hindi_spoken("Realme phone") == "रियलमी फोन"
    assert hindi_spoken("Zomato") == "Zomato"          # unknown names are left alone


def test_summary_is_a_sentence_not_fragments():
    data = {"product_or_service": "phone", "seller_name": "Flipkart",
            "purchase_date": "23 November", "amount_paid": 45999.0}
    assert summary_text(data) == "आपने Flipkart से 23 November को phone खरीदा, ₹45,999 में।"
    assert spoken_summary(data) == ("आपने फ्लिपकार्ट से तेईस नवंबर को फोन खरीदा, "
                                    "पैंतालीस हज़ार नौ सौ निन्यानवे रुपये में।")
    assert ":" not in summary_text(data) and ":" not in spoken_summary(data)


def test_partial_and_empty_summary():
    assert summary_text({"amount_paid": 599.0}) == "आपने खरीदारी की, ₹599 में।"
    assert "नहीं मिली" in summary_text({})
