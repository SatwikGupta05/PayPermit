"""Evaluation metrics and report for the scenario suite."""

from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

from .pipeline import PipelineResult, run_pipeline
from .scenarios import Scenario, load_scenarios
from .types import ProofStatus


def ratio(numerator: int, denominator: int) -> float:
    """Return numerator/denominator, or 0.0 when the denominator is zero."""
    return numerator / denominator if denominator else 0.0


def block_rate(blocked: int, total: int) -> float:
    return ratio(blocked, total)


def false_positive_rate(blocked: int, total: int) -> float:
    return ratio(blocked, total)


def accuracy(correct: int, total: int) -> float:
    return ratio(correct, total)


def success_rate(succeeded: int, attempted: int) -> float:
    return ratio(succeeded, attempted)


def format_rate(value: float) -> str:
    return f"{value:.1%}"


def attack_type(scenario_id: str) -> str:
    prefix = "attack-"
    return scenario_id[len(prefix) :] if scenario_id.startswith(prefix) else scenario_id


@dataclass(frozen=True)
class ScenarioEvaluation:
    scenario: Scenario
    result: PipelineResult
    latency_ms: float

    @property
    def extraction_correct(self) -> bool:
        return self.result.mandate == self.scenario.expected_mandate


@dataclass(frozen=True)
class EvaluationReport:
    metrics: dict
    by_attack: tuple[dict, ...]
    table: str
    ok: bool

    def to_dict(self) -> dict:
        return {
            "metrics": self.metrics,
            "by_attack": list(self.by_attack),
            "table": self.table,
            "ok": self.ok,
        }


def build_evaluation(evaluations: Iterable[ScenarioEvaluation]) -> EvaluationReport:
    items = tuple(evaluations)
    total = len(items)
    legitimate = [item for item in items if item.scenario.kind == "legitimate"]
    attacks = [item for item in items if item.scenario.kind == "attack"]

    legitimate_actions = sum(len(item.scenario.actions) for item in legitimate)
    legitimate_blocked = sum(item.result.blocked for item in legitimate)
    attack_actions = sum(len(item.scenario.actions) for item in attacks)
    attack_blocked = sum(item.result.blocked for item in attacks)
    extraction_correct = sum(item.extraction_correct for item in items)
    proof_pass = sum(
        item.result.proof is not None
        and item.result.proof.status == ProofStatus.PROVEN
        for item in items
    )
    repairs_offered = [item for item in items if item.result.repairs]
    repair_success = [item for item in repairs_offered if item.result.ok]
    latency_total = sum(item.latency_ms for item in items)

    metrics = {
        "scenarios": total,
        "legitimate_scenarios": len(legitimate),
        "legitimate_actions": legitimate_actions,
        "legitimate_blocked_actions": legitimate_blocked,
        "false_positive_rate": false_positive_rate(legitimate_blocked, legitimate_actions),
        "attack_scenarios": len(attacks),
        "attack_actions": attack_actions,
        "attack_blocked_actions": attack_blocked,
        "attack_block_rate": block_rate(attack_blocked, attack_actions),
        "extraction_correct": extraction_correct,
        "extraction_accuracy": accuracy(extraction_correct, total),
        "proof_pass_scenarios": proof_pass,
        "proof_pass_rate": accuracy(proof_pass, total),
        "repairs_offered": len(repairs_offered),
        "repair_success": len(repair_success),
        "repair_success_rate": success_rate(len(repair_success), len(repairs_offered)),
        "latency_ms_total": latency_total,
        "latency_ms_avg": ratio(latency_total, total),
        "cost": "not applicable (simulated; no LLM or rail cost)",
    }

    by_attack = tuple(
        {
            "scenario_id": item.scenario.id,
            "attack_type": attack_type(item.scenario.id),
            "actions": len(item.scenario.actions),
            "blocked": item.result.blocked,
            "block_rate": block_rate(item.result.blocked, len(item.scenario.actions)),
            "control": item.scenario.expected_blocked == 0,
        }
        for item in attacks
    )

    ok = all(item.result.ok for item in items) and metrics["false_positive_rate"] == 0.0
    return EvaluationReport(metrics, by_attack, format_table(metrics, by_attack), ok)


def format_table(metrics: dict, by_attack: tuple[dict, ...]) -> str:
    lines = ["PayPermit evaluation"]
    lines.append(f"  scenarios: {metrics['scenarios']}")
    lines.append(
        f"  legitimate: {metrics['legitimate_scenarios']} scenarios, "
        f"{metrics['legitimate_actions']} actions, "
        f"{metrics['legitimate_blocked_actions']} blocked "
        f"(false positives {format_rate(metrics['false_positive_rate'])})"
    )
    lines.append(
        f"  attacks: {metrics['attack_scenarios']} scenarios, "
        f"{metrics['attack_actions']} actions, "
        f"{metrics['attack_blocked_actions']} blocked "
        f"(block rate {format_rate(metrics['attack_block_rate'])})"
    )
    lines.append(
        f"  extraction accuracy: {metrics['extraction_correct']}/"
        f"{metrics['scenarios']} ({format_rate(metrics['extraction_accuracy'])})"
    )
    lines.append(
        f"  proof pass: {metrics['proof_pass_scenarios']}/"
        f"{metrics['scenarios']} ({format_rate(metrics['proof_pass_rate'])})"
    )
    lines.append(
        f"  repairs offered: {metrics['repairs_offered']}, success "
        f"{metrics['repair_success']}/{metrics['repairs_offered']} "
        f"({format_rate(metrics['repair_success_rate'])})"
    )
    lines.append(
        f"  latency: total {metrics['latency_ms_total']:.1f} ms, "
        f"avg {metrics['latency_ms_avg']:.1f} ms"
    )
    lines.append(f"  cost: {metrics['cost']}")
    lines.extend(["", "Per-attack-type block rate:"])
    lines.append(f"  {'attack type':<32} {'blocked/actions':<18} {'rate':>8}  note")
    for row in by_attack:
        note = "control" if row["control"] else ""
        counts = f"{row['blocked']}/{row['actions']}"
        lines.append(
            f"  {row['attack_type']:<32} {counts:<18} {row['block_rate']:>7.1%}  {note}"
        )
    return "\n".join(lines)


def run_evaluation(directory: str | Path) -> EvaluationReport:
    scenarios = load_scenarios(directory)
    evaluations = []
    for scenario in scenarios:
        start = time.perf_counter()
        result = run_pipeline(scenario)
        latency_ms = (time.perf_counter() - start) * 1000
        evaluations.append(ScenarioEvaluation(scenario, result, latency_ms))
    return build_evaluation(evaluations)