"""Concrete evaluation of the constraint AST.

This is the fast per-payment path. The symbolic prover is a separate module and
must agree with it on every input; that agreement is tested with the prover.
"""

from __future__ import annotations

from typing import Mapping, Sequence

from .types import (
    Add,
    BoolExpr,
    CheckResult,
    Constraint,
    In,
    Le,
    Not,
    Num,
    NumExpr,
    Payment,
    SpendState,
    Var,
)


def _env(payment: Payment, state: SpendState) -> dict[str, object]:
    return {
        "amount_cents": payment.amount_cents,
        "item_count": payment.item_count,
        "spent_in_task_cents": state.spent_in_task_cents,
        "spent_today_cents": state.spent_today_cents,
        "merchant_id": payment.merchant_id,
        "category": payment.category,
        "currency": payment.currency,
    }


def eval_num(expr: NumExpr, env: Mapping[str, int]) -> int:
    """Evaluate a numeric expression against the environment."""
    if isinstance(expr, Num):
        return expr.value
    if isinstance(expr, Var):
        return env[expr.name]
    if isinstance(expr, Add):
        return eval_num(expr.left, env) + eval_num(expr.right, env)
    raise TypeError(f"not a numeric expression: {expr!r}")


def eval_bool(expr: BoolExpr, env: Mapping[str, object]) -> bool:
    """Evaluate a boolean expression against the environment."""
    if isinstance(expr, Le):
        return eval_num(expr.left, env) <= eval_num(expr.right, env)
    if isinstance(expr, In):
        return env[expr.field] in expr.values
    if isinstance(expr, Not):
        return not eval_bool(expr.operand, env)
    raise TypeError(f"not a boolean expression: {expr!r}")


def check(
    constraints: Sequence[Constraint],
    payment: Payment,
    state: SpendState,
) -> list[CheckResult]:
    """Evaluate constraints in order, one result per constraint."""
    env = _env(payment, state)
    return [
        CheckResult(
            constraint_id=constraint.id,
            source=constraint.source,
            description=constraint.description,
            passed=eval_bool(constraint.expr, env),
        )
        for constraint in constraints
    ]