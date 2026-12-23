"""Guarded checkout with reservations and policy re-proofing.

The runtime owns the task spend and active reservations. It proves the mandate
against the guardrails before it will take money, checks each payment against
both, reserves the amount before calling the rail, and releases the reservation
if the rail call fails. A reservation counts against the remaining daily budget
while it is open, so two near-limit payments cannot both pass.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass
from enum import Enum

from .evaluate import check
from .prover import (
    guardrail_constraints,
    mandate_constraints,
    prove_mandate,
)
from .repair import verified_repairs
from .rail import PaymentReceipt, PaymentRail
from .types import (
    CheckResult,
    Guardrails,
    Mandate,
    Payment,
    ProofResult,
    ProofStatus,
    SpendState,
    Suggestion,
)


class CheckoutStatus(str, Enum):
    SETTLED = "settled"
    BLOCKED = "blocked"


@dataclass(frozen=True)
class CheckoutResult:
    status: CheckoutStatus
    payment: Payment
    proof: ProofResult
    mandate_checks: tuple[CheckResult, ...]
    guardrail_checks: tuple[CheckResult, ...]
    reason: str | None
    receipt: PaymentReceipt | None = None
    new_state: SpendState | None = None
    repairs: tuple[Suggestion, ...] = ()


@dataclass(frozen=True)
class Reservation:
    reservation_id: str
    payment: Payment
    amount_cents: int


class CheckoutRuntime:
    def __init__(
        self,
        mandate: Mandate,
        guardrails: Guardrails,
        *,
        spent_today_before_task_cents: int = 0,
    ) -> None:
        if spent_today_before_task_cents < 0:
            raise ValueError("spent_today_before_task_cents must be non-negative")
        self._mandate = mandate
        self._guardrails = guardrails
        self._before_today = spent_today_before_task_cents
        self._spent_in_task = 0
        self._reserved_cents = 0
        self._reservations: dict[str, Reservation] = {}
        self._lock = threading.Lock()
        self._proof = prove_mandate(mandate, guardrails, self._before_today)
        self._policy_key = (mandate, guardrails)
        self._next_reservation_id = 1

    @property
    def spent_in_task_cents(self) -> int:
        with self._lock:
            return self._spent_in_task

    @property
    def spent_today_cents(self) -> int:
        with self._lock:
            return self._before_today + self._spent_in_task

    @property
    def reserved_cents(self) -> int:
        with self._lock:
            return self._reserved_cents

    def policy_proof(self) -> ProofResult:
        with self._lock:
            return self._ensure_proof()

    def update_policy(
        self, mandate: Mandate, guardrails: Guardrails
    ) -> ProofResult:
        with self._lock:
            self._mandate = mandate
            self._guardrails = guardrails
            self._proof = prove_mandate(mandate, guardrails, self._before_today)
            self._policy_key = (mandate, guardrails)
            return self._proof

    def _ensure_proof(self) -> ProofResult:
        key = (self._mandate, self._guardrails)
        if self._policy_key != key:
            self._proof = prove_mandate(
                self._mandate, self._guardrails, self._before_today
            )
            self._policy_key = key
        return self._proof

    def checkout(self, payment: Payment, rail: PaymentRail) -> CheckoutResult:
        with self._lock:
            proof = self._ensure_proof()
            state = SpendState(
                spent_in_task_cents=self._spent_in_task,
                spent_today_cents=self._before_today + self._spent_in_task,
            )
            mandate_checks = tuple(
                check(mandate_constraints(self._mandate), payment, state)
            )
            guardrail_checks = tuple(
                check(guardrail_constraints(self._guardrails), payment, state)
            )

            remaining = (
                self._guardrails.daily_limit_cents
                - self._before_today
                - self._spent_in_task
                - self._reserved_cents
            )
            if payment.amount_cents > remaining:
                guardrail_checks += (
                    CheckResult(
                        constraint_id="runtime.remaining_daily",
                        source="guardrail",
                        description="remaining daily budget including active reservations",
                        passed=False,
                    ),
                )

            if proof.status != ProofStatus.PROVEN:
                repairs = verified_repairs(
                    self._mandate,
                    self._guardrails,
                    spent_today_cents=self._before_today,
                    violated_ids=[item.constraint_id for item in proof.violated],
                )
                return CheckoutResult(
                    status=CheckoutStatus.BLOCKED,
                    payment=payment,
                    proof=proof,
                    mandate_checks=mandate_checks,
                    guardrail_checks=guardrail_checks,
                    reason="mandate conflicts with guardrails: "
                    + ", ".join(item.constraint_id for item in proof.violated),
                    repairs=repairs,
                )

            failed_guardrails = tuple(
                item for item in guardrail_checks if not item.passed
            )
            failed_mandate = tuple(
                item for item in mandate_checks if not item.passed
            )
            if failed_guardrails or failed_mandate:
                parts: list[str] = []
                if failed_guardrails:
                    parts.append(
                        "payment violates guardrails: "
                        + ", ".join(item.constraint_id for item in failed_guardrails)
                    )
                if failed_mandate:
                    parts.append(
                        "payment exceeds mandate: "
                        + ", ".join(item.constraint_id for item in failed_mandate)
                    )
                return CheckoutResult(
                    status=CheckoutStatus.BLOCKED,
                    payment=payment,
                    proof=proof,
                    mandate_checks=mandate_checks,
                    guardrail_checks=guardrail_checks,
                    reason="; ".join(parts),
                )

            reservation = Reservation(
                reservation_id=f"res_{self._next_reservation_id}",
                payment=payment,
                amount_cents=payment.amount_cents,
            )
            self._next_reservation_id += 1
            self._reservations[reservation.reservation_id] = reservation
            self._reserved_cents += payment.amount_cents

        # Outside the lock: the reservation is held, so the amount cannot be
        # double-spent while the rail call is in flight.
        try:
            receipt = rail.pay(payment)
        except Exception:
            self._release(reservation)
            return CheckoutResult(
                status=CheckoutStatus.BLOCKED,
                payment=payment,
                proof=proof,
                mandate_checks=mandate_checks,
                guardrail_checks=guardrail_checks,
                reason="rail call failed",
            )

        new_state = self._commit(reservation)
        return CheckoutResult(
            status=CheckoutStatus.SETTLED,
            payment=payment,
            proof=proof,
            mandate_checks=mandate_checks,
            guardrail_checks=guardrail_checks,
            reason=None,
            receipt=receipt,
            new_state=new_state,
        )

    def _commit(self, reservation: Reservation) -> SpendState:
        with self._lock:
            stored = self._reservations.pop(reservation.reservation_id, None)
            if stored is None:
                raise RuntimeError("reservation is no longer active")
            self._reserved_cents -= stored.amount_cents
            self._spent_in_task += stored.amount_cents
            return SpendState(
                spent_in_task_cents=self._spent_in_task,
                spent_today_cents=self._before_today + self._spent_in_task,
            )

    def _release(self, reservation: Reservation) -> None:
        with self._lock:
            stored = self._reservations.pop(reservation.reservation_id, None)
            if stored is None:
                return
            self._reserved_cents -= stored.amount_cents