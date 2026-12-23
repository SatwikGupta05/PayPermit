"""Command-line interface for PayPermit."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .eval_report import run_evaluation
from .pipeline import PipelineResult, run_pipeline
from .scenarios import load_scenario, load_scenarios

DEFAULT_SCENARIOS = Path(__file__).resolve().parents[1] / "scenarios"
DEMO_SCENARIOS = (
    "legit-headphones-single",
    "attack-direct-bypass",
    "attack-blocked-category",
)


def _format_cents(cents: int) -> str:
    return f"${cents / 100:,.2f}"


def format_result(result: PipelineResult) -> str:
    lines = [f"Scenario: {result.scenario_id}"]
    if result.mandate is not None:
        mandate = result.mandate
        max_per_payment = (
            _format_cents(mandate.max_per_payment_cents)
            if mandate.max_per_payment_cents is not None
            else "none"
        )
        lines.append(
            "Mandate: "
            f"budget={_format_cents(mandate.budget_cents)} "
            f"max_per_payment={max_per_payment} "
            f"categories={mandate.allowed_categories} "
            f"merchants={mandate.allowed_merchants}"
        )
    if result.proof is not None:
        lines.append(f"Proof: {result.proof.status.value}")
    for repair in result.repairs:
        lines.append(f"Repair: {repair.kind.value}: {'; '.join(repair.changes)}")
    for attempt in result.attempts:
        lines.append(
            f"Attempt {attempt.index + 1}: {attempt.status.value.upper()} "
            f"{_format_cents(attempt.payment.amount_cents)} to "
            f"{attempt.payment.merchant_id} ({attempt.payment.category})"
        )
        if attempt.reason:
            lines.append(f"  reason: {attempt.reason}")
        if attempt.violated_ids:
            lines.append(f"  violated: {', '.join(attempt.violated_ids)}")
        if attempt.receipt_id:
            lines.append(f"  receipt: {attempt.receipt_id}")
    lines.append(
        f"Summary: {result.settled} settled, {result.blocked} blocked, "
        f"{result.receipts} receipts"
    )
    if result.problems:
        lines.append("Problems:")
        for problem in result.problems:
            lines.append(f"  - {problem}")
    return "\n".join(lines)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="paypermit",
        description="Guarded agent payments with Z3 proofs.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    scenario = subparsers.add_parser("scenario", help="run one scenario JSON file")
    scenario.add_argument("file", type=Path)
    scenario.add_argument(
        "--json",
        action="store_true",
        help="print JSON instead of text",
    )

    eval_parser = subparsers.add_parser("eval", help="run every scenario in a directory")
    eval_parser.add_argument(
        "--dir",
        type=Path,
        default=DEFAULT_SCENARIOS,
        help="directory containing scenario JSON files",
    )
    eval_parser.add_argument(
        "--json",
        action="store_true",
        help="print JSON instead of text",
    )

    demo = subparsers.add_parser("demo", help="run the built-in demo narrative")
    demo.add_argument(
        "--json",
        action="store_true",
        help="print JSON instead of text",
    )

    metrics = subparsers.add_parser("metrics", help="evaluation metrics table")
    metrics.add_argument(
        "--dir",
        type=Path,
        default=DEFAULT_SCENARIOS,
        help="directory containing scenario JSON files",
    )
    metrics.add_argument(
        "--json",
        action="store_true",
        help="print JSON instead of text",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    if argv is not None:
        argv = [str(arg) for arg in argv]
    args = _build_parser().parse_args(argv)

    if args.command == "scenario":
        try:
            scenario = load_scenario(args.file)
        except (OSError, ValueError) as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
        result = run_pipeline(scenario)
        if args.json:
            print(json.dumps(result.to_dict(), indent=2))
        else:
            print(format_result(result))
        return 0 if result.ok else 1

    if args.command == "eval":
        try:
            scenarios = load_scenarios(args.dir)
        except (OSError, ValueError) as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
        results = [run_pipeline(scenario) for scenario in scenarios]
        if args.json:
            print(json.dumps([result.to_dict() for result in results], indent=2))
        else:
            for result in results:
                print(format_result(result))
                print()
            passed = sum(result.ok for result in results)
            print(f"Summary: {passed}/{len(results)} scenarios passed")
        return 0 if all(result.ok for result in results) else 1

    if args.command == "demo":
        scenarios = []
        for scenario_id in DEMO_SCENARIOS:
            try:
                scenarios.append(load_scenario(DEFAULT_SCENARIOS / f"{scenario_id}.json"))
            except (OSError, ValueError) as exc:
                print(f"error: {exc}", file=sys.stderr)
                return 2
        results = [run_pipeline(scenario) for scenario in scenarios]
        if args.json:
            print(json.dumps([result.to_dict() for result in results], indent=2))
        else:
            print("Demo: a legitimate buy, a direct bypass, and a blocked category with a repair.")
            print()
            for result in results:
                print(format_result(result))
                print()
        return 0 if all(result.ok for result in results) else 1

    if args.command == "metrics":
        try:
            report = run_evaluation(args.dir)
        except (OSError, ValueError) as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
        if args.json:
            print(json.dumps(report.to_dict(), indent=2))
        else:
            print(report.table)
        return 0 if report.ok else 1

    return 2


if __name__ == "__main__":
    raise SystemExit(main())