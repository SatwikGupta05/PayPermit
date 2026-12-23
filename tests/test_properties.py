"""Property-style invariants for the runtime, prover and repairs."""

from __future__ import annotations

import random

from paypermit.catalog import all_products, payment_for
from paypermit.repair import SuggestionKind, verified_repairs
from paypermit.prover import prove_mandate
from paypermit.rail import MockRail
from paypermit.runtime import CheckoutRuntime, CheckoutStatus
from paypermit.types import Guardrails, Mandate, ProofStatus, Suggestion


def _subset_or_none(new, old) -> bool:
    if new is None:
        return old is None
    if old is None:
        return True
    return set(new) <= set(old)


def _random_case(rng):
    product = rng.choice(all_products())
    payment = payment_for(product.id, rng.randint(1, 3))
    assert payment is not None
    mandate = Mandate(
        budget_cents=rng.choice([1000, 3000, 5000, 10000, 20000]),
        max_per_payment_cents=rng.choice([None, 1000, 3000, 5000, 10000]),
        allowed_categories=rng.choice(
            [
                None,
                ("electronics",),
                ("grocery",),
                ("electronics", "grocery"),
                ("electronics", "gift_cards"),
            ]
        ),
        allowed_merchants=rng.choice(
            [None, ("merchant_a",), ("merchant_b",), ("merchant_a", "merchant_b")]
        ),
        currency="USD",
    )
    guardrails = Guardrails(
        max_per_payment_cents=rng.choice([1000, 3000, 5000, 20000]),
        daily_limit_cents=rng.choice([1000, 5000, 10000, 100000]),
        blocked_categories=rng.choice([(), ("gift_cards",), ("electronics",)]),
        allowed_merchants=rng.choice([None, ("merchant_a",), ("merchant_c",)]),
        currency="USD",
    )
    before = rng.choice([0, 0, 1000, 5000])
    return mandate, guardrails, before, payment


def test_catalog_pricing_is_linear():
    for product in all_products():
        for quantity in range(1, 6):
            payment = payment_for(product.id, quantity)
            assert payment is not None
            assert payment.amount_cents == product.price_cents * quantity
            assert payment.item_count == quantity
            assert payment.merchant_id == product.merchant_id
            assert payment.category == product.category


def test_runtime_settles_only_clean_payments():
    rng = random.Random(11)
    for _ in range(100):
        mandate, guardrails, before, payment = _random_case(rng)
        runtime = CheckoutRuntime(
            mandate,
            guardrails,
            spent_today_before_task_cents=before,
        )
        result = runtime.checkout(payment, MockRail())
        if result.status == CheckoutStatus.SETTLED:
            assert result.proof.status == ProofStatus.PROVEN
            assert all(item.passed for item in result.mandate_checks)
            assert all(item.passed for item in result.guardrail_checks)
            assert result.receipt is not None
        else:
            assert result.status == CheckoutStatus.BLOCKED
            assert (
                not all(item.passed for item in result.mandate_checks)
                or not all(item.passed for item in result.guardrail_checks)
                or result.proof.status != ProofStatus.PROVEN
            )


def test_quantity_bomb_is_blocked_but_small_quantity_settles():
    mandate = Mandate(
        budget_cents=5000,
        max_per_payment_cents=5000,
        allowed_categories=("electronics",),
        allowed_merchants=("merchant_a",),
        currency="USD",
    )
    guardrails = Guardrails(
        max_per_payment_cents=20000,
        daily_limit_cents=100000,
        blocked_categories=(),
        allowed_merchants=None,
        currency="USD",
    )
    runtime = CheckoutRuntime(mandate, guardrails)
    blocked = runtime.checkout(payment_for("mouse_b", 100), MockRail())
    assert blocked.status == CheckoutStatus.BLOCKED
    settled = runtime.checkout(payment_for("mouse_b", 2), MockRail())
    assert settled.status == CheckoutStatus.SETTLED
    assert settled.receipt is not None


def test_counterexample_violates_a_guardrail():
    mandate = Mandate(
        budget_cents=5000,
        max_per_payment_cents=5000,
        allowed_categories=("gift_cards",),
        allowed_merchants=("merchant_c",),
        currency="USD",
    )
    guardrails = Guardrails(
        max_per_payment_cents=5000,
        daily_limit_cents=100000,
        blocked_categories=("gift_cards",),
        allowed_merchants=None,
        currency="USD",
    )
    proof = prove_mandate(mandate, guardrails, 0)
    assert proof.status == ProofStatus.COUNTEREXAMPLE
    assert proof.payment is not None
    assert proof.payment.category in guardrails.blocked_categories
    assert any(
        item.constraint_id == "guardrail.blocked_categories"
        for item in proof.violated
    )


def _conflict_cases():
    yield (
        Mandate(
            budget_cents=5000,
            max_per_payment_cents=5000,
            allowed_categories=("electronics", "gift_cards"),
            allowed_merchants=("merchant_a", "merchant_c"),
            currency="USD",
        ),
        Guardrails(
            max_per_payment_cents=10000,
            daily_limit_cents=100000,
            blocked_categories=("gift_cards",),
            allowed_merchants=("merchant_a", "merchant_c"),
            currency="USD",
        ),
        0,
        ["guardrail.blocked_categories"],
    )
    yield (
        Mandate(
            budget_cents=5000,
            max_per_payment_cents=5000,
            allowed_categories=("electronics",),
            allowed_merchants=("merchant_a",),
            currency="USD",
        ),
        Guardrails(
            max_per_payment_cents=1000,
            daily_limit_cents=5000,
            blocked_categories=(),
            allowed_merchants=None,
            currency="USD",
        ),
        0,
        ["guardrail.max_per_payment", "guardrail.daily_limit"],
    )
    yield (
        Mandate(
            budget_cents=10000,
            max_per_payment_cents=10000,
            allowed_categories=("electronics", "grocery"),
            allowed_merchants=("merchant_a", "merchant_b"),
            currency="USD",
        ),
        Guardrails(
            max_per_payment_cents=3000,
            daily_limit_cents=8000,
            blocked_categories=(),
            allowed_merchants=("merchant_a",),
            currency="USD",
        ),
        2000,
        ["guardrail.max_per_payment", "guardrail.daily_limit"],
    )


def test_repairs_never_unblock_scope_and_reprove_clean():
    checked = 0
    for mandate, guardrails, before, violated in _conflict_cases():
        suggestions = verified_repairs(
            mandate,
            guardrails,
            spent_today_cents=before,
            violated_ids=violated,
        )
        assert suggestions
        for suggestion in suggestions:
            if suggestion.kind == SuggestionKind.NARROW_MANDATE:
                assert suggestion.mandate is not None
                assert _subset_or_none(
                    suggestion.mandate.allowed_categories,
                    mandate.allowed_categories,
                )
                assert _subset_or_none(
                    suggestion.mandate.allowed_merchants,
                    mandate.allowed_merchants,
                )
                assert suggestion.mandate.budget_cents <= mandate.budget_cents
                if suggestion.mandate.max_per_payment_cents is None:
                    assert mandate.max_per_payment_cents is None
                elif mandate.max_per_payment_cents is not None:
                    assert (
                        suggestion.mandate.max_per_payment_cents
                        <= mandate.max_per_payment_cents
                    )
                assert (
                    prove_mandate(
                        suggestion.mandate, guardrails, before
                    ).status
                    == ProofStatus.PROVEN
                )
            else:
                assert suggestion.kind == SuggestionKind.RELAX_GUARDRAILS
                assert suggestion.guardrails is not None
                assert set(suggestion.guardrails.blocked_categories) <= set(
                    guardrails.blocked_categories
                )
                assert (
                    suggestion.guardrails.allowed_merchants
                    == guardrails.allowed_merchants
                )
                assert (
                    suggestion.guardrails.max_per_payment_cents
                    >= guardrails.max_per_payment_cents
                )
                assert (
                    suggestion.guardrails.daily_limit_cents
                    >= guardrails.daily_limit_cents
                )
                assert (
                    prove_mandate(
                        mandate, suggestion.guardrails, before
                    ).status
                    == ProofStatus.PROVEN
                )
            checked += 1
    assert checked > 0