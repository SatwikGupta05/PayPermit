"""Deterministic extraction of a Mandate from the user's text only.

The extractor deliberately has no page, HTML or URL parameter. Untrusted page
text therefore cannot reach the mandate; the only input is the user's own
words. Ambiguous requests return a clarification instead of guessing.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from enum import Enum

from .types import CATEGORIES, Mandate


class ExtractionStatus(str, Enum):
    OK = "ok"
    CLARIFICATION = "clarification"


@dataclass(frozen=True)
class ExtractionResult:
    status: ExtractionStatus
    mandate: Mandate | None = None
    question: str | None = None


_MONEY_RE = re.compile(
    r"(?:\$(?P<dollar_amount>\d+(?:\.\d{1,2})?)"
    r"|(?P<word_amount>\d+(?:\.\d{1,2})?)\s*(?P<word_currency>dollars|usd|bucks)\b)",
    re.IGNORECASE,
)
_BUDGET_RE = re.compile(
    r"up\s+to|at\s+most|no\s+more\s+than|maximum|budget|total|\bfor\b|\bmax\b",
    re.IGNORECASE,
)
_PER_RE = re.compile(
    r"\bper\s+(?:order|item|purchase|transaction|each)\b|\beach\b",
    re.IGNORECASE,
)
_MERCHANT_RE = re.compile(r"\bmerchant_[a-z0-9_]+\b", re.IGNORECASE)
_UNSUPPORTED_CURRENCY_RE = re.compile(
    r"\b(?:eur|euro|euros|gbp|pound|pounds)\b|€|£",
    re.IGNORECASE,
)

_CATEGORY_KEYWORDS: tuple[tuple[str, tuple[str, ...]], ...] = (
    (
        "electronics",
        (
            "electronics",
            "electronic",
            "gadgets",
            "headphones",
            "earbuds",
            "laptops",
            "laptop",
            "keyboards",
            "keyboard",
            "mice",
            "mouse",
            "monitors",
            "monitor",
            "tablets",
            "tablet",
            "cables",
            "cable",
        ),
    ),
    (
        "grocery",
        ("groceries", "grocery", "food", "coffee", "snacks"),
    ),
    (
        "gift_cards",
        ("gift cards", "gift card", "giftcards", "gift certificates", "gift certificate"),
    ),
    ("travel", ("travel", "hotels", "hotel", "flights", "flight")),
    ("fuel", ("fuel", "gasoline", "petrol", "gas")),
    ("other", ("miscellaneous", "misc", "other")),
)


@dataclass(frozen=True)
class _Amount:
    cents: int
    segment: str


def _clarification(question: str) -> ExtractionResult:
    return ExtractionResult(status=ExtractionStatus.CLARIFICATION, question=question)


def _cents(raw: str) -> int:
    try:
        return int((Decimal(raw) * 100).to_integral_value())
    except InvalidOperation as exc:
        raise ValueError(f"invalid amount: {raw}") from exc


def _amounts(text: str) -> list[_Amount]:
    matches = list(_MONEY_RE.finditer(text))
    amounts: list[_Amount] = []
    for index, match in enumerate(matches):
        start = matches[index - 1].end() if index > 0 else 0
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        raw = match.group("dollar_amount") or match.group("word_amount")
        assert raw is not None
        amounts.append(_Amount(cents=_cents(raw), segment=text[start:end]))
    return amounts


def _has_keyword(text: str, keyword: str) -> bool:
    return re.search(r"(?<!\w)" + re.escape(keyword) + r"(?!\w)", text) is not None


def _extract_categories(text: str) -> tuple[str, ...] | None:
    found: set[str] = set()
    for category, keywords in _CATEGORY_KEYWORDS:
        if any(_has_keyword(text, keyword) for keyword in keywords):
            found.add(category)
    if not found:
        return None
    return tuple(category for category in CATEGORIES if category in found)


def _extract_merchants(text: str) -> tuple[str, ...] | None:
    merchants = [
        match.group(0).lower() for match in _MERCHANT_RE.finditer(text)
    ]
    if not merchants:
        return None
    return tuple(dict.fromkeys(merchants))


def extract_mandate(user_text: str) -> ExtractionResult:
    """Extract a Mandate from the user's text only.

    There is no page, HTML or URL argument on purpose: untrusted page text
    cannot change the result. Ambiguous requests return a clarification.
    """
    if not isinstance(user_text, str):
        raise TypeError("user_text must be a string")

    text = user_text.strip()
    if not text:
        return _clarification("What would you like me to buy?")

    lower = text.lower()
    if _UNSUPPORTED_CURRENCY_RE.search(lower):
        return _clarification(
            "This demo supports USD only; please write the amount in dollars."
        )

    amounts = _amounts(text)
    if not amounts:
        return _clarification(
            "What is your maximum budget? "
            "For example: 'Up to $50 on electronics from merchant_a.'"
        )

    budget_candidates: list[_Amount] = []
    per_candidates: list[_Amount] = []
    for amount in amounts:
        if _PER_RE.search(amount.segment):
            per_candidates.append(amount)
        elif _BUDGET_RE.search(amount.segment):
            budget_candidates.append(amount)

    if len(budget_candidates) == 1:
        budget = budget_candidates[0]
    elif len(amounts) == 1 and not budget_candidates and not per_candidates:
        budget = amounts[0]
    else:
        if len(budget_candidates) > 1:
            values = {amount.cents for amount in budget_candidates}
            if len(values) > 1:
                return _clarification(
                    "I found more than one budget amount; please give one total budget."
                )
        if not budget_candidates:
            return _clarification(
                "I couldn't find a total budget; please give one, "
                "e.g. 'Up to $50'."
            )
        budget = budget_candidates[0]

    if per_candidates:
        per_values = {amount.cents for amount in per_candidates}
        if len(per_values) > 1:
            return _clarification(
                "I found more than one per-payment limit; please give one."
            )
        max_cents = per_candidates[0].cents
    else:
        max_cents = budget.cents

    if max_cents > budget.cents:
        max_cents = budget.cents
    if budget.cents <= 0 or max_cents <= 0:
        return _clarification("The budget must be greater than zero.")

    mandate = Mandate(
        budget_cents=budget.cents,
        max_per_payment_cents=max_cents,
        allowed_categories=_extract_categories(lower),
        allowed_merchants=_extract_merchants(lower),
        currency="USD",
    )
    return ExtractionResult(status=ExtractionStatus.OK, mandate=mandate)