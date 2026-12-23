"""Mock payment rail. Records receipts in simulation; moves no money."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from .types import Payment


@dataclass(frozen=True)
class PaymentReceipt:
    receipt_id: str
    payment: Payment
    amount_cents: int


class PaymentRail(Protocol):
    def pay(self, payment: Payment) -> PaymentReceipt: ...


class MockRail:
    def __init__(self) -> None:
        self._receipts: list[PaymentReceipt] = []
        self._next_id = 1

    def pay(self, payment: Payment) -> PaymentReceipt:
        receipt = PaymentReceipt(
            receipt_id=f"mock_{self._next_id}",
            payment=payment,
            amount_cents=payment.amount_cents,
        )
        self._next_id += 1
        self._receipts.append(receipt)
        return receipt

    def receipts(self) -> tuple[PaymentReceipt, ...]:
        return tuple(self._receipts)

    def reset(self) -> None:
        self._receipts.clear()
        self._next_id = 1