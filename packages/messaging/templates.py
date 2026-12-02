"""Human-authored bilingual templates. Values come from canonical JSON only."""
from __future__ import annotations

import re

TEMPLATES = {
    "ACCEPT": {
        "en": "Confirmed: {sku}, {quantity} {unit} at {price}. Order {order_id} is awaiting internal approval.",
        "hi": "पुष्टि: {sku}, {quantity} {unit}, दर {price}। ऑर्डर {order_id} आंतरिक अनुमोदन के लिए लंबित है।",
        "hinglish": "Confirm: {sku}, {quantity} {unit} rate {price}. Order {order_id} approval ke liye pending hai.",
    },
    "PARTIAL_FULFILMENT": {
        "en": "Partial confirmation for {sku}: {quantity} {unit}. Remaining items are on hold.",
        "hi": "आंशिक पुष्टि: {sku}, {quantity} {unit}, दर {price}। शेष वस्तुएँ रोक में हैं।",
        "hinglish": "Partial confirm {sku} {quantity} {unit} rate {price}. Baaki items hold mein hain.",
    },
    "HOLD": {
        "en": "Order {order_id} is on hold pending stock or credit review. No commitment has been made.",
        "hi": "ऑर्डर {order_id} स्टॉक या क्रेडिट समीक्षा के लिए रोक में है। कोई प्रतिबद्धता नहीं की गई है।",
        "hinglish": "Order {order_id} hold mein hai. Koi commitment nahi ki gayi.",
    },
    "CLARIFICATION_REQUIRED": {
        "en": "Please confirm {fields} so we can identify the correct item. We have not guessed a product.",
        "hi": "सही वस्तु चुनने के लिए कृपया {fields} की पुष्टि करें। हमने कोई उत्पाद अनुमानित नहीं किया है।",
        "hinglish": "Please confirm {fields} taki sahi item mil sake. Humne product guess nahi kiya.",
    },
    "HUMAN_APPROVAL_REQUIRED": {
        "en": "Order {order_id} is prepared for internal approval: {sku}, {quantity} {unit} at {price}. This is not a final confirmation.",
        "hi": "ऑर्डर {order_id} आंतरिक अनुमोदन के लिए तैयार है: {sku}, {quantity} {unit}, दर {price}। यह अंतिम पुष्टि नहीं है।",
        "hinglish": "Order {order_id} approval ke liye ready: {sku} {quantity} {unit} rate {price}. Ye final confirm nahi hai.",
    },
}


def render_reply(*, decision: str, language: str, values: dict) -> str:
    language = language if language in ("en", "hi", "hinglish") else "en"
    template_map = TEMPLATES.get(decision, TEMPLATES["HOLD"])
    template = template_map[language]
    defaults = {"sku": "-", "quantity": 0, "unit": "pack", "price": "INR 0.00",
                "order_id": "-", "fields": "the item name and pack size"}
    data = {**defaults, **values}
    try:
        return template.format(**data)
    except KeyError as exc:
        raise ValueError("missing template value: " + str(exc)) from exc


def verify_parity(reply: str, canonical_values: dict) -> bool:
    for key in ("sku", "price"):
        value = canonical_values.get(key)
        if value and str(value) not in reply:
            return False
    if re.search(r"\b\d+\.\d{2}\b", reply):
        if not canonical_values.get("price"):
            return False
    return True
