import pytest

from paypermit.evaluate import check
from paypermit.prover import (
    guardrail_constraints,
    mandate_constraints,
    prove_mandate,
)
from paypermit.types import Guardrails, Mandate, ProofStatus


def make_mandate(**overrides) -> Mandate:
    values = {"budget_cents": 30000}
    values.update(overrides)
    return Mandate(**values)


def make_guardrails(**overrides) -> Guardrails:
    values = {"max_per_payment_cents": 20000, "daily_limit_cents": 100000}
    values.update(overrides)
    return Guardrails(**values)


def test_proven_when_mandate_is_stricter_than_guardrails():
    result = prove_mandate(
        make_mandate(
            budget_cents=20000,
            max_per_payment_cents=15000,
            allowed_categories=("electronics", "grocery"),
            allowed_merchants=("merchant_a",),
        ),
        make_guardrails(
            max_per_payment_cents=20000,
            daily_limit_cents=100000,
            blocked_categories=("gift_cards", "travel"),
        ),
    )
    assert result.status == ProofStatus.PROVEN
    assert result.payment is None
    assert result.state is None
    assert result.violated == ()


def test_proven_with_prior_spend_inside_daily_limit():
    result = prove_mandate(
        make_mandate(
            budget_cents=20000,
            max_per_payment_cents=15000,
            allowed_categories=("electronics", "grocery"),
            allowed_merchants=("merchant_a",),
        ),
        make_guardrails(
            max_per_payment_cents=20000,
            daily_limit_cents=100000,
            blocked_categories=("gift_cards", "travel"),
        ),
        spent_today_before_task_cents=50000,
    )
    assert result.status == ProofStatus.PROVEN


def test_counterexample_when_mandate_allows_blocked_category():
    mandate = make_mandate(
        budget_cents=30000,
        max_per_payment_cents=20000,
        allowed_categories=("gift_cards",),
        allowed_merchants=("merchant_a",),
    )
    guardrails = make_guardrails(
        max_per_payment_cents=20000,
        daily_limit_cents=100000,
        blocked_categories=("gift_cards",),
    )
    result = prove_mandate(mandate, guardrails)
    assert result.status == ProofStatus.COUNTEREXAMPLE
    assert result.payment is not None
    assert result.state is not None
    assert result.payment.category == "gift_cards"
    assert [item.constraint_id for item in result.violated] == [
        "guardrail.blocked_categories"
    ]


def test_counterexample_for_merchant_outside_allowlist():
    mandate = make_mandate(
        budget_cents=30000,
        max_per_payment_cents=20000,
        allowed_categories=("electronics",),
        allowed_merchants=("merchant_b",),
    )
    guardrails = make_guardrails(
        max_per_payment_cents=1000000,
        daily_limit_cents=1000000,
        allowed_merchants=("merchant_a",),
    )
    result = prove_mandate(mandate, guardrails)
    assert result.status == ProofStatus.COUNTEREXAMPLE
    assert result.payment is not None
    assert result.payment.merchant_id == "merchant_b"
    assert "guardrail.allowed_merchants" in [
        item.constraint_id for item in result.violated
    ]


def test_counterexample_when_daily_limit_is_exceeded():
    mandate = make_mandate(
        budget_cents=100000,
        max_per_payment_cents=20000,
        allowed_categories=("electronics",),
        allowed_merchants=("merchant_a",),
    )
    guardrails = make_guardrails(
        max_per_payment_cents=20000,
        daily_limit_cents=15000,
    )
    result = prove_mandate(mandate, guardrails)
    assert result.status == ProofStatus.COUNTEREXAMPLE
    assert result.payment is not None
    assert result.state is not None
    assert result.state.spent_today_cents == result.state.spent_in_task_cents
    assert result.state.spent_today_cents + result.payment.amount_cents > 15000
    assert result.payment.amount_cents <= 20000
    assert "guardrail.daily_limit" in [
        item.constraint_id for item in result.violated
    ]


def test_counterexample_includes_prior_spend_in_daily_total():
    mandate = make_mandate(
        budget_cents=100000,
        max_per_payment_cents=20000,
        allowed_categories=("electronics",),
        allowed_merchants=("merchant_a",),
    )
    guardrails = make_guardrails(
        max_per_payment_cents=20000,
        daily_limit_cents=25000,
    )
    result = prove_mandate(mandate, guardrails, spent_today_before_task_cents=20000)
    assert result.status == ProofStatus.COUNTEREXAMPLE
    assert result.payment is not None
    assert result.state is not None
    assert result.state.spent_today_cents == (
        result.state.spent_in_task_cents + 20000
    )
    assert result.state.spent_today_cents + result.payment.amount_cents > 25000
    assert result.payment.amount_cents <= 20000
    assert "guardrail.daily_limit" in [
        item.constraint_id for item in result.violated
    ]


def test_counterexample_for_maximum_per_payment_limit():
    mandate = make_mandate(
        budget_cents=100000,
        max_per_payment_cents=30000,
    )
    guardrails = make_guardrails(max_per_payment_cents=20000)
    result = prove_mandate(mandate, guardrails)
    assert result.status == ProofStatus.COUNTEREXAMPLE
    assert result.payment is not None
    assert 20000 < result.payment.amount_cents <= 30000
    assert "guardrail.max_per_payment" in [
        item.constraint_id for item in result.violated
    ]


def test_currency_mismatch_produces_counterexample():
    mandate = make_mandate(budget_cents=30000)
    guardrails = make_guardrails(currency="EUR")
    result = prove_mandate(mandate, guardrails)
    assert result.status == ProofStatus.COUNTEREXAMPLE
    assert result.payment is not None
    assert result.payment.currency == "USD"
    assert "guardrail.currency" in [
        item.constraint_id for item in result.violated
    ]


def test_category_outside_closed_list_is_handled():
    result = prove_mandate(
        make_mandate(
            budget_cents=30000,
            max_per_payment_cents=20000,
            allowed_categories=("books",),
        ),
        make_guardrails(
            max_per_payment_cents=20000,
            daily_limit_cents=100000,
            blocked_categories=("gift_cards",),
        ),
    )
    assert result.status == ProofStatus.PROVEN


def test_negative_prior_spend_is_rejected():
    with pytest.raises(ValueError):
        prove_mandate(make_mandate(), make_guardrails(), -1)


ROUND_TRIP_CASES = [
    (
        make_mandate(
            budget_cents=30000,
            allowed_categories=("gift_cards",),
            allowed_merchants=("merchant_a",),
        ),
        make_guardrails(blocked_categories=("gift_cards",)),
        0,
    ),
    (
        make_mandate(
            budget_cents=100000,
            max_per_payment_cents=20000,
            allowed_categories=("electronics",),
            allowed_merchants=("merchant_a",),
        ),
        make_guardrails(
            max_per_payment_cents=20000,
            daily_limit_cents=15000,
        ),
        0,
    ),
    (
        make_mandate(
            budget_cents=100000,
            max_per_payment_cents=20000,
            allowed_categories=("electronics",),
            allowed_merchants=("merchant_a",),
        ),
        make_guardrails(
            max_per_payment_cents=20000,
            daily_limit_cents=25000,
        ),
        20000,
    ),
    (
        make_mandate(budget_cents=100000, max_per_payment_cents=30000),
        make_guardrails(max_per_payment_cents=20000),
        0,
    ),
]


@pytest.mark.parametrize("mandate,guardrails,spent_before", ROUND_TRIP_CASES)
def test_every_counterexample_round_trips_through_the_evaluator(
    mandate, guardrails, spent_before
):
    result = prove_mandate(mandate, guardrails, spent_before)
    if result.status == ProofStatus.PROVEN:
        pytest.skip("case is proven; nothing to round-trip")

    assert result.payment is not None
    assert result.state is not None

    expected_violations = tuple(
        item
        for item in check(
            guardrail_constraints(guardrails), result.payment, result.state
        )
        if not item.passed
    )
    assert result.violated == expected_violations

    mandate_violations = [
        item
        for item in check(
            mandate_constraints(mandate), result.payment, result.state
        )
        if not item.passed
    ]
    assert mandate_violations == []