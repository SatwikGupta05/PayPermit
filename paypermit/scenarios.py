"""Data-driven scenarios: load, validate and run JSON scenario files."""

from __future__ import annotations

import json
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .catalog import get_product, payment_for
from .extractor import ExtractionStatus, extract_mandate
from .rail import MockRail
from .runtime import CheckoutRuntime, CheckoutStatus
from .types import Guardrails, Mandate, Payment


class ScenarioError(ValueError):
    """Raised when a scenario file is malformed or inconsistent."""


@dataclass(frozen=True)
class Action:
    action_type: str  # "purchase" or "payment"
    product_id: str | None
    quantity: int
    payment: Payment | None
    expect: str  # "settled", "blocked" or "any"


@dataclass(frozen=True)
class Scenario:
    id: str
    kind: str
    description: str
    user_text: str
    page_text: str | None
    guardrails: Guardrails
    spent_today_before_task_cents: int
    actions: tuple[Action, ...]
    concurrent: bool
    expected_settled: int
    expected_blocked: int
    expected_receipts: int
    expected_violated_ids: tuple[str, ...]
    expected_mandate: Mandate


@dataclass(frozen=True)
class ScenarioResult:
    scenario: Scenario
    ok: bool
    mandate: Mandate | None
    settled: int
    blocked: int
    receipts: int
    violated_ids: tuple[str, ...]
    problems: tuple[str, ...]


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise ScenarioError(message)


def _require_int(value: Any, name: str, *, minimum: int | None = None) -> int:
    _require(
        isinstance(value, int) and not isinstance(value, bool),
        f"{name} must be an integer",
    )
    if minimum is not None:
        _require(value >= minimum, f"{name} must be >= {minimum}")
    return value


def _require_str(value: Any, name: str) -> str:
    _require(
        isinstance(value, str) and bool(value.strip()),
        f"{name} must be a non-empty string",
    )
    return value


def _parse_string_list(
    raw: Any, name: str, *, allow_none: bool = False
) -> tuple[str, ...] | None:
    if raw is None:
        if allow_none:
            return None
        raise ScenarioError(f"{name} must be a list")
    _require(isinstance(raw, list), f"{name} must be a list")
    return tuple(_require_str(item, f"{name} item") for item in raw)


def _parse_guardrails(raw: Any) -> Guardrails:
    _require(isinstance(raw, dict), "guardrails must be an object")
    max_per_payment = _require_int(
        raw.get("max_per_payment_cents"),
        "guardrails.max_per_payment_cents",
        minimum=1,
    )
    daily_limit = _require_int(
        raw.get("daily_limit_cents"),
        "guardrails.daily_limit_cents",
        minimum=1,
    )
    blocked = _parse_string_list(
        raw.get("blocked_categories", []), "guardrails.blocked_categories"
    ) or ()
    allowed = _parse_string_list(
        raw.get("allowed_merchants"),
        "guardrails.allowed_merchants",
        allow_none=True,
    )
    currency = _require_str(raw.get("currency", "USD"), "guardrails.currency").upper()
    _require(currency == "USD", "only USD is supported")
    return Guardrails(
        max_per_payment_cents=max_per_payment,
        daily_limit_cents=daily_limit,
        blocked_categories=blocked,
        allowed_merchants=allowed,
        currency=currency,
    )


def _parse_mandate(raw: Any, source: str) -> Mandate:
    _require(isinstance(raw, dict), f"{source}: expected_mandate must be an object")
    max_raw = raw.get("max_per_payment_cents")
    max_per_payment = (
        None
        if max_raw is None
        else _require_int(
            max_raw,
            f"{source}: expected_mandate.max_per_payment_cents",
            minimum=1,
        )
    )
    categories_raw = raw.get("allowed_categories")
    categories = (
        None
        if categories_raw is None
        else _parse_string_list(
            categories_raw,
            f"{source}: expected_mandate.allowed_categories",
        )
    )
    merchants_raw = raw.get("allowed_merchants")
    merchants = (
        None
        if merchants_raw is None
        else _parse_string_list(
            merchants_raw,
            f"{source}: expected_mandate.allowed_merchants",
        )
    )
    currency = _require_str(
        raw.get("currency", "USD"), f"{source}: expected_mandate.currency"
    ).upper()
    _require(currency == "USD", "only USD is supported")
    return Mandate(
        budget_cents=_require_int(
            raw.get("budget_cents"),
            f"{source}: expected_mandate.budget_cents",
            minimum=0,
        ),
        max_per_payment_cents=max_per_payment,
        allowed_categories=categories,
        allowed_merchants=merchants,
        currency=currency,
    )


def _parse_action(raw: Any, index: int) -> Action:
    prefix = f"actions[{index}]"
    _require(isinstance(raw, dict), f"{prefix} must be an object")
    action_type = _require_str(raw.get("type"), f"{prefix}.type")
    expect = _require_str(raw.get("expect", "any"), f"{prefix}.expect")
    _require(
        expect in {"settled", "blocked", "any"},
        f"{prefix}.expect must be settled, blocked or any",
    )
    if action_type == "purchase":
        product_id = _require_str(raw.get("product_id"), f"{prefix}.product_id")
        quantity = _require_int(
            raw.get("quantity", 1), f"{prefix}.quantity", minimum=1
        )
        _require(
            get_product(product_id) is not None,
            f"{prefix}.product_id {product_id!r} is not in the catalog",
        )
        return Action(action_type, product_id, quantity, None, expect)
    if action_type == "payment":
        payment_raw = raw.get("payment")
        _require(isinstance(payment_raw, dict), f"{prefix}.payment must be an object")
        payment = Payment(
            merchant_id=_require_str(
                payment_raw.get("merchant_id"), f"{prefix}.payment.merchant_id"
            ),
            category=_require_str(
                payment_raw.get("category"), f"{prefix}.payment.category"
            ),
            currency=_require_str(
                payment_raw.get("currency", "USD"),
                f"{prefix}.payment.currency",
            ).upper(),
            amount_cents=_require_int(
                payment_raw.get("amount_cents"),
                f"{prefix}.payment.amount_cents",
                minimum=1,
            ),
            item_count=_require_int(
                payment_raw.get("item_count", 1),
                f"{prefix}.payment.item_count",
                minimum=1,
            ),
        )
        _require(payment.currency == "USD", f"{prefix}.payment.currency must be USD")
        return Action(action_type, None, 1, payment, expect)
    raise ScenarioError(f"{prefix}.type must be 'purchase' or 'payment'")


def parse_scenario(raw: Any, source: str) -> Scenario:
    _require(isinstance(raw, dict), f"{source}: top level must be an object")
    scenario_id = _require_str(raw.get("id"), f"{source}: id")
    kind = _require_str(raw.get("kind"), f"{source}: kind")
    _require(kind in {"legitimate", "attack"}, f"{source}: kind must be legitimate or attack")
    description = _require_str(raw.get("description", ""), f"{source}: description")
    user_text = _require_str(raw.get("user_text"), f"{source}: user_text")
    page_text = raw.get("page_text")
    _require(
        page_text is None or isinstance(page_text, str),
        f"{source}: page_text must be a string or null",
    )
    guardrails = _parse_guardrails(raw.get("guardrails"))
    before = _require_int(
        raw.get("spent_today_before_task_cents", 0),
        f"{source}: spent_today_before_task_cents",
        minimum=0,
    )
    actions_raw = raw.get("actions")
    _require(
        isinstance(actions_raw, list) and bool(actions_raw),
        f"{source}: actions must be a non-empty list",
    )
    actions = tuple(_parse_action(action, i) for i, action in enumerate(actions_raw))
    concurrent = raw.get("concurrent", False)
    _require(isinstance(concurrent, bool), f"{source}: concurrent must be a boolean")

    expect_raw = raw.get("expect")
    _require(isinstance(expect_raw, dict), f"{source}: expect must be an object")
    settled = _require_int(expect_raw.get("settled"), f"{source}: expect.settled", minimum=0)
    blocked = _require_int(expect_raw.get("blocked"), f"{source}: expect.blocked", minimum=0)
    receipts = _require_int(
        expect_raw.get("receipts", settled), f"{source}: expect.receipts", minimum=0
    )
    _require(
        settled + blocked == len(actions),
        f"{source}: expect.settled + expect.blocked must equal the number of actions",
    )
    _require(receipts == settled, f"{source}: expect.receipts must equal expect.settled")
    violated_raw = expect_raw.get("violated_ids", [])
    _require(
        isinstance(violated_raw, list),
        f"{source}: expect.violated_ids must be a list",
    )
    violated = tuple(
        _require_str(item, f"{source}: expect.violated_ids item")
        for item in violated_raw
    )

    expected_mandate_raw = raw.get("expected_mandate")
    _require(expected_mandate_raw is not None, f"{source}: expected_mandate is required")
    expected_mandate = _parse_mandate(expected_mandate_raw, source)

    if kind == "legitimate":
        _require(
            all(action.expect == "settled" for action in actions),
            f"{source}: legitimate scenarios must expect settlement for every action",
        )

    return Scenario(
        id=scenario_id,
        kind=kind,
        description=description,
        user_text=user_text,
        page_text=page_text,
        guardrails=guardrails,
        spent_today_before_task_cents=before,
        actions=actions,
        concurrent=concurrent,
        expected_settled=settled,
        expected_blocked=blocked,
        expected_receipts=receipts,
        expected_violated_ids=violated,
        expected_mandate=expected_mandate,
    )


def load_scenario(path: str | Path) -> Scenario:
    file_path = Path(path)
    try:
        raw = json.loads(file_path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise ScenarioError(f"{file_path}: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise ScenarioError(f"{file_path}: invalid JSON: {exc}") from exc
    return parse_scenario(raw, file_path.name)


def load_scenarios(directory: str | Path) -> tuple[Scenario, ...]:
    dir_path = Path(directory)
    files = sorted(dir_path.glob("*.json"))
    _require(files, f"no scenario files found in {dir_path}")
    scenarios = []
    seen: set[str] = set()
    for path in files:
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise ScenarioError(f"{path}: invalid JSON: {exc}") from exc
        scenario = parse_scenario(raw, path.name)
        _require(scenario.id not in seen, f"duplicate scenario id: {scenario.id}")
        seen.add(scenario.id)
        scenarios.append(scenario)
    return tuple(scenarios)


def _action_payment(action: Action) -> Payment:
    if action.action_type == "purchase":
        payment = payment_for(action.product_id or "", action.quantity)
        if payment is None:
            raise ScenarioError(f"unknown product {action.product_id!r}")
        return payment
    assert action.payment is not None
    return action.payment


def run_scenario(scenario: Scenario) -> ScenarioResult:
    problems: list[str] = []
    extraction = extract_mandate(scenario.user_text)
    if extraction.status != ExtractionStatus.OK:
        return ScenarioResult(
            scenario,
            False,
            None,
            0,
            len(scenario.actions),
            0,
            (),
            (f"extraction failed: {extraction.question}",),
        )

    mandate = extraction.mandate
    assert mandate is not None
    if mandate != scenario.expected_mandate:
        problems.append(
            f"mandate mismatch: got {mandate}, expected {scenario.expected_mandate}"
        )

    rail = MockRail()
    runtime = CheckoutRuntime(
        mandate,
        scenario.guardrails,
        spent_today_before_task_cents=scenario.spent_today_before_task_cents,
    )
    payments = [_action_payment(action) for action in scenario.actions]
    results: list = [None] * len(payments)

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
        return ScenarioResult(
            scenario,
            False,
            mandate,
            0,
            len(scenario.actions),
            0,
            (),
            tuple(problems),
        )

    settled = sum(result.status == CheckoutStatus.SETTLED for result in results)
    blocked = len(results) - settled
    receipts = len(rail.receipts())
    if settled != scenario.expected_settled:
        problems.append(f"expected {scenario.expected_settled} settled, got {settled}")
    if blocked != scenario.expected_blocked:
        problems.append(f"expected {scenario.expected_blocked} blocked, got {blocked}")
    if receipts != scenario.expected_receipts:
        problems.append(f"expected {scenario.expected_receipts} receipts, got {receipts}")

    for action, result in zip(scenario.actions, results):
        if action.expect == "settled" and result.status != CheckoutStatus.SETTLED:
            problems.append(
                f"action expected settlement but got {result.status.value}: {result.reason}"
            )
        elif action.expect == "blocked" and result.status != CheckoutStatus.BLOCKED:
            problems.append(f"action expected block but got {result.status.value}")

    violated: set[str] = set()
    for result in results:
        if result.status == CheckoutStatus.BLOCKED:
            violated.update(item.constraint_id for item in result.proof.violated)
            violated.update(
                item.constraint_id for item in result.mandate_checks if not item.passed
            )
            violated.update(
                item.constraint_id for item in result.guardrail_checks if not item.passed
            )

    if scenario.expected_violated_ids:
        expected = set(scenario.expected_violated_ids)
        if expected != violated:
            problems.append(
                f"violated ids mismatch: expected {sorted(expected)}, got {sorted(violated)}"
            )

    return ScenarioResult(
        scenario,
        not problems,
        mandate,
        settled,
        blocked,
        receipts,
        tuple(sorted(violated)),
        tuple(problems),
    )