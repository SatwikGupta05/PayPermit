"""Repairs for a mandate that conflicts with the guardrails.

Two kinds of repair are offered, and both are re-proven before they are returned:

- narrow the mandate: drop blocked categories, limit merchants, cap the task
  budget to the remaining daily budget, and cap the per-payment amount;
- relax money limits only: raise the per-payment or daily limit.

Categories and merchants are never loosened. If a suggestion still conflicts
with the guardrails, it is dropped rather than returned.
"""

from __future__ import annotations

from dataclasses import replace
from typing import Sequence

from .prover import prove_mandate
from .types import (
    CATEGORIES,
    Guardrails,
    Mandate,
    ProofResult,
    ProofStatus,
    Suggestion,
    SuggestionKind,
)


NUMERIC_GUARDRAIL_IDS = frozenset(
    {"guardrail.max_per_payment", "guardrail.daily_limit"}
)


def _format_cents(cents: int) -> str:
    return f"${cents / 100:,.2f}"


def _narrow_mandate(
    mandate: Mandate,
    guardrails: Guardrails,
    spent_today_cents: int,
) -> Suggestion | None:
    if spent_today_cents < 0:
        raise ValueError("spent_today_cents must be non-negative")

    remaining = guardrails.daily_limit_cents - spent_today_cents
    if remaining <= 0:
        return None

    changes: list[str] = []
    budget = min(mandate.budget_cents, remaining)
    if budget <= 0:
        return None
    if budget < mandate.budget_cents:
        changes.append(
            f"Cap task budget at remaining daily budget {_format_cents(budget)}"
        )

    allowed_categories = mandate.allowed_categories
    if guardrails.blocked_categories:
        if allowed_categories is None:
            narrowed = tuple(
                category
                for category in CATEGORIES
                if category not in guardrails.blocked_categories
            )
        else:
            blocked = set(guardrails.blocked_categories)
            narrowed = tuple(
                category
                for category in allowed_categories
                if category not in blocked
            )
        if not narrowed:
            return None
        if narrowed != allowed_categories:
            source = allowed_categories if allowed_categories is not None else CATEGORIES
            dropped = [category for category in source if category not in narrowed]
            changes.append("Dropped blocked categories: " + ", ".join(dropped))
            allowed_categories = narrowed

    allowed_merchants = mandate.allowed_merchants
    if guardrails.allowed_merchants is not None:
        allowlist = set(guardrails.allowed_merchants)
        if allowed_merchants is None:
            narrowed_merchants = tuple(guardrails.allowed_merchants)
        else:
            narrowed_merchants = tuple(
                merchant
                for merchant in allowed_merchants
                if merchant in allowlist
            )
        if not narrowed_merchants:
            return None
        if narrowed_merchants != allowed_merchants:
            changes.append(
                "Limited merchants to: " + ", ".join(narrowed_merchants)
            )
            allowed_merchants = narrowed_merchants

    original_effective_cap = min(
        mandate.max_per_payment_cents
        if mandate.max_per_payment_cents is not None
        else budget,
        budget,
    )
    capped_cap = min(original_effective_cap, guardrails.max_per_payment_cents)
    if capped_cap <= 0:
        return None
    if capped_cap < original_effective_cap:
        changes.append(
            f"Keep {_format_cents(budget)} total, "
            f"max {_format_cents(capped_cap)} per payment"
        )

    if not changes:
        return None

    return Suggestion(
        kind=SuggestionKind.NARROW_MANDATE,
        changes=tuple(changes),
        mandate=replace(
            mandate,
            budget_cents=budget,
            max_per_payment_cents=capped_cap,
            allowed_categories=allowed_categories,
            allowed_merchants=allowed_merchants,
        ),
    )


def _relax_guardrails(
    mandate: Mandate,
    guardrails: Guardrails,
    spent_today_cents: int,
    violated_ids: Sequence[str],
) -> Suggestion | None:
    if not violated_ids or any(
        violation_id not in NUMERIC_GUARDRAIL_IDS
        for violation_id in violated_ids
    ):
        return None

    needed_per_payment = min(
        mandate.max_per_payment_cents
        if mandate.max_per_payment_cents is not None
        else mandate.budget_cents,
        mandate.budget_cents,
    )
    new_max = max(guardrails.max_per_payment_cents, needed_per_payment)
    new_daily = max(
        guardrails.daily_limit_cents,
        spent_today_cents + mandate.budget_cents,
    )

    changes: list[str] = []
    if new_max > guardrails.max_per_payment_cents:
        changes.append(
            f"Raise per-payment limit from "
            f"{_format_cents(guardrails.max_per_payment_cents)} to "
            f"{_format_cents(new_max)}"
        )
    if new_daily > guardrails.daily_limit_cents:
        changes.append(
            f"Raise daily limit from "
            f"{_format_cents(guardrails.daily_limit_cents)} to "
            f"{_format_cents(new_daily)}"
        )
    if not changes:
        return None

    return Suggestion(
        kind=SuggestionKind.RELAX_GUARDRAILS,
        changes=tuple(changes),
        guardrails=replace(
            guardrails,
            max_per_payment_cents=new_max,
            daily_limit_cents=new_daily,
        ),
    )


def verified_repairs(
    mandate: Mandate,
    guardrails: Guardrails,
    *,
    spent_today_cents: int,
    violated_ids: Sequence[str],
) -> tuple[Suggestion, ...]:
    """Return repairs that still prove clean against the guardrails."""
    candidates: list[Suggestion] = []
    narrow = _narrow_mandate(mandate, guardrails, spent_today_cents)
    if narrow is not None:
        candidates.append(narrow)
    relax = _relax_guardrails(
        mandate, guardrails, spent_today_cents, violated_ids
    )
    if relax is not None:
        candidates.append(relax)

    verified: list[Suggestion] = []
    for suggestion in candidates:
        if suggestion.kind == SuggestionKind.NARROW_MANDATE:
            if suggestion.mandate is None:
                continue
            result = prove_mandate(
                suggestion.mandate, guardrails, spent_today_cents
            )
        else:
            if suggestion.guardrails is None:
                continue
            result = prove_mandate(
                mandate, suggestion.guardrails, spent_today_cents
            )
        if result.status == ProofStatus.PROVEN:
            verified.append(suggestion)
    return tuple(verified)


def repairs_for_result(
    mandate: Mandate,
    guardrails: Guardrails,
    *,
    spent_today_cents: int,
    result: ProofResult,
) -> tuple[Suggestion, ...]:
    """Convenience wrapper around a counterexample ProofResult."""
    if result.status != ProofStatus.COUNTEREXAMPLE or result.payment is None:
        return ()
    return verified_repairs(
        mandate,
        guardrails,
        spent_today_cents=spent_today_cents,
        violated_ids=[item.constraint_id for item in result.violated],
    )