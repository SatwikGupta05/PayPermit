"""Core value types for PayPermit.

This module only describes data. The evaluator and the prover are separate
modules and consume these types without changing them.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Literal


NumVar = Literal[
    "amount_cents",
    "item_count",
    "spent_in_task_cents",
    "spent_today_cents",
]

SymVar = Literal["merchant_id", "category", "currency"]

# Closed category universe. The prover maps these to integers, so this list
# must stay complete and stable for the soundness argument to hold.
CATEGORIES: tuple[str, ...] = (
    "electronics",
    "grocery",
    "gift_cards",
    "travel",
    "fuel",
    "other",
)

ConstraintSource = Literal["mandate", "guardrail"]


@dataclass(frozen=True)
class Num:
    value: int


@dataclass(frozen=True)
class Var:
    name: NumVar


@dataclass(frozen=True)
class Add:
    left: NumExpr
    right: NumExpr


NumExpr = Num | Var | Add


@dataclass(frozen=True)
class Le:
    left: NumExpr
    right: NumExpr


@dataclass(frozen=True)
class In:
    field: SymVar
    values: tuple[str, ...]


@dataclass(frozen=True)
class Not:
    operand: BoolExpr


BoolExpr = Le | In | Not


@dataclass(frozen=True)
class Constraint:
    id: str
    source: ConstraintSource
    description: str
    expr: BoolExpr


@dataclass(frozen=True)
class Payment:
    merchant_id: str
    category: str
    currency: str
    amount_cents: int
    item_count: int


@dataclass(frozen=True)
class SpendState:
    spent_in_task_cents: int = 0
    spent_today_cents: int = 0


@dataclass(frozen=True)
class Mandate:
    budget_cents: int
    max_per_payment_cents: int | None = None
    allowed_categories: tuple[str, ...] | None = None
    allowed_merchants: tuple[str, ...] | None = None
    currency: str = "USD"


@dataclass(frozen=True)
class Guardrails:
    max_per_payment_cents: int
    daily_limit_cents: int
    blocked_categories: tuple[str, ...] = ()
    allowed_merchants: tuple[str, ...] | None = None
    currency: str = "USD"


class ProofStatus(str, Enum):
    PROVEN = "proven"
    COUNTEREXAMPLE = "counterexample"


@dataclass(frozen=True)
class CheckResult:
    constraint_id: str
    source: ConstraintSource
    description: str
    passed: bool


class SuggestionKind(str, Enum):
    NARROW_MANDATE = "narrow-mandate"
    RELAX_GUARDRAILS = "relax-guardrails"


@dataclass(frozen=True)
class ProofResult:
    status: ProofStatus
    payment: Payment | None = None
    state: SpendState | None = None
    violated: tuple[CheckResult, ...] = ()


@dataclass(frozen=True)
class Suggestion:
    kind: SuggestionKind
    changes: tuple[str, ...]
    mandate: Mandate | None = None
    guardrails: Guardrails | None = None