"""The consumer complaint form: schema + per-field config."""
from typing import Literal, Optional

from pydantic import BaseModel, Field

from .base import FieldSpec, FormConfig

GrievanceType = Literal[
    "defective_product", "refund_not_received", "deficient_service",
    "billing_overcharge", "insurance_claim", "other",
]
PaymentMode = Literal["upi", "card", "cash", "net_banking", "cod", "wallet", "emi", "other"]


class ConsumerComplaint(BaseModel):
    grievance_type: Optional[GrievanceType] = Field(
        default=None, description="Category of the grievance.")
    product_or_service: Optional[str] = Field(
        default=None, description="What was bought or the service taken, short, in English.")
    seller_name: Optional[str] = Field(
        default=None, description="Shop, company, or platform name, as the user said it.")
    purchase_date: Optional[str] = Field(
        default=None, description="Purchase date as the user said it. Do not invent a year.")
    amount_paid: Optional[float] = Field(
        default=None, description="Amount paid in rupees, digits only.")
    payment_mode: Optional[PaymentMode] = Field(
        default=None, description="How the user paid, only if stated.")
    issue_description: Optional[str] = Field(
        default=None, description="1-2 plain English sentences describing the problem.")
    evidence: Optional[str] = Field(
        default=None, description="Evidence the user says they have (bill, screenshot, photos). 'none' if they say they have none.")
    prior_complaint: Optional[str] = Field(
        default=None, description="Earlier complaint made to the seller, only if stated.")
    relief_sought: Optional[str] = Field(
        default=None, description="What the user wants (refund, replacement, compensation), only if stated.")


class ConsumerExtraction(BaseModel):
    """What the LLM returns for one transcript."""
    out_of_scope: Optional[Literal["criminal", "rti", "medical", "other"]] = Field(
        default=None,
        description="Set only if this is NOT a consumer grievance: criminal matter, RTI request, or medical advice.")
    complaint: ConsumerComplaint


FIELDS = (
    FieldSpec("grievance_type", "शिकायत का प्रकार", "Grievance type"),
    FieldSpec("product_or_service", "सामान / सेवा", "Product or service", 0,
              "आपने क्या खरीदा था, या कौन सी सेवा ली थी?", "जैसे, एक मोबाइल फोन"),
    FieldSpec("seller_name", "विक्रेता", "Seller", 1,
              "आपने यह किस दुकान या कंपनी से लिया था?", "जैसे, Amazon या दुकान का नाम"),
    FieldSpec("purchase_date", "खरीद की तारीख", "Purchase date", 2,
              "आपने यह कब खरीदा था? तारीख बताइए।", "जैसे, 15 अक्टूबर"),
    FieldSpec("amount_paid", "भुगतान की राशि", "Amount paid", 3,
              "आपने कितने रुपये दिए थे?", "जैसे, चौदह हज़ार नौ सौ निन्यानवे"),
    FieldSpec("payment_mode", "भुगतान का तरीका", "Payment mode"),
    FieldSpec("evidence", "सबूत", "Evidence", 4,
              "क्या आपके पास बिल, रसीद या स्क्रीनशॉट है?", "जैसे, हाँ, बिल है"),
    FieldSpec("relief_sought", "मांगी गई राहत", "Relief sought", 5,
              "आप क्या चाहते हैं? पैसे वापस, बदलाव, या मुआवज़ा?", "जैसे, पूरे पैसे वापस"),
    FieldSpec("issue_description", "समस्या", "Issue", 6,
              "क्या समस्या हुई? थोड़ा विस्तार से बताइए।", "जैसे, फोन चालू नहीं हो रहा"),
    FieldSpec("prior_complaint", "पहले की शिकायत", "Prior complaint"),
)

ALIASES = {
    "product_or_service": ("saman", "samaan", "सामान", "product", "phone", "item", "service", "सेवा"),
    "seller_name": ("seller", "dukan", "dukaan", "दुकान", "company", "कंपनी", "vikreta", "विक्रेता"),
    "purchase_date": ("date", "tarikh", "tareekh", "तारीख", "तारिख"),
    "amount_paid": ("amount", "rupaye", "rupay", "paisa", "paise", "price", "keemat",
                    "राशि", "रुपये", "पैसे", "कीमत"),
    "evidence": ("bill", "receipt", "rasid", "saboot", "screenshot", "बिल", "रसीद", "सबूत"),
    "relief_sought": ("relief", "muavza", "मुआवज़ा", "राहत"),
    "issue_description": ("problem", "samasya", "dikkat", "issue", "समस्या", "दिक्कत"),
}

FORM = FormConfig(
    key="consumer_complaint",
    title_hi="उपभोक्ता शिकायत",
    title_en="Consumer Complaint",
    model=ConsumerComplaint,
    extraction_model=ConsumerExtraction,
    fields=FIELDS,
    aliases=ALIASES,
)
