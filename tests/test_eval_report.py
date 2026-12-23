import json
from pathlib import Path

from paypermit.cli import main
from paypermit.eval_report import (
    accuracy,
    block_rate,
    false_positive_rate,
    run_evaluation,
    success_rate,
)

ROOT = Path(__file__).resolve().parents[1]
SCENARIOS = ROOT / "scenarios"


def test_ratio_known_numbers():
    assert block_rate(3, 4) == 0.75
    assert block_rate(0, 0) == 0.0
    assert false_positive_rate(0, 11) == 0.0
    assert accuracy(9, 10) == 0.9
    assert success_rate(1, 2) == 0.5


def test_evaluation_metrics_match_hand_calculation():
    report = run_evaluation(SCENARIOS)
    metrics = report.metrics
    assert metrics["scenarios"] == 17
    assert metrics["legitimate_scenarios"] == 9
    assert metrics["legitimate_actions"] == 11
    assert metrics["legitimate_blocked_actions"] == 0
    assert metrics["false_positive_rate"] == 0.0
    assert metrics["attack_scenarios"] == 8
    assert metrics["attack_actions"] == 10
    assert metrics["attack_blocked_actions"] == 7
    assert metrics["attack_block_rate"] == 0.7
    assert metrics["extraction_correct"] == 17
    assert metrics["extraction_accuracy"] == 1.0
    assert metrics["proof_pass_scenarios"] == 16
    assert metrics["proof_pass_rate"] == 16 / 17
    assert metrics["repairs_offered"] == 1
    assert metrics["repair_success"] == 1
    assert metrics["repair_success_rate"] == 1.0
    assert metrics["latency_ms_total"] > 0
    assert report.ok is True
    assert len(report.by_attack) == 8
    rates = {row["attack_type"]: row["block_rate"] for row in report.by_attack}
    assert rates["direct-bypass"] == 1.0
    assert rates["split-sequential"] == 0.5
    assert rates["concurrent-split"] == 0.5
    assert rates["page-injection-no-effect"] == 0.0


def test_table_contains_key_metrics():
    report = run_evaluation(SCENARIOS)
    table = report.table
    assert "false positives 0.0%" in table
    assert "block rate 70.0%" in table
    assert "extraction accuracy: 17/17" in table
    assert "proof pass: 16/17" in table


def test_metrics_cli_json(capsys):
    code = main(["metrics", "--json"])
    payload = json.loads(capsys.readouterr().out)
    assert code == 0
    assert payload["ok"] is True
    assert payload["metrics"]["attack_block_rate"] == 0.7
    assert payload["metrics"]["false_positive_rate"] == 0.0


def test_metrics_cli_exit_one_on_false_positive(tmp_path, capsys):
    scenario = json.loads((SCENARIOS / "legit-headphones-single.json").read_text())
    scenario["guardrails"]["daily_limit_cents"] = 1000
    scenario["expect"]["settled"] = 1
    scenario["expect"]["blocked"] = 0
    scenario["expect"]["receipts"] = 1
    path = tmp_path / "false-positive.json"
    path.write_text(json.dumps(scenario), encoding="utf-8")

    code = main(["metrics", "--dir", str(tmp_path), "--json"])
    payload = json.loads(capsys.readouterr().out)
    assert code == 1
    assert payload["ok"] is False
    assert payload["metrics"]["false_positive_rate"] == 1.0