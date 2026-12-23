import dataclasses

import pytest

from paypermit.types import (
    Constraint,
    Guardrails,
    In,
    Le,
    Mandate,
    Not,
    Num,
    Payment,
    SpendState,
    Var,
)


def make_payment():
    return Payment(
        merchant_id="merchant_a",
        category="electronics",
        currency="USD",
        amount_cents=15000,
        item_count=1,
    )


def test_payment_and_spend_state_construct():
    payment = make_payment()
    state = SpendState()
    assert payment.amount_cents == 15000
    assert payment.item_count == 1
    assert state.spent_in_task_cents == 0
    assert state.spent_today_cents == 0


def test_mandate_defaults_are_unrestricted():
    mandate = Mandate(budget_cents=30000)
    assert mandate.max_per_payment_cents is None
    assert mandate.allowed_categories is None
    assert mandate.allowed_merchants is None
    assert mandate.currency == "USD"


def test_guardrails_require_money_limits():
    guardrails = Guardrails(max_per_payment_cents=20000, daily_limit_cents=100000)
    assert guardrails.blocked_categories == ()
    assert guardrails.allowed_merchants is None


def test_constraint_ast_builds():
    budget = Constraint(
        id="mandate.budget",
        source="mandate",
        description="task spend stays within budget",
        expr=Le(left=Var("spent_in_task_cents"), right=Num(30000)),
    )
    assert isinstance(budget.expr, Le)
    assert budget.expr.right.value == 30000


def test_not_and_in_are_expressible():
    blocked = Constraint(
        id="guardrail.blocked_category",
        source="guardrail",
        description="category is not blocked",
        expr=Not(operand=In(field="category", values=("gift_cards",))),
    )
    assert blocked.expr.operand.values == ("gift_cards",)


def test_models_are_frozen():
    payment = make_payment()
    with pytest.raises(dataclasses.FrozenInstanceError):
        payment.amount_cents = 1