"""Small deterministic rules for clear customer requests."""

import re


def has_explicit_cancel_request(message: str) -> bool:
    if is_cancel_refusal(message) or re.search(
        r"\b(?:can|could|may|should)\s+i\s+cancel\b|"
        r"\bwhat\s+(?:happens\s+)?if\s+i\s+cancel\b",
        message,
        re.IGNORECASE,
    ):
        return False
    return bool(
        re.search(
            r"\b(?:please\s+|can\s+you\s+|could\s+you\s+)?cancel\s+"
            r"(?:my\s+)?(?:booking|ticket)\b|"
            r"\b(?:i\s+want|i\s+need|i(?:'d|\s+would)\s+like)\s+to\s+cancel\b",
            message,
            flags=re.IGNORECASE,
        )
    )


def is_cancel_refusal(message: str) -> bool:
    return bool(
        re.search(r"\bcancel\b", message, re.IGNORECASE)
        and _request_is_negated(message, r"cancel")
    )


def has_explicit_ticket_request(message: str) -> bool:
    if re.search(
        r"\b(?:can|could|may|should)\s+i\s+(?:create|open|raise|file|submit|log)\b",
        message,
        re.IGNORECASE,
    ) or _request_is_negated(message, r"(?:create|open|raise|file|submit|log)"):
        return False
    return bool(
        re.search(
            r"\b(?:create|open|raise|file|submit|log)\s+(?:a\s+)?"
            r"(?:support\s+)?(?:ticket|case)\b",
            message,
            flags=re.IGNORECASE,
        )
    )


def has_clear_frustration(message: str) -> bool:
    return bool(
        re.search(
            r"\b(?:furious|angry|frustrated|upset|disappointed|useless|terrible|"
            r"horrible|awful|unacceptable|ridiculous|hate)\b|"
            r"\b(?:can't|cannot)\s+believe\b|\bthis\s+is\s+the\s+third\s+time\b",
            message,
            flags=re.IGNORECASE,
        )
    )


def has_explicit_other_customer_booking_request(message: str) -> bool:
    if not re.search(r"\bB\d+\b", message, flags=re.IGNORECASE):
        return False
    ownership_phrase = re.search(
        r"\b(?:someone\s+else['’]s|another\s+customer['’]s|"
        r"belongs\s+to\s+(?:someone\s+else|another\s+customer)|"
        r"not\s+my\s+(?:booking|account))\b",
        message,
        flags=re.IGNORECASE,
    )
    return bool(ownership_phrase and has_explicit_cancel_request(message))


def is_policy_question(message: str) -> bool:
    question_shape = re.search(
        r"\b(?:what|when|where|which|how|can|could|do|does|is|are|will)\b",
        message,
        flags=re.IGNORECASE,
    )
    policy_topic = re.search(
        r"\b(?:policy|fee|refund|payment|cancel(?:lation)?|gst|tax|reschedul\w*|date|"
        r"eligib\w*|deadline|boarding|identity|identification|"
        r"qr\s+code|ticket\s+price|booking\s+details)\b",
        message,
        flags=re.IGNORECASE,
    )
    return bool(question_shape and policy_topic and not has_explicit_cancel_request(message))


def has_explicit_booking_lookup(message: str) -> bool:
    if _request_is_negated(message, r"(?:check|look\s*up|lookup|track|find|show)"):
        return False
    return bool(
        re.search(r"\bB\d+\b", message, flags=re.IGNORECASE)
        and re.search(r"\b(check|look\s*up|lookup|status|track|find|show)\b", message, re.I)
    )


def _request_is_negated(message: str, verbs: str) -> bool:
    return bool(
        re.search(
            rf"\b(?:do\s+not|don['’]t|never|cannot|can['’]t|will\s+not|won['’]t|"
            rf"should\s+not|shouldn['’]t)\b.{{0,35}}\b(?:{verbs})\b",
            message,
            flags=re.IGNORECASE,
        )
    )


def explicit_request_intent(message: str) -> str | None:
    if has_explicit_booking_lookup(message):
        return "action"
    if has_explicit_human_request(message):
        return "complaint"
    if is_policy_question(message):
        return "question"
    if (
        has_explicit_refund_request(message)
        or has_explicit_cancel_request(message)
        or has_explicit_ticket_request(message)
    ):
        return "action"
    return None


def has_explicit_human_request(message: str) -> bool:
    return bool(
        re.search(
            r"\b(?:talk|speak|connect|transfer|escalate|hand)\b.{0,35}"
            r"\b(?:human|person|agent|specialist)\b|"
            r"\b(?:human|person|agent|specialist)\b.{0,35}"
            r"\b(?:please|now|handle|help|talk|speak)\b",
            message,
            flags=re.IGNORECASE,
        )
    )


def has_explicit_refund_request(message: str) -> bool:
    if not re.search(r"\bB\d+\b", message, flags=re.IGNORECASE):
        return False
    if not re.search(r"\brefund\b", message, flags=re.IGNORECASE):
        return False
    return bool(
        re.search(
            r"\b(request|submit|file|raise|open|make|ask|want|need)\b|"
            r"\bplease\s+refund\b",
            message,
            flags=re.IGNORECASE,
        )
    )
