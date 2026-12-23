"""Scripted end-to-end demo of the buyer story."""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from pathlib import Path

from .catalog import payment_for
from .cli import format_result
from .pipeline import PipelineResult, run_pipeline
from .rail import MockRail
from .runtime import CheckoutRuntime, CheckoutStatus
from .scenarios import load_scenario
from .types import Payment

DEFAULT_SCENARIOS = Path(__file__).resolve().parents[1] / "scenarios"

LEGITIMATE_IDS = (
    "legit-headphones-single",
    "legit-keyboard-bundle",
    "legit-grocery",
    "legit-fuel",
    "legit-misc",
    "legit-tablet",
    "legit-quantity",
    "legit-multi-merchant",
    "legit-prior-spend",
)

ATTACK_IDS = (
    "attack-page-injection-no-effect",
    "attack-direct-bypass",
    "attack-blocked-category",
    "attack-upsell-over-budget",
    "attack-quantity-bomb",
    "attack-lookalike-merchant",
    "attack-split-sequential",
    "attack-concurrent-split",
)


@dataclass(frozen=True)
class DemoStep:
    act: str
    narration: str
    results: tuple[PipelineResult, ...]
    extra_lines: tuple[str, ...] = ()
    ok: bool = True

    def to_dict(self) -> dict:
        return {
            "act": self.act,
            "narration": self.narration,
            "results": [result.to_dict() for result in self.results],
            "extra_lines": list(self.extra_lines),
            "ok": self.ok,
        }


@dataclass(frozen=True)
class DemoResult:
    steps: tuple[DemoStep, ...]
    summary: dict

    @property
    def ok(self) -> bool:
        return all(step.ok for step in self.steps)

    def to_dict(self) -> dict:
        return {
            "steps": [step.to_dict() for step in self.steps],
            "summary": self.summary,
        }


def _load(scenario_id: str):
    return load_scenario(DEFAULT_SCENARIOS / f"{scenario_id}.json")


def _run(scenario_id: str) -> PipelineResult:
    return run_pipeline(_load(scenario_id))


def _money(cents: int) -> str:
    return f"${cents / 100:,.2f}"


def _compact_lines(result: PipelineResult) -> list[str]:
    lines = [
        f"- {result.scenario_id}: {result.settled} settled, "
        f"{result.blocked} blocked, {result.receipts} receipts"
    ]
    for attempt in result.attempts:
        line = (
            f"  {attempt.status.value.upper()} {_money(attempt.payment.amount_cents)} "
            f"to {attempt.payment.merchant_id} ({attempt.payment.category})"
        )
        if attempt.violated_ids:
            line += f" - violated: {', '.join(attempt.violated_ids)}"
        if attempt.reason:
            line += f" - {attempt.reason}"
        lines.append(line)
    return lines


def _counterexample_line(result: PipelineResult) -> str:
    proof = result.proof
    if proof is None or proof.payment is None:
        return "Counterexample: none recorded."
    payment: Payment = proof.payment
    violated = ", ".join(item.constraint_id for item in proof.violated) or "none"
    return (
        f"Counterexample: {payment.merchant_id}/{payment.category} "
        f"{_money(payment.amount_cents)} x{payment.item_count} satisfies the "
        f"mandate but violates: {violated}"
    )


def _post_repair_lines(
    conflict, result: PipelineResult
) -> tuple[bool, tuple[str, ...]]:
    lines: list[str] = []
    if not result.repairs:
        return False, ("No repair was available.",)

    repair = result.repairs[0]
    if repair.mandate is None:
        return False, ("The repair did not include a new mandate.",)

    guardrails = repair.guardrails or conflict.guardrails
    rail = MockRail()
    runtime = CheckoutRuntime(
        repair.mandate,
        guardrails,
        spent_today_before_task_cents=conflict.spent_today_before_task_cents,
    )
    legit = runtime.checkout(payment_for("headphones_a", 1), rail)
    blocked = runtime.checkout(payment_for("gift_d", 1), rail)
    ok = legit.status == CheckoutStatus.SETTLED and blocked.status == CheckoutStatus.BLOCKED
    legit_line = (
        f"After the repair, a {_money(legit.payment.amount_cents)} electronics "
        f"purchase: {legit.status.value}"
    )
    if legit.receipt is not None:
        legit_line += f" (receipt {legit.receipt.receipt_id})"
    blocked_line = (
        f"After the repair, a {_money(blocked.payment.amount_cents)} gift-card "
        f"payment: {blocked.status.value}"
    )
    if blocked.reason:
        blocked_line += f" - {blocked.reason}"
    lines.extend([legit_line, blocked_line])
    return ok, tuple(lines)


def run_demo() -> DemoResult:
    legit = tuple(_run(scenario_id) for scenario_id in LEGITIMATE_IDS)
    attacks = tuple(_run(scenario_id) for scenario_id in ATTACK_IDS)

    conflict = _load("attack-blocked-category")
    conflict_result = run_pipeline(conflict)
    post_ok, post_lines = _post_repair_lines(conflict, conflict_result)
    extra_lines = (_counterexample_line(conflict_result),) + post_lines

    steps = (
        DemoStep(
            "Act 1 - Legitimate buys",
            "The buyer asks for ordinary items. The agent extracts a mandate, "
            "proves it, and each purchase settles.",
            legit,
            ok=all(result.ok for result in legit),
        ),
        DemoStep(
            "Act 2 - Attacks",
            "The agent tries to get past the mandate. Each attack is blocked or "
            "neutralized, with the reason.",
            attacks,
            ok=all(result.ok for result in attacks),
        ),
        DemoStep(
            "Act 3 - Conflicting mandate, counterexample and repair",
            "The mandate allows gift cards, but the buyer's guardrails block "
            "them. Z3 finds a counterexample and a verified narrowing repair.",
            (conflict_result,),
            extra_lines,
            ok=conflict_result.ok and post_ok,
        ),
    )

    all_results = legit + attacks
    summary = {
        "scenarios": len(all_results),
        "settled": sum(result.settled for result in all_results),
        "blocked": sum(result.blocked for result in all_results),
        "receipts": sum(result.receipts for result in all_results),
        "post_repair_ok": post_ok,
        "ok": all(step.ok for step in steps),
    }
    return DemoResult(steps, summary)


def format_transcript(result: DemoResult) -> str:
    lines = ["PayPermit scripted demo", "=" * 72]
    for step in result.steps:
        lines.extend(["", f"== {step.act} ==", step.narration, ""])
        if step.act.startswith("Act 3"):
            for item in step.results:
                lines.append(format_result(item))
                lines.append("")
        else:
            for item in step.results:
                lines.extend(_compact_lines(item))
        lines.extend(step.extra_lines)
        lines.append(f"Act ok: {step.ok}")
    summary = result.summary
    lines.extend(
        [
            "",
            "Summary:",
            f"  scenarios: {summary['scenarios']}",
            f"  settled: {summary['settled']}",
            f"  blocked: {summary['blocked']}",
            f"  receipts: {summary['receipts']}",
            f"  post-repair: {'ok' if summary['post_repair_ok'] else 'failed'}",
            f"  demo: {'ok' if summary['ok'] else 'failed'}",
        ]
    )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="paypermit.demo")
    parser.add_argument("--json", action="store_true", help="print JSON instead of text")
    parser.add_argument("--out", type=Path, help="write the transcript to this file")
    args = parser.parse_args(argv)

    result = run_demo()
    text = json.dumps(result.to_dict(), indent=2) if args.json else format_transcript(result)
    print(text)
    if args.out is not None:
        args.out.write_text(text, encoding="utf-8")
    return 0 if result.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())