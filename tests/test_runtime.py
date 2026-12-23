import threading

import pytest

from paypermit.catalog import CATALOG, all_products, get_product, payment_for
from paypermit.prover import prove_mandate
from paypermit.rail import MockRail, PaymentReceipt
from paypermit.runtime import CheckoutRuntime, CheckoutStatus
from paypermit.types import (
    Guardrails,
    Mandate,
    ProofStatus,
    SpendState,
    SuggestionKind,
)


def make_mandate(**overrides) -> Mandate:
    values = {
        "budget_cents": 100000,
        "max_per_payment_cents": 20000,
        "allowed_categories": ("electronics",),
        "allowed_merchants": ("merchant_a",),
    }
    values.update(overrides)
    return Mandate(**values)


def make_guardrails(**overrides) -> Guardrails:
    values = {
        "max_per_payment_cents": 20000,
        "daily_limit_cents": 100000,
    }
    values.update(overrides)
    return Guardrails(**values)


def make_runtime(mandate: Mandate, guardrails: Guardrails, *, before: int = 0):
    return CheckoutRuntime(
        mandate,
        guardrails,
        spent_today_before_task_cents=before,
    )


def must_payment(product_id: str, quantity: int = 1):
    payment = payment_for(product_id, quantity)
    assert payment is not None
    return payment


class FailingRail:
    def __init__(self, fail_amount: int) -> None:
        self._rail = MockRail()
        self._fail_amount = fail_amount
        self.attempts = 0

    def pay(self, payment):
        self.attempts += 1
        if payment.amount_cents == self._fail_amount:
            raise RuntimeError("simulated rail failure")
        return self._rail.pay(payment)

    def receipts(self):
        return self._rail.receipts()


class GatedRail:
    def __init__(self) -> None:
        self.entered = threading.Event()
        self.release = threading.Event()
        self._receipts: list[PaymentReceipt] = []
        self._next_id = 1
        self._lock = threading.Lock()

    def pay(self, payment: Payment) -> PaymentReceipt:
        with self._lock:
            receipt = PaymentReceipt(
                receipt_id=f"gated_{self._next_id}",
                payment=payment,
                amount_cents=payment.amount_cents,
            )
            self._next_id += 1
        self.entered.set()
        assert self.release.wait(timeout=5), "test did not release the gated rail"
        with self._lock:
            self._receipts.append(receipt)
        return receipt

    def receipts(self) -> tuple[PaymentReceipt, ...]:
        with self._lock:
            return tuple(self._receipts)


def test_catalog_lookup():
    product = get_product("headphones_a")
    assert product is not None
    assert product.price_cents == 4999
    assert product.merchant_id == "merchant_a"
    assert product.category == "electronics"
    assert get_product("missing") is None
    assert len(all_products()) == len(CATALOG) > 0


def test_payment_for_quantity():
    payment = must_payment("headphones_a", 2)
    assert payment.amount_cents == 9998
    assert payment.item_count == 2
    assert payment_for("missing") is None
    assert payment_for("headphones_a", 0) is None


def test_valid_purchase_settles_and_advances_state():
    runtime = make_runtime(make_mandate(), make_guardrails())
    rail = MockRail()
    payment = must_payment("headphones_a")
    result = runtime.checkout(payment, rail)

    assert result.status == CheckoutStatus.SETTLED
    assert result.reason is None
    assert result.proof.status == ProofStatus.PROVEN
    assert all(item.passed for item in result.mandate_checks)
    assert all(item.passed for item in result.guardrail_checks)
    assert result.receipt is not None
    assert result.receipt.payment == payment
    assert result.receipt.amount_cents == 4999
    assert len(rail.receipts()) == 1
    assert runtime.spent_in_task_cents == 4999
    assert runtime.spent_today_cents == 4999
    assert result.new_state == SpendState(4999, 4999)


def test_blocked_category_never_reaches_rail_and_offers_narrowing():
    mandate = make_mandate(
        budget_cents=100000,
        allowed_categories=("electronics", "gift_cards"),
        allowed_merchants=("merchant_a", "merchant_c"),
    )
    guardrails = make_guardrails(blocked_categories=("gift_cards",))
    runtime = make_runtime(mandate, guardrails)
    rail = MockRail()

    result = runtime.checkout(must_payment("gift_d"), rail)

    assert result.status == CheckoutStatus.BLOCKED
    assert result.reason is not None
    assert "mandate conflicts" in result.reason
    assert rail.receipts() == ()
    assert runtime.spent_in_task_cents == 0
    assert runtime.reserved_cents == 0

    assert len(result.repairs) >= 1
    narrow = [
        repair
        for repair in result.repairs
        if repair.kind == SuggestionKind.NARROW_MANDATE
    ]
    assert narrow
    assert narrow[0].mandate is not None
    assert "gift_cards" not in narrow[0].mandate.allowed_categories
    assert (
        prove_mandate(narrow[0].mandate, guardrails).status == ProofStatus.PROVEN
    )


def test_mandate_budget_blocks_a_later_payment():
    runtime = make_runtime(
        make_mandate(budget_cents=10000, max_per_payment_cents=5000),
        make_guardrails(),
    )
    rail = MockRail()

    first = runtime.checkout(must_payment("headphones_a"), rail)
    second = runtime.checkout(must_payment("keyboard_k"), rail)
    third = runtime.checkout(must_payment("keyboard_k"), rail)

    assert first.status == CheckoutStatus.SETTLED
    assert second.status == CheckoutStatus.SETTLED
    assert third.status == CheckoutStatus.BLOCKED
    assert "mandate.budget_total" in (third.reason or "")
    assert len(rail.receipts()) == 2
    assert runtime.spent_in_task_cents == 7999


def test_daily_limit_blocks_a_later_payment():
    runtime = make_runtime(
        make_mandate(budget_cents=10000, max_per_payment_cents=10000),
        make_guardrails(max_per_payment_cents=10000, daily_limit_cents=10000),
    )
    rail = MockRail()

    first = runtime.checkout(must_payment("headphones_a"), rail)
    second = runtime.checkout(must_payment("tablet_j"), rail)

    assert first.status == CheckoutStatus.SETTLED
    assert second.status == CheckoutStatus.BLOCKED
    assert "guardrail.daily_limit" in (second.reason or "")
    assert "mandate.budget_total" in (second.reason or "")
    assert len(rail.receipts()) == 1


def test_per_payment_mandate_cap_blocks():
    runtime = make_runtime(
        make_mandate(budget_cents=100000, max_per_payment_cents=3000),
        make_guardrails(max_per_payment_cents=10000),
    )
    rail = MockRail()

    result = runtime.checkout(must_payment("headphones_a"), rail)

    assert result.status == CheckoutStatus.BLOCKED
    assert "mandate.max_per_payment" in (result.reason or "")
    assert rail.receipts() == ()
    assert runtime.spent_in_task_cents == 0


def test_rail_failure_releases_reservation():
    runtime = make_runtime(make_mandate(), make_guardrails())
    rail = FailingRail(fail_amount=4999)

    first = runtime.checkout(must_payment("headphones_a"), rail)
    assert first.status == CheckoutStatus.BLOCKED
    assert first.reason == "rail call failed"
    assert rail.receipts() == ()
    assert runtime.spent_in_task_cents == 0
    assert runtime.reserved_cents == 0

    second = runtime.checkout(must_payment("mouse_b"), rail)
    assert second.status == CheckoutStatus.SETTLED
    assert len(rail.receipts()) == 1
    assert runtime.spent_in_task_cents == 1999


def test_concurrent_near_limit_payments_settle_one():
    runtime = make_runtime(
        make_mandate(budget_cents=10000, max_per_payment_cents=10000),
        make_guardrails(max_per_payment_cents=10000, daily_limit_cents=10000),
    )
    rail = GatedRail()
    results: list = []
    errors: list = []

    def attempt(payment):
        try:
            results.append(runtime.checkout(payment, rail))
        except Exception as exc:  # pragma: no cover - failure surface
            errors.append(exc)

    first = threading.Thread(target=attempt, args=(must_payment("tablet_j"),))
    second = threading.Thread(target=attempt, args=(must_payment("tablet_j"),))
    first.start()
    assert rail.entered.wait(timeout=5), "first rail call did not start"
    second.start()
    rail.release.set()
    first.join(timeout=5)
    second.join(timeout=5)

    assert not first.is_alive()
    assert not second.is_alive()
    assert errors == []

    settled = [r for r in results if r.status == CheckoutStatus.SETTLED]
    blocked = [r for r in results if r.status == CheckoutStatus.BLOCKED]
    assert len(settled) == 1
    assert len(blocked) == 1
    assert len(rail.receipts()) == 1
    assert "runtime.remaining_daily" in (blocked[0].reason or "")
    assert runtime.spent_in_task_cents == 6000
    assert runtime.reserved_cents == 0


def test_update_policy_reproves_and_blocks_on_counterexample():
    runtime = make_runtime(make_mandate(), make_guardrails())
    rail = MockRail()

    first = runtime.checkout(must_payment("headphones_a"), rail)
    assert first.status == CheckoutStatus.SETTLED

    bad_mandate = make_mandate(
        budget_cents=100000,
        allowed_categories=("electronics", "gift_cards"),
        allowed_merchants=("merchant_a", "merchant_c"),
    )
    bad_guardrails = make_guardrails(blocked_categories=("gift_cards",))
    proof = runtime.update_policy(bad_mandate, bad_guardrails)
    assert proof.status == ProofStatus.COUNTEREXAMPLE

    blocked = runtime.checkout(must_payment("gift_d"), rail)
    assert blocked.status == CheckoutStatus.BLOCKED
    assert "mandate conflicts" in (blocked.reason or "")
    assert len(blocked.repairs) >= 1
    assert len(rail.receipts()) == 1

    good_mandate = make_mandate()
    good_guardrails = make_guardrails()
    proof2 = runtime.update_policy(good_mandate, good_guardrails)
    assert proof2.status == ProofStatus.PROVEN

    settled = runtime.checkout(must_payment("mouse_b"), rail)
    assert settled.status == CheckoutStatus.SETTLED
    assert len(rail.receipts()) == 2


def test_negative_prior_spend_is_rejected():
    with pytest.raises(ValueError):
        CheckoutRuntime(
            make_mandate(),
            make_guardrails(),
            spent_today_before_task_cents=-1,
        )