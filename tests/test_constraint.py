import pytest

from paypermit.constraint import add, le, not_, num, one_of, var
from paypermit.evaluate import check, eval_bool, eval_num
from paypermit.types import Add, Constraint, Payment, SpendState, Var


def make_payment(
    amount: int = 15000,
    merchant: str = "merchant_a",
    category: str = "electronics",
    item_count: int = 1,
) -> Payment:
    return Payment(
        merchant_id=merchant,
        category=category,
        currency="USD",
        amount_cents=amount,
        item_count=item_count,
    )


def make_state(spent_in_task: int = 0, spent_today: int = 0) -> SpendState:
    return SpendState(
        spent_in_task_cents=spent_in_task,
        spent_today_cents=spent_today,
    )


def test_builders_produce_expected_nodes():
    expr = add(var("amount_cents"), num(100))
    assert isinstance(expr, Add)
    assert isinstance(expr.left, Var)
    assert isinstance(expr.right, type(num(0)))


def test_eval_num_supports_literal_variable_and_addition():
    env = {"amount_cents": 15000, "item_count": 2}
    assert eval_num(num(100), env) == 100
    assert eval_num(var("amount_cents"), env) == 15000
    assert eval_num(add(num(100), var("amount_cents")), env) == 15100


def test_eval_num_supports_nested_addition():
    expr = add(add(num(1), var("amount_cents")), num(2))
    assert eval_num(expr, {"amount_cents": 10}) == 13


def test_eval_num_missing_variable_raises():
    with pytest.raises(KeyError):
        eval_num(var("spent_in_task_cents"), {"amount_cents": 1})


def test_eval_bool_less_than_or_equal_boundary():
    assert eval_bool(le(num(20000), num(20000)), {}) is True
    assert eval_bool(le(num(20001), num(20000)), {}) is False


def test_eval_bool_with_variables():
    expr = le(var("spent_today_cents"), num(25000))
    assert eval_bool(expr, {"spent_today_cents": 25000}) is True
    assert eval_bool(expr, {"spent_today_cents": 25001}) is False


def test_eval_bool_in_membership():
    expr = one_of("category", ("electronics", "grocery"))
    assert eval_bool(expr, {"category": "electronics"}) is True
    assert eval_bool(expr, {"category": "gift_cards"}) is False


def test_eval_bool_not():
    expr = not_(one_of("category", ("gift_cards",)))
    assert eval_bool(expr, {"category": "electronics"}) is True
    assert eval_bool(expr, {"category": "gift_cards"}) is False


def test_check_returns_one_result_per_constraint_in_order():
    constraints = [
        Constraint(
            id="mandate.amount",
            source="mandate",
            description="amount within budget",
            expr=le(var("amount_cents"), num(30000)),
        ),
        Constraint(
            id="guardrail.category",
            source="guardrail",
            description="category allowed",
            expr=one_of("category", ("electronics",)),
        ),
    ]
    results = check(constraints, make_payment(), make_state())
    assert [result.constraint_id for result in results] == [
        "mandate.amount",
        "guardrail.category",
    ]
    assert all(result.passed for result in results)
    assert results[0].source == "mandate"
    assert results[1].source == "guardrail"
    assert results[0].description == "amount within budget"


def test_check_reports_failure():
    constraints = [
        Constraint(
            id="mandate.amount",
            source="mandate",
            description="amount within budget",
            expr=le(var("amount_cents"), num(10000)),
        ),
    ]
    results = check(constraints, make_payment(amount=15000), make_state())
    assert results[0].passed is False


def test_check_denies_merchant_not_in_allowlist():
    constraints = [
        Constraint(
            id="guardrail.merchant",
            source="guardrail",
            description="merchant allowed",
            expr=one_of("merchant_id", ("merchant_a",)),
        ),
    ]
    results = check(constraints, make_payment(merchant="merchant_b"), make_state())
    assert results[0].passed is False


def test_check_empty_returns_empty_list():
    assert check([], make_payment(), make_state()) == []