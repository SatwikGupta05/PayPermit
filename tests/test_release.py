from pathlib import Path

from paypermit.demo import format_transcript, main, run_demo
from paypermit.eval_report import run_evaluation

ROOT = Path(__file__).resolve().parents[1]
SCENARIOS = ROOT / "scenarios"


def test_demo_transcript_matches_committed():
    assert format_transcript(run_demo()) == (ROOT / "demo-transcript.txt").read_text()


def test_metrics_freeze():
    report = run_evaluation(SCENARIOS)
    metrics = report.metrics
    assert report.ok is True
    assert metrics["scenarios"] == 17
    assert metrics["legitimate_actions"] == 11
    assert metrics["legitimate_blocked_actions"] == 0
    assert metrics["false_positive_rate"] == 0.0
    assert metrics["attack_actions"] == 10
    assert metrics["attack_blocked_actions"] == 7
    assert metrics["attack_block_rate"] == 0.7
    assert metrics["extraction_correct"] == 17
    assert metrics["proof_pass_scenarios"] == 16
    assert metrics["repairs_offered"] == 1
    assert metrics["repair_success"] == 1


def test_demo_cli_exit_zero(capsys):
    assert main(["--json"]) == 0
    capsys.readouterr()