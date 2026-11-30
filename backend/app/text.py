"""Text helpers: rupee formatting, and the read-back summary in two forms.

summary_text()    -> natural Hindi sentence with digits, shown on screen.
spoken_summary()  -> the same sentence for the voice: numbers and dates as Hindi words and
                     common English words in Devanagari, because Hindi voices read Roman
                     letters and digits badly.
"""
import re

_ONES = ("शून्य एक दो तीन चार पाँच छह सात आठ नौ दस ग्यारह बारह तेरह चौदह पंद्रह सोलह सत्रह अठारह उन्नीस "
         "बीस इक्कीस बाईस तेईस चौबीस पच्चीस छब्बीस सत्ताईस अट्ठाईस उनतीस तीस इकतीस बत्तीस तैंतीस चौंतीस पैंतीस "
         "छत्तीस सैंतीस अड़तीस उनतालीस चालीस इकतालीस बयालीस तैंतालीस चौवालीस पैंतालीस छियालीस सैंतालीस "
         "अड़तालीस उनचास पचास इक्यावन बावन तिरपन चौवन पचपन छप्पन सत्तावन अट्ठावन उनसठ साठ इकसठ बासठ तिरसठ "
         "चौंसठ पैंसठ छियासठ सड़सठ अड़सठ उनहत्तर सत्तर इकहत्तर बहत्तर तिहत्तर चौहत्तर पचहत्तर छिहत्तर सतत्तर "
         "अठहत्तर उन्यासी अस्सी इक्यासी बयासी तिरासी चौरासी पचासी छियासी सत्तासी अट्ठासी नवासी नब्बे इक्यानवे "
         "बानवे तिरानवे चौरानवे पचानवे छियानवे सत्तानवे अट्ठानवे निन्यानवे").split()
assert len(_ONES) == 100

_MONTHS = {"january": "जनवरी", "february": "फ़रवरी", "march": "मार्च", "april": "अप्रैल", "may": "मई",
           "june": "जून", "july": "जुलाई", "august": "अगस्त", "september": "सितंबर",
           "october": "अक्टूबर", "november": "नवंबर", "december": "दिसंबर",
           "jan": "जनवरी", "feb": "फ़रवरी", "mar": "मार्च", "apr": "अप्रैल", "jun": "जून", "jul": "जुलाई",
           "aug": "अगस्त", "sep": "सितंबर", "sept": "सितंबर", "oct": "अक्टूबर", "nov": "नवंबर", "dec": "दिसंबर"}

# Common words, so the Hindi voice pronounces them properly. Longest phrases first.
_SPOKEN = {
    "health insurance": "स्वास्थ्य बीमा", "washing machine": "वॉशिंग मशीन", "mobile recharge": "मोबाइल रिचार्ज",
    "insurance": "बीमा", "phone": "फोन", "smartphone": "स्मार्टफोन", "mobile": "मोबाइल", "laptop": "लैपटॉप",
    "recharge": "रिचार्ज", "refund": "रिफंड", "order": "ऑर्डर", "bill": "बिल", "service": "सर्विस",
    "amazon": "अमेज़न", "flipkart": "फ्लिपकार्ट", "myntra": "मिंत्रा", "meesho": "मीशो", "airtel": "एयरटेल",
    "jio": "जियो", "realme": "रियलमी", "samsung": "सैमसंग", "redmi": "रेडमी", "iphone": "आईफोन",
    "oneplus": "वनप्लस", "refrigerator": "रेफ्रिजरेटर", "fridge": "फ्रिज", "television": "टेलीविज़न",
    "tv": "टीवी", "kurti": "कुर्ती", "shirt": "शर्ट", "mixer": "मिक्सर", "bike": "बाइक", "car": "कार",
    "tablet": "टैबलेट", "speaker": "स्पीकर", "earphones": "ईयरफोन", "headphones": "हेडफोन",
}
_SPOKEN_RE = re.compile(r"\b(" + "|".join(sorted(map(re.escape, _SPOKEN), key=len, reverse=True)) + r")\b",
                        re.IGNORECASE)


def format_inr(x) -> str:
    """14999 -> '14,999'; 150000 -> '1,50,000' (Indian digit grouping)."""
    if x != int(x):
        return f"{x:,.2f}"
    s = str(int(x))
    if len(s) <= 3:
        return s
    head, tail = s[:-3], s[-3:]
    groups = []
    while len(head) > 2:
        groups.insert(0, head[-2:])
        head = head[:-2]
    if head:
        groups.insert(0, head)
    return ",".join(groups + [tail])


def hindi_number(n: int) -> str:
    """45999 -> 'पैंतालीस हज़ार नौ सौ निन्यानवे'."""
    n = int(n)
    if n == 0:
        return _ONES[0]
    parts = []
    crore, n = divmod(n, 10_000_000)
    lakh, n = divmod(n, 100_000)
    thousand, n = divmod(n, 1_000)
    hundred, n = divmod(n, 100)
    if crore:
        parts.append(f"{hindi_number(crore)} करोड़")
    if lakh:
        parts.append(f"{_ONES[lakh]} लाख")
    if thousand:
        parts.append(f"{_ONES[thousand]} हज़ार")
    if hundred:
        parts.append(f"{_ONES[hundred]} सौ")
    if n:
        parts.append(_ONES[n])
    return " ".join(parts)


def hindi_amount(x) -> str:
    whole = int(x)
    paise = round((float(x) - whole) * 100)
    out = f"{hindi_number(whole)} रुपये"
    return out + (f" {hindi_number(paise)} पैसे" if paise else "")


def hindi_spoken(text: str) -> str:
    """Replace common English words with Devanagari so the Hindi voice says them well."""
    return _SPOKEN_RE.sub(lambda m: _SPOKEN[m.group(0).lower()], text)


def hindi_date(s: str) -> str:
    """'23 November' -> 'तेईस नवंबर'; '2026-11-23' -> 'तेईस नवंबर दो हज़ार छब्बीस'."""
    iso = re.fullmatch(r"\s*(\d{4})-(\d{2})-(\d{2})\s*", s)
    if iso:
        y, m, d = (int(g) for g in iso.groups())
        names = list(dict.fromkeys(_MONTHS.values()))
        if 1 <= m <= 12:
            return f"{hindi_number(d)} {names[m - 1]} {hindi_number(y)}"
    out = []
    for tok in re.findall(r"[A-Za-z]+|\d+|\S", s):
        low = tok.lower()
        if low in _MONTHS:
            out.append(_MONTHS[low])
        elif tok.isdigit():
            out.append(hindi_number(int(tok)))
        elif low in ("ko", "tarikh", "on", "the"):
            continue
        else:
            out.append(tok)
    return " ".join(out)


def _facts(data: dict):
    return (data.get("product_or_service"), data.get("seller_name"),
            data.get("purchase_date"), data.get("amount_paid"))


def summary_text(data: dict) -> str:
    """Natural sentence with digits, shown on screen."""
    product, seller, date, amount = _facts(data)
    if not any(v not in (None, "") for v in (product, seller, date, amount)):
        return "मुझे अभी तक कोई ज़रूरी जानकारी नहीं मिली।"
    s = "आपने "
    if seller:
        s += f"{seller} से "
    if date:
        s += f"{date} को "
    s += f"{product} खरीदा" if product else "खरीदारी की"
    if amount is not None:
        s += f", ₹{format_inr(amount)} में"
    return s + "।"


def spoken_summary(data: dict) -> str:
    """The same sentence for the voice: Hindi words for numbers, dates and common names."""
    product, seller, date, amount = _facts(data)
    if not any(v not in (None, "") for v in (product, seller, date, amount)):
        return summary_text(data)
    s = "आपने "
    if seller:
        s += f"{hindi_spoken(seller)} से "
    if date:
        s += f"{hindi_date(date)} को "
    s += f"{hindi_spoken(product)} खरीदा" if product else "खरीदारी की"
    if amount is not None:
        s += f", {hindi_amount(amount)} में"
    return s + "।"


def hindi_months(s: str) -> str:
    """'23 November 2026' -> '23 नवंबर 2026' (digits kept, for written documents)."""
    return re.sub(r"[A-Za-z]+", lambda m: _MONTHS.get(m.group(0).lower(), m.group(0)), s)
