"""PayPermit: a spending firewall between AI agents and PayPal."""

from .types import (
    CATEGORIES,
    Constraint,
    Guardrails,
    Mandate,
    Payment,
    ProofResult,
    SpendState,
)

__version__ = "0.1.0"

__all__ = [
    "CATEGORIES",
    "Constraint",
    "Guardrails",
    "Mandate",
    "Payment",
    "ProofResult",
    "SpendState",
]