"""Z3 proof that a mandate is a subset of the guardrails.

The prover takes two lists of constraints: what the mandate allows and what the
guardrails allow. It proves unsat(mandate and not guardrails). If that is sat,
the model is a concrete counterexample payment plus the guardrails it violates.
"""

from __future__ import annotations

from typing import Mapping, Sequence

import z3

from .constraint import add, le, num, one_of, var
from .evaluate import check as check_constraints
from .types import (
    Add,
    BoolExpr,
    Constraint,
    CATEGORIES,
    In,
    Le,
    Mandate,
    Not,
    Num,
    NumExpr,
    Payment,
    ProofResult,
    ProofStatus,
    SpendState,
    Var,
)


UNKNOWN_MERCHANT = "<any-other-merchant>"
UNKNOWN_CATEGORY = "<any-other-category>"
UNKNOWN_CURRENCY = "<any-other-currency>"


def _collect_symbols(
    expr: BoolExpr,
    merchants: set[str],
    categories: set[str],
    currencies: set[str],
) -> None:
    if isinstance(expr, In):
        if expr.field == "merchant_id":
            merchants.update(expr.values)
        elif expr.field == "category":
            categories.update(expr.values)
        elif expr.field == "currency":
            currencies.update(expr.values)
    elif isinstance(expr, Not):
        _collect_symbols(expr.operand, merchants, categories, currencies)


def _build_universes(constraints: Sequence[Constraint]) -> dict[str, tuple[str, ...]]:
    merchants: set[str] = set()
    categories: set[str] = set()
    currencies: set[str] = set()
    for constraint in constraints:
        _collect_symbols(constraint.expr, merchants, categories, currencies)
    return {
        "merchant_id": tuple(sorted(merchants)) + (UNKNOWN_MERCHANT,),
        "category": tuple(sorted(set(CATEGORIES) | categories)) + (UNKNOWN_CATEGORY,),
        "currency": tuple(sorted(currencies)) + (UNKNOWN_CURRENCY,),
    }


def _new_symbols() -> tuple[dict[str, z3.ArithRef], dict[str, z3.ArithRef]]:
    nums = {
        "amount_cents": z3.Int("amount_cents"),
        "item_count": z3.Int("item_count"),
        "spent_in_task_cents": z3.Int("spent_in_task_cents"),
        "spent_today_cents": z3.Int("spent_today_cents"),
    }
    syms = {
        "merchant_id": z3.Int("merchant_id"),
        "category": z3.Int("category"),
        "currency": z3.Int("currency"),
    }
    return nums, syms


def _encode_num(expr: NumExpr, nums: Mapping[str, z3.ArithRef]) -> z3.ArithRef:
    if isinstance(expr, Num):
        return z3.IntVal(expr.value)
    if isinstance(expr, Var):
        return nums[expr.name]
    if isinstance(expr, Add):
        return _encode_num(expr.left, nums) + _encode_num(expr.right, nums)
    raise TypeError(f"not a numeric expression: {expr!r}")


def _encode_bool(
    expr: BoolExpr,
    nums: Mapping[str, z3.ArithRef],
    syms: Mapping[str, z3.ArithRef],
    universes: Mapping[str, tuple[str, ...]],
) -> z3.BoolRef:
    if isinstance(expr, Le):
        return _encode_num(expr.left, nums) <= _encode_num(expr.right, nums)
    if isinstance(expr, In):
        universe = universes[expr.field]
        options = [
            syms[expr.field] == index
            for index, value in enumerate(universe)
            if value in expr.values
        ]
        if not options:
            return z3.BoolVal(False)
        return z3.Or(*options)
    if isinstance(expr, Not):
        return z3.Not(_encode_bool(expr.operand, nums, syms, universes))
    raise TypeError(f"not a boolean expression: {expr!r}")


def _model_int(model: z3.ModelRef, var: z3.ArithRef) -> int:
    return model.eval(var, model_completion=True).as_long()


def _payment_from_model(
    model: z3.ModelRef,
    nums: Mapping[str, z3.ArithRef],
    syms: Mapping[str, z3.ArithRef],
    universes: Mapping[str, tuple[str, ...]],
) -> Payment:
    return Payment(
        merchant_id=universes["merchant_id"][_model_int(model, syms["merchant_id"])],
        category=universes["category"][_model_int(model, syms["category"])],
        currency=universes["currency"][_model_int(model, syms["currency"])],
        amount_cents=_model_int(model, nums["amount_cents"]),
        item_count=_model_int(model, nums["item_count"]),
    )


def _state_from_model(
    model: z3.ModelRef,
    nums: Mapping[str, z3.ArithRef],
) -> SpendState:
    return SpendState(
        spent_in_task_cents=_model_int(model, nums["spent_in_task_cents"]),
        spent_today_cents=_model_int(model, nums["spent_today_cents"]),
    )


def mandate_constraints(mandate: Mandate) -> list[Constraint]:
    """Turn a Mandate into constraints over a payment and the spend state."""
    constraints = [
        Constraint(
            id="mandate.budget_amount",
            source="mandate",
            description="payment within the task budget",
            expr=le(var("amount_cents"), num(mandate.budget_cents)),
        ),
        Constraint(
            id="mandate.budget_total",
            source="mandate",
            description="task spend within the task budget",
            expr=le(
                add(var("spent_in_task_cents"), var("amount_cents")),
                num(mandate.budget_cents),
            ),
        ),
    ]
    if mandate.max_per_payment_cents is not None:
        constraints.append(
            Constraint(
                id="mandate.max_per_payment",
                source="mandate",
                description="per-payment cap from the mandate",
                expr=le(var("amount_cents"), num(mandate.max_per_payment_cents)),
            )
        )
    if mandate.allowed_categories is not None:
        constraints.append(
            Constraint(
                id="mandate.allowed_categories",
                source="mandate",
                description="category allowed by the mandate",
                expr=one_of("category", mandate.allowed_categories),
            )
        )
    if mandate.allowed_merchants is not None:
        constraints.append(
            Constraint(
                id="mandate.allowed_merchants",
                source="mandate",
                description="merchant allowed by the mandate",
                expr=one_of("merchant_id", mandate.allowed_merchants),
            )
        )
    constraints.append(
        Constraint(
            id="mandate.currency",
            source="mandate",
            description="mandate currency",
            expr=one_of("currency", (mandate.currency,)),
        )
    )
    return constraints


def guardrail_constraints(guardrails: Guardrails) -> list[Constraint]:
    """Turn Guardrails into constraints over a payment and the spend state."""
    constraints = [
        Constraint(
            id="guardrail.max_per_payment",
            source="guardrail",
            description="per-payment limit",
            expr=le(var("amount_cents"), num(guardrails.max_per_payment_cents)),
        ),
        Constraint(
            id="guardrail.daily_limit",
            source="guardrail",
            description="daily limit including prior spend",
            expr=le(
                add(var("spent_today_cents"), var("amount_cents")),
                num(guardrails.daily_limit_cents),
            ),
        ),
        Constraint(
            id="guardrail.currency",
            source="guardrail",
            description="guardrail currency",
            expr=one_of("currency", (guardrails.currency,)),
        ),
    ]
    if guardrails.blocked_categories:
        constraints.append(
            Constraint(
                id="guardrail.blocked_categories",
                source="guardrail",
                description="category is not blocked",
                expr=Not(one_of("category", guardrails.blocked_categories)),
            )
        )
    if guardrails.allowed_merchants is not None:
        constraints.append(
            Constraint(
                id="guardrail.allowed_merchants",
                source="guardrail",
                description="merchant is allowed",
                expr=one_of("merchant_id", guardrails.allowed_merchants),
            )
        )
    return constraints


def prove_constraints(
    mandate_cons: Sequence[Constraint],
    guardrail_cons: Sequence[Constraint],
    spent_today_before_task_cents: int = 0,
) -> ProofResult:
    """Prove mandate_cons is a subset of guardrail_cons.

    Returns a counterexample payment and the violated guardrails when the
    subset does not hold, and ProofStatus.PROVEN when it does.
    """
    if spent_today_before_task_cents < 0:
        raise ValueError("spent_today_before_task_cents must be non-negative")
    if not guardrail_cons:
        return ProofResult(status=ProofStatus.PROVEN)

    universes = _build_universes([*mandate_cons, *guardrail_cons])
    nums, syms = _new_symbols()
    solver = z3.Solver()

    solver.add(
        nums["amount_cents"] >= 1,
        nums["item_count"] >= 1,
        nums["spent_in_task_cents"] >= 0,
        nums["spent_today_cents"]
        == nums["spent_in_task_cents"] + spent_today_before_task_cents,
    )
    for name, universe in universes.items():
        solver.add(syms[name] >= 0, syms[name] <= len(universe) - 1)

    for constraint in mandate_cons:
        solver.add(_encode_bool(constraint.expr, nums, syms, universes))
    solver.add(
        z3.Not(
            z3.And(
                *(
                    _encode_bool(constraint.expr, nums, syms, universes)
                    for constraint in guardrail_cons
                )
            )
        )
    )

    result = solver.check()
    if result == z3.unsat:
        return ProofResult(status=ProofStatus.PROVEN)
    if result == z3.unknown:
        raise RuntimeError("Z3 returned unknown")
    if result != z3.sat:
        raise RuntimeError(f"unexpected Z3 result: {result}")

    model = solver.model()
    payment = _payment_from_model(model, nums, syms, universes)
    state = _state_from_model(model, nums)
    violated = tuple(
        item
        for item in check_constraints(guardrail_cons, payment, state)
        if not item.passed
    )
    return ProofResult(
        status=ProofStatus.COUNTEREXAMPLE,
        payment=payment,
        state=state,
        violated=violated,
    )


def prove_mandate(
    mandate: Mandate,
    guardrails: Guardrails,
    spent_today_before_task_cents: int = 0,
) -> ProofResult:
    """Prove a Mandate is a subset of Guardrails."""
    return prove_constraints(
        mandate_constraints(mandate),
        guardrail_constraints(guardrails),
        spent_today_before_task_cents,
    )