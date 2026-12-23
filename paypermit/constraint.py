"""Builders for the constraint AST defined in types.py."""

from __future__ import annotations

from .types import Add, BoolExpr, In, Le, Not, Num, NumExpr, NumVar, SymVar, Var


def num(value: int) -> Num:
    """Numeric literal."""
    return Num(value=value)


def var(name: NumVar) -> Var:
    """Reference to a numeric field of the payment or spend state."""
    return Var(name=name)


def add(left: NumExpr, right: NumExpr) -> Add:
    """Numeric addition."""
    return Add(left=left, right=right)


def le(left: NumExpr, right: NumExpr) -> Le:
    """Less-than-or-equal comparison."""
    return Le(left=left, right=right)


def one_of(field: SymVar, values: tuple[str, ...] | list[str]) -> In:
    """Membership test on a symbolic field (merchant, category, currency)."""
    return In(field=field, values=tuple(values))


def not_(operand: BoolExpr) -> Not:
    """Logical negation."""
    return Not(operand=operand)