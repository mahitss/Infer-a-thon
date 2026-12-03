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
        "en": "Partial confirmation for {sku}: {quantity} {unit} at {price}. Remaining items are on hold.",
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
    oid = str(canonical_values.get("order_id") or "")
    # Enforce exact order_id whenever the reply references an order ID or states an order decision with {order_id}.
    mentioned_oids = re.findall(r"\b(?:ord|m-ord)-[A-Za-z0-9_-]+\b", reply)
    if oid and mentioned_oids and any(m != oid for m in mentioned_oids):
        return False
    if oid and re.search(r"\bOrder\b|ऑर्डर", reply) and oid not in reply:
        return False

    scrubbed = reply
    if oid:
        scrubbed = scrubbed.replace(oid, "")
    sku = str(canonical_values.get("sku") or "")
    if sku:
        scrubbed = scrubbed.replace(sku, "")

    has_commercial = bool(sku or canonical_values.get("price"))
    if has_commercial and canonical_values.get("quantity") not in (None, "", 0):
        qty = str(canonical_values["quantity"])
        if not re.search(rf"(?<!\d){re.escape(qty)}(?!\d)", scrubbed):
            return False
        unit = canonical_values.get("unit")
        if unit and str(unit).lower() not in reply.lower():
            return False
        allowed_nums = {qty}
        price = str(canonical_values.get("price") or "")
        allowed_nums.update(re.findall(r"\d+(?:\.\d{1,2})?", price))
        for tok in re.findall(r"\b\d+(?:\.\d{1,2})?\b", scrubbed):
            if tok not in allowed_nums:
                return False
    if re.search(r"\b\d+\.\d{2}\b", scrubbed):
        if not canonical_values.get("price"):
            return False
    return True
