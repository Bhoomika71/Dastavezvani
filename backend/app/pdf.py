"""Render the (possibly user-edited) Hindi and English drafts as one PDF.

Uses fpdf2 with HarfBuzz text shaping and the bundled Noto fonts, so Devanagari conjuncts render
correctly and no system libraries are needed (works on Windows and in the Docker image).
"""
from pathlib import Path

from fpdf import FPDF

FONT_DIR = Path(__file__).resolve().parents[1] / "fonts"
_HEADINGS = {"PRAYER", "DECLARATION", "प्रार्थना", "घोषणा"}


class _Pdf(FPDF):
    def footer(self):
        self.set_y(-14)
        self.set_font("Dev", "", 8)
        self.set_text_color(90, 90, 90)
        self.cell(0, 6, f"यह ड्राफ्ट सहायता के लिए है, कानूनी सलाह नहीं। This draft is an aid, not legal advice.  "
                        f"Page {self.page_no()}", align="C")
        self.set_text_color(0, 0, 0)


def _new_pdf() -> _Pdf:
    pdf = _Pdf(format="A4")
    pdf.set_margins(18, 16, 18)
    for family, style, name in [("Dev", "", "NotoSansDevanagari-Regular.ttf"),
                                ("Dev", "B", "NotoSansDevanagari-Bold.ttf"),
                                ("Lat", "", "NotoSans-Regular.ttf"), ("Lat", "B", "NotoSans-Bold.ttf")]:
        pdf.add_font(family, style, str(FONT_DIR / name))
    pdf.set_text_shaping(True)
    pdf.set_fallback_fonts(["Dev", "Lat"], exact_match=False)   # Hindi inside English text and back
    pdf.set_auto_page_break(True, margin=20)
    return pdf


def _write_section(pdf: _Pdf, text: str, family: str) -> None:
    pdf.add_page()
    first = True
    for raw in text.replace("\r", "").split("\n"):
        line = raw.rstrip()
        if not line.strip():
            pdf.ln(3)
            continue
        if first:                                            # title
            pdf.set_font(family, "B", 14)
            pdf.multi_cell(0, 8, line, align="C", new_x="LMARGIN", new_y="NEXT")
            pdf.ln(1)
            first = False
        elif line.startswith("(") and ("DastavezVani" in line or "दस्तावेज़वाणी" in line):
            pdf.set_font(family, "", 9)
            pdf.set_text_color(90, 90, 90)
            pdf.multi_cell(0, 5, line, align="C", new_x="LMARGIN", new_y="NEXT")
            pdf.set_text_color(0, 0, 0)
        elif line.strip() in _HEADINGS:
            pdf.ln(2)
            pdf.set_font(family, "B", 12)
            pdf.multi_cell(0, 7, line.strip(), align="C", new_x="LMARGIN", new_y="NEXT")
        else:
            pdf.set_font(family, "", 11)
            pdf.multi_cell(0, 6.2, line, align="L", new_x="LMARGIN", new_y="NEXT")


def render_pdf(hindi: str, english: str) -> bytes:
    """Hindi draft first, then the English draft on a new page."""
    pdf = _new_pdf()
    if hindi.strip():
        _write_section(pdf, hindi, "Dev")
    if english.strip():
        _write_section(pdf, english, "Lat")
    if pdf.page_no() == 0:
        _write_section(pdf, "No text", "Lat")
    return bytes(pdf.output())
