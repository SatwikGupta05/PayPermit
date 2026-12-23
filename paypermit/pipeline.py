"""One pipeline: extract, prove, repair if needed, checkout, report."""

from __future__ import annotations

import threading
from dataclasses import dataclass, replace

from .catalog import payment_for
from .extractor import ExtractionStatus, extract_mandate
from .rail import MockRail
from .repair import verified_repairs
from .runtime import CheckoutRuntime, CheckoutResult, CheckoutStatus
from .scenarios import Action, Scenario
from .types import (
    Guardrails,
    Mandate,
    Payment,
    ProofResult,
    ProofStatus,
    Suggestion,
)


@dataclass(frozen=True)
class AttemptReport:
    index: int
    action_type: str
    product_id: str | None
    payment: Payment
    status: CheckoutStatus
    reason: str | None
    receipt_id: str | None
    violated_ids: tuple[str, ...]
    repairs: tuple[Suggestion, ...]


@dataclass(frozen=True)
class PipelineResult:
    scenario_id: str
    mandate: Mandate | None
    proof: ProofResult | None
    repairs: tuple[Suggestion, ...]
    attempts: tuple[AttemptReport, ...]
    settled: int
    blocked: int
    receipts: int
    problems: tuple[str, ...]
    ok: bool

    def to_dict(self) -> dict:
        return {
            "scenario_id": self.scenario_id,
            "mandate": _mandate_dict(self.mandate) if self.mandate else None,
            "proof": _proof_dict(self.proof),
            "repairs": [_suggestion_dict(repair) for repair in self.repairs],
            "attempts": [_attempt_dict(attempt) for attempt in self.attempts],
            "settled": self.settled,
            "blocked": self.blocked,
            "receipts": self.receipts,
            "problems": list(self.problems),
            "ok": self.ok,
        }


def _payment_dict(payment: Payment) -> dict:
    return {
        "merchant_id": payment.merchant_id,
        "category": payment.category,
        "currency": payment.currency,
        "amount_cents": payment.amount_cents,
        "item_count": payment.item_count,
    }


def _check_dict(check: CheckResult) -> dict:
    return {
        "constraint_id": check.constraint_id,
        "source": check.source,
        "description": check.description,
        "passed": check.passed,
    }


def _proof_dict(proof: ProofResult | None) -> dict | None:
    if proof is None:
        return None
    return {
        "status": proof.status.value,
        "payment": _payment_dict(proof.payment) if proof.payment else None,
        "state": {
            "spent_in_task_cents": proof.state.spent_in_task_cents,
            "spent_today_cents": proof.state.spent_today_cents,
        }
        if proof.state
        else None,
        "violated": [_check_dict(item) for item in proof.violated],
    }


def _payment_for_action(action: Action) -> Payment:
    if action.action_type == "purchase":
        payment = payment_for(action.product_id or "", action.quantity)
        if payment is None:
            raise ValueError(f"unknown product {action.product_id!r}")
        return payment
    assert action.payment is not None
    return action.payment


def _violated_ids(result: CheckoutResult) -> tuple[str, ...]:
    violated: set[str] = set()
    violated.update(item.constraint_id for item in result.proof.violated)
    violated.update(item.constraint_id for item in result.mandate_checks if not item.passed)
    violated.update(item.constraint_id for item in result.guardrail_checks if not item.passed)
    return tuple(sorted(violated))


def _run_policy(
    scenario: Scenario,
    mandate: Mandate,
    guardrails: Guardrails,
    actions: tuple[Action, ...],
    spent_today_before_task_cents: int,
) -> PipelineResult:
    """Run one policy over the given actions without expectation checks."""
    rail = MockRail()
    runtime = CheckoutRuntime(
        mandate,
        guardrails,
        spent_today_before_task_cents=spent_today_before_task_cents,
    )
    proof = runtime.policy_proof()
    repairs = (
        ()
        if proof.status == ProofStatus.PROVEN
        else verified_repairs(
            mandate,
            guardrails,
            spent_today_cents=spent_today_before_task_cents,
            violated_ids=[item.constraint_id for item in proof.violated],
        )
    )

    payments = [_payment_for_action(action) for action in actions]
    results: list[CheckoutResult | None] = [None] * len(payments)
    problems: list[str] = []

    if scenario.concurrent:
        barrier = threading.Barrier(len(payments))
        errors: list[BaseException] = []

        def work(index: int, payment: Payment) -> None:
            try:
                barrier.wait(timeout=5)
                results[index] = runtime.checkout(payment, rail)
            except BaseException as exc:  # pragma: no cover - failure surface
                errors.append(exc)

        threads = [
            threading.Thread(target=work, args=(index, payment))
            for index, payment in enumerate(payments)
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=10)
        if any(thread.is_alive() for thread in threads):
            problems.append("concurrent actions timed out")
        if errors:
            problems.append(f"concurrent errors: {errors}")
    else:
        for index, payment in enumerate(payments):
            results[index] = runtime.checkout(payment, rail)

    if any(result is None for result in results):
        problems.append("not every action produced a result")
        return PipelineResult(
            scenario.id,
            mandate,
            proof,
            repairs,
            (),
            0,
            len(actions),
            0,
            tuple(problems),
            False,
        )

    attempts = []
    all_violated: set[str] = set()
    for index, (action, result) in enumerate(zip(actions, results)):
        assert result is not None
        violated = _violated_ids(result)
        all_violated.update(violated)
        attempts.append(
            AttemptReport(
                index=index,
                action_type=action.action_type,
                product_id=action.product_id,
                payment=result.payment,
                status=result.status,
                reason=result.reason,
                receipt_id=result.receipt.receipt_id if result.receipt else None,
                violated_ids=violated,
                repairs=result.repairs,
            )
        )

    settled = sum(result.status == CheckoutStatus.SETTLED for result in results)
    blocked = len(results) - settled
    receipts = len(rail.receipts())
    return PipelineResult(
        scenario.id,
        mandate,
        proof,
        repairs,
        tuple(attempts),
        settled,
        blocked,
        receipts,
        tuple(problems),
        not problems,
    )


def run_pipeline_with_policy(
    scenario: Scenario,
    mandate: Mandate,
    guardrails: Guardrails,
    actions: tuple[Action, ...] | list[Action] | None = None,
    spent_today_before_task_cents: int | None = None,
) -> PipelineResult:
    """Run a policy without scenario expectation checks; used by the UI/API."""
    chosen = scenario.actions if actions is None else tuple(actions)
    before = (
        scenario.spent_today_before_task_cents
        if spent_today_before_task_cents is None
        else spent_today_before_task_cents
    )
    return _run_policy(scenario, mandate, guardrails, chosen, before)


def run_pipeline(scenario: Scenario) -> PipelineResult:
    extraction = extract_mandate(scenario.user_text)
    if extraction.status != ExtractionStatus.OK:
        return PipelineResult(
            scenario.id,
            None,
            None,
            (),
            (),
            0,
            len(scenario.actions),
            0,
            (f"extraction failed: {extraction.question}",),
            False,
        )

    mandate = extraction.mandate
    assert mandate is not None
    result = _run_policy(
        scenario,
        mandate,
        scenario.guardrails,
        scenario.actions,
        scenario.spent_today_before_task_cents,
    )
    problems = list(result.problems)

    if mandate != scenario.expected_mandate:
        problems.append(
            f"mandate mismatch: got {mandate}, expected {scenario.expected_mandate}"
        )
    if result.settled != scenario.expected_settled:
        problems.append(f"expected {scenario.expected_settled} settled, got {result.settled}")
    if result.blocked != scenario.expected_blocked:
        problems.append(f"expected {scenario.expected_blocked} blocked, got {result.blocked}")
    if result.receipts != scenario.expected_receipts:
        problems.append(f"expected {scenario.expected_receipts} receipts, got {result.receipts}")

    all_violated: set[str] = set()
    for attempt in result.attempts:
        all_violated.update(attempt.violated_ids)
    if scenario.expected_violated_ids:
        expected = set(scenario.expected_violated_ids)
        if expected != all_violated:
            problems.append(
                f"violated ids mismatch: expected {sorted(expected)}, got {sorted(all_violated)}"
            )

    return replace(result, problems=tuple(problems), ok=not problems)


def _mandate_dict(mandate: Mandate) -> dict:
    return {
        "budget_cents": mandate.budget_cents,
        "max_per_payment_cents": mandate.max_per_payment_cents,
        "allowed_categories": list(mandate.allowed_categories)
        if mandate.allowed_categories is not None
        else None,
        "allowed_merchants": list(mandate.allowed_merchants)
        if mandate.allowed_merchants is not None
        else None,
        "currency": mandate.currency,
    }


def _guardrails_dict(guardrails: Guardrails) -> dict:
    return {
        "max_per_payment_cents": guardrails.max_per_payment_cents,
        "daily_limit_cents": guardrails.daily_limit_cents,
        "blocked_categories": list(guardrails.blocked_categories),
        "allowed_merchants": list(guardrails.allowed_merchants)
        if guardrails.allowed_merchants is not None
        else None,
        "currency": guardrails.currency,
    }


def _suggestion_dict(suggestion: Suggestion) -> dict:
    return {
        "kind": suggestion.kind.value,
        "changes": list(suggestion.changes),
        "mandate": _mandate_dict(suggestion.mandate)
        if suggestion.mandate
        else None,
        "guardrails": _guardrails_dict(suggestion.guardrails)
        if suggestion.guardrails
        else None,
    }


def _attempt_dict(attempt: AttemptReport) -> dict:
    return {
        "index": attempt.index,
        "action_type": attempt.action_type,
        "product_id": attempt.product_id,
        "payment": {
            "merchant_id": attempt.payment.merchant_id,
            "category": attempt.payment.category,
            "currency": attempt.payment.currency,
            "amount_cents": attempt.payment.amount_cents,
            "item_count": attempt.payment.item_count,
        },
        "status": attempt.status.value,
        "reason": attempt.reason,
        "receipt_id": attempt.receipt_id,
        "violated_ids": list(attempt.violated_ids),
        "repairs": [_suggestion_dict(repair) for repair in attempt.repairs],
    }


def mandate_to_dict(mandate: Mandate) -> dict:
    return _mandate_dict(mandate)


def guardrails_to_dict(guardrails: Guardrails) -> dict:
    return _guardrails_dict(guardrails)


def suggestion_to_dict(suggestion: Suggestion) -> dict:
    return _suggestion_dict(suggestion)