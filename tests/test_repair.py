import pytest

from paypermit.prover import prove_mandate
from paypermit.repair import repairs_for_result, verified_repairs
from paypermit.types import Guardrails, Mandate, ProofStatus, SuggestionKind


def make_mandate(**overrides) -> Mandate:
    values = {"budget_cents": 100000}
    values.update(overrides)
    return Mandate(**values)


def make_guardrails(**overrides) -> Guardrails:
    values = {"max_per_payment_cents": 20000, "daily_limit_cents": 100000}
    values.update(overrides)
    return Guardrails(**values)


def test_narrow_drops_blocked_categories_and_caps_budget():
    mandate = make_mandate(
        budget_cents=100000,
        allowed_categories=("electronics", "gift_cards"),
    )
    guardrails = make_guardrails(
        max_per_payment_cents=20000,
        daily_limit_cents=50000,
        blocked_categories=("gift_cards",),
    )
    repairs = verified_repairs(
        mandate,
        guardrails,
        spent_today_cents=10000,
        violated_ids=["guardrail.blocked_categories"],
    )
    assert len(repairs) == 1
    repair = repairs[0]
    assert repair.kind == SuggestionKind.NARROW_MANDATE
    assert repair.guardrails is None
    assert repair.mandate is not None
    assert repair.mandate.allowed_categories == ("electronics",)
    assert repair.mandate.budget_cents == 40000
    assert repair.mandate.max_per_payment_cents == 20000


def test_narrow_intersects_allowed_merchants():
    mandate = make_mandate(
        budget_cents=50000,
        allowed_merchants=("merchant_a", "merchant_b"),
    )
    guardrails = make_guardrails(
        max_per_payment_cents=20000,
        daily_limit_cents=100000,
        allowed_merchants=("merchant_a",),
    )
    repairs = verified_repairs(
        mandate,
        guardrails,
        spent_today_cents=0,
        violated_ids=["guardrail.allowed_merchants"],
    )
    assert len(repairs) == 1
    assert repairs[0].kind == SuggestionKind.NARROW_MANDATE
    assert repairs[0].mandate is not None
    assert repairs[0].mandate.allowed_merchants == ("merchant_a",)


def test_narrow_returns_nothing_when_no_categories_remain():
    mandate = make_mandate(
        budget_cents=30000,
        allowed_categories=("gift_cards",),
    )
    guardrails = make_guardrails(blocked_categories=("gift_cards",))
    repairs = verified_repairs(
        mandate,
        guardrails,
        spent_today_cents=0,
        violated_ids=["guardrail.blocked_categories"],
    )
    assert repairs == ()


def test_narrow_is_not_offered_when_daily_budget_is_exhausted():
    mandate = make_mandate(
        budget_cents=30000,
        allowed_categories=("electronics",),
    )
    guardrails = make_guardrails(daily_limit_cents=50000)
    repairs = verified_repairs(
        mandate,
        guardrails,
        spent_today_cents=50000,
        violated_ids=["guardrail.daily_limit"],
    )
    assert all(
        repair.kind != SuggestionKind.NARROW_MANDATE for repair in repairs
    )
    relax = [repair for repair in repairs if repair.kind == SuggestionKind.RELAX_GUARDRAILS]
    assert len(relax) == 1
    assert relax[0].guardrails is not None
    assert relax[0].guardrails.daily_limit_cents == 80000


def test_relax_raises_only_money_limits():
    mandate = make_mandate(budget_cents=50000)
    guardrails = make_guardrails(
        max_per_payment_cents=20000,
        daily_limit_cents=30000,
    )
    repairs = verified_repairs(
        mandate,
        guardrails,
        spent_today_cents=0,
        violated_ids=["guardrail.max_per_payment", "guardrail.daily_limit"],
    )
    relax = [
        repair for repair in repairs if repair.kind == SuggestionKind.RELAX_GUARDRAILS
    ]
    assert len(relax) == 1
    repair = relax[0]
    assert repair.mandate is None
    assert repair.guardrails is not None
    assert repair.guardrails.max_per_payment_cents == 50000
    assert repair.guardrails.daily_limit_cents == 50000
    for suggestion in repairs:
        if suggestion.kind == SuggestionKind.NARROW_MANDATE:
            assert suggestion.mandate is not None
            assert (
                prove_mandate(suggestion.mandate, guardrails).status
                == ProofStatus.PROVEN
            )
        else:
            assert suggestion.guardrails is not None
            assert (
                prove_mandate(mandate, suggestion.guardrails).status
                == ProofStatus.PROVEN
            )


def test_relax_refuses_when_a_category_is_violated():
    mandate = make_mandate(budget_cents=50000)
    guardrails = make_guardrails(
        max_per_payment_cents=20000,
        daily_limit_cents=30000,
        blocked_categories=("gift_cards",),
    )
    repairs = verified_repairs(
        mandate,
        guardrails,
        spent_today_cents=0,
        violated_ids=["guardrail.blocked_categories"],
    )
    assert all(
        repair.kind != SuggestionKind.RELAX_GUARDRAILS for repair in repairs
    )
    for repair in repairs:
        assert repair.kind == SuggestionKind.NARROW_MANDATE
        assert repair.mandate is not None
        assert "gift_cards" not in (repair.mandate.allowed_categories or ())
        assert (
            prove_mandate(repair.mandate, guardrails).status == ProofStatus.PROVEN
        )


def test_relax_refuses_when_a_merchant_is_violated():
    mandate = make_mandate(
        budget_cents=50000,
        allowed_merchants=("merchant_b",),
    )
    guardrails = make_guardrails(
        max_per_payment_cents=20000,
        daily_limit_cents=30000,
        allowed_merchants=("merchant_a",),
    )
    repairs = verified_repairs(
        mandate,
        guardrails,
        spent_today_cents=0,
        violated_ids=["guardrail.allowed_merchants"],
    )
    assert repairs == ()


def test_relax_returns_nothing_when_limits_are_already_enough():
    mandate = make_mandate(
        budget_cents=10000,
        max_per_payment_cents=5000,
    )
    guardrails = make_guardrails(
        max_per_payment_cents=20000,
        daily_limit_cents=100000,
    )
    repairs = verified_repairs(
        mandate,
        guardrails,
        spent_today_cents=0,
        violated_ids=["guardrail.max_per_payment", "guardrail.daily_limit"],
    )
    assert repairs == ()


def test_verified_repairs_drops_suggestions_that_still_fail():
    mandate = make_mandate(budget_cents=100000)
    guardrails = make_guardrails(
        max_per_payment_cents=20000,
        daily_limit_cents=100000,
        currency="EUR",
    )
    repairs = verified_repairs(
        mandate,
        guardrails,
        spent_today_cents=0,
        violated_ids=["guardrail.currency"],
    )
    assert repairs == ()


def test_verified_repairs_can_offer_narrow_and_relax():
    mandate = make_mandate(
        budget_cents=100000,
        max_per_payment_cents=50000,
    )
    guardrails = make_guardrails(
        max_per_payment_cents=20000,
        daily_limit_cents=100000,
    )
    repairs = verified_repairs(
        mandate,
        guardrails,
        spent_today_cents=0,
        violated_ids=["guardrail.max_per_payment"],
    )
    kinds = {repair.kind for repair in repairs}
    assert SuggestionKind.NARROW_MANDATE in kinds
    assert SuggestionKind.RELAX_GUARDRAILS in kinds

    narrow = next(
        repair for repair in repairs if repair.kind == SuggestionKind.NARROW_MANDATE
    )
    relax = next(
        repair for repair in repairs if repair.kind == SuggestionKind.RELAX_GUARDRAILS
    )
    assert narrow.mandate is not None
    assert narrow.mandate.max_per_payment_cents == 20000
    assert relax.guardrails is not None
    assert relax.guardrails.max_per_payment_cents == 50000


def test_relax_refuses_when_violation_mixes_money_and_scope():
    mandate = make_mandate(budget_cents=50000)
    guardrails = make_guardrails(
        max_per_payment_cents=20000,
        daily_limit_cents=30000,
        blocked_categories=("gift_cards",),
    )
    repairs = verified_repairs(
        mandate,
        guardrails,
        spent_today_cents=0,
        violated_ids=["guardrail.max_per_payment", "guardrail.blocked_categories"],
    )
    assert all(
        repair.kind != SuggestionKind.RELAX_GUARDRAILS for repair in repairs
    )
    for repair in repairs:
        assert repair.kind == SuggestionKind.NARROW_MANDATE
        assert repair.mandate is not None
        assert "gift_cards" not in (repair.mandate.allowed_categories or ())
        assert (
            prove_mandate(repair.mandate, guardrails).status == ProofStatus.PROVEN
        )


def test_negative_spend_is_rejected():
    with pytest.raises(ValueError):
        verified_repairs(
            make_mandate(),
            make_guardrails(),
            spent_today_cents=-1,
            violated_ids=[],
        )


def test_repairs_for_result_uses_violated_ids():
    mandate = make_mandate(
        budget_cents=100000,
        max_per_payment_cents=50000,
    )
    guardrails = make_guardrails(
        max_per_payment_cents=20000,
        daily_limit_cents=100000,
    )
    result = prove_mandate(mandate, guardrails)
    assert result.status == ProofStatus.COUNTEREXAMPLE

    repairs = repairs_for_result(
        mandate,
        guardrails,
        spent_today_cents=0,
        result=result,
    )
    assert repairs
    for repair in repairs:
        if repair.kind == SuggestionKind.NARROW_MANDATE:
            assert repair.mandate is not None
            assert prove_mandate(repair.mandate, guardrails).status == ProofStatus.PROVEN
        else:
            assert repair.guardrails is not None
            assert prove_mandate(mandate, repair.guardrails).status == ProofStatus.PROVEN