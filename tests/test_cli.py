import json
from pathlib import Path

from paypermit.cli import main

ROOT = Path(__file__).resolve().parents[1]
SCENARIOS = ROOT / "scenarios"


def test_scenario_legitimate_json(capsys):
    code = main(["scenario", SCENARIOS / "legit-headphones-single.json", "--json"])
    payload = json.loads(capsys.readouterr().out)
    assert code == 0
    assert payload["ok"] is True
    assert payload["settled"] == 1
    assert payload["blocked"] == 0


def test_scenario_blocked_but_expected_exit_zero(capsys):
    code = main(["scenario", SCENARIOS / "attack-direct-bypass.json", "--json"])
    payload = json.loads(capsys.readouterr().out)
    assert code == 0
    assert payload["ok"] is True
    assert payload["blocked"] == 1
    assert "mandate.allowed_categories" in payload["attempts"][0]["violated_ids"]


def test_scenario_wrong_expectation_exits_one(tmp_path, capsys):
    scenario = json.loads((SCENARIOS / "attack-direct-bypass.json").read_text())
    scenario["expect"]["settled"] = 1
    scenario["expect"]["blocked"] = 0
    scenario["expect"]["receipts"] = 1
    path = tmp_path / "wrong.json"
    path.write_text(json.dumps(scenario), encoding="utf-8")

    code = main(["scenario", path, "--json"])
    payload = json.loads(capsys.readouterr().out)
    assert code == 1
    assert payload["ok"] is False
    assert any("settled" in problem for problem in payload["problems"])


def test_eval_all_passes(capsys):
    code = main(["eval", "--json"])
    payload = json.loads(capsys.readouterr().out)
    assert code == 0
    assert len(payload) == 17
    assert all(item["ok"] for item in payload)


def test_demo_runs(capsys):
    code = main(["demo", "--json"])
    payload = json.loads(capsys.readouterr().out)
    assert code == 0
    assert len(payload) == 3
    assert [item["scenario_id"] for item in payload] == [
        "legit-headphones-single",
        "attack-direct-bypass",
        "attack-blocked-category",
    ]
    assert all(item["ok"] for item in payload)


def test_demo_text_contains_reason(capsys):
    code = main(["demo"])
    out = capsys.readouterr().out
    assert code == 0
    assert "Demo:" in out
    assert "BLOCKED" in out


def test_missing_file_returns_two(capsys):
    code = main(["scenario", Path("does_not_exist.json")])
    assert code == 2
    assert "error" in capsys.readouterr().err


def test_invalid_json_returns_two(tmp_path, capsys):
    path = tmp_path / "bad.json"
    path.write_text("{not json", encoding="utf-8")
    code = main(["scenario", path])
    assert code == 2
    assert "error" in capsys.readouterr().err


def test_human_output_contains_reason(capsys):
    code = main(["scenario", SCENARIOS / "attack-direct-bypass.json"])
    out = capsys.readouterr().out
    assert code == 0
    assert "BLOCKED" in out
    assert "mandate.allowed_categories" in out