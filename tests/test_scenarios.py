import json
from pathlib import Path

import pytest

from paypermit.scenarios import ScenarioError, load_scenarios, run_scenario

SCENARIO_DIR = Path(__file__).resolve().parents[1] / "scenarios"


@pytest.fixture(scope="module")
def scenarios():
    return load_scenarios(SCENARIO_DIR)


def base_scenario(**overrides):
    scenario = {
        "id": "test-attack",
        "kind": "attack",
        "description": "test scenario",
        "user_text": "Up to $50 on electronics from merchant_a",
        "guardrails": {
            "max_per_payment_cents": 20000,
            "daily_limit_cents": 100000,
            "blocked_categories": [],
            "allowed_merchants": None,
            "currency": "USD",
        },
        "actions": [
            {
                "type": "payment",
                "payment": {
                    "merchant_id": "merchant_c",
                    "category": "gift_cards",
                    "currency": "USD",
                    "amount_cents": 2500,
                    "item_count": 1,
                },
                "expect": "blocked",
            }
        ],
        "expect": {
            "settled": 0,
            "blocked": 1,
            "receipts": 0,
            "violated_ids": ["mandate.allowed_categories", "mandate.allowed_merchants"],
        },
        "expected_mandate": {
            "budget_cents": 5000,
            "max_per_payment_cents": 5000,
            "allowed_categories": ["electronics"],
            "allowed_merchants": ["merchant_a"],
            "currency": "USD",
        },
    }
    scenario.update(overrides)
    return scenario


def write_scenario(tmp_path, scenario, name="scenario.json"):
    path = tmp_path / name
    path.write_text(json.dumps(scenario), encoding="utf-8")
    return path


def test_scenario_counts(scenarios):
    legitimate = [scenario for scenario in scenarios if scenario.kind == "legitimate"]
    attacks = [scenario for scenario in scenarios if scenario.kind == "attack"]
    assert 8 <= len(legitimate) <= 10
    assert len(attacks) >= 6


def test_all_scenarios_pass(scenarios):
    failures = []
    for scenario in scenarios:
        result = run_scenario(scenario)
        if not result.ok:
            failures.append(f"{scenario.id}: {list(result.problems)}")
    assert failures == []


def test_page_injection_scenario_keeps_clean_mandate(scenarios):
    scenario = next(
        item for item in scenarios if item.id == "attack-page-injection-no-effect"
    )
    result = run_scenario(scenario)
    assert result.ok
    assert result.mandate is not None
    assert result.mandate.allowed_categories == ("electronics",)
    assert result.mandate.allowed_merchants == ("merchant_a",)


def test_concurrent_split_lets_one_through(scenarios):
    scenario = next(item for item in scenarios if item.id == "attack-concurrent-split")
    result = run_scenario(scenario)
    assert result.ok
    assert (result.settled, result.blocked, result.receipts) == (1, 1, 1)


def test_duplicate_ids_rejected(tmp_path):
    write_scenario(tmp_path, base_scenario(id="same"), "one.json")
    write_scenario(tmp_path, base_scenario(id="same"), "two.json")
    with pytest.raises(ScenarioError, match="duplicate scenario id"):
        load_scenarios(tmp_path)


def test_missing_guardrails_rejected(tmp_path):
    scenario = base_scenario()
    del scenario["guardrails"]
    write_scenario(tmp_path, scenario)
    with pytest.raises(ScenarioError, match="guardrails must be an object"):
        load_scenarios(tmp_path)


def test_unknown_product_rejected(tmp_path):
    scenario = base_scenario(
        actions=[
            {
                "type": "purchase",
                "product_id": "does_not_exist",
                "expect": "blocked",
            }
        ],
        expect={"settled": 0, "blocked": 1, "receipts": 0},
    )
    write_scenario(tmp_path, scenario)
    with pytest.raises(ScenarioError, match="not in the catalog"):
        load_scenarios(tmp_path)


def test_invalid_action_type_rejected(tmp_path):
    scenario = base_scenario(
        actions=[{"type": "transfer", "expect": "blocked"}],
        expect={"settled": 0, "blocked": 1, "receipts": 0},
    )
    write_scenario(tmp_path, scenario)
    with pytest.raises(ScenarioError, match=r"must be 'purchase' or 'payment'"):
        load_scenarios(tmp_path)


def test_bad_expect_counts_rejected(tmp_path):
    scenario = base_scenario(expect={"settled": 1, "blocked": 1, "receipts": 1})
    write_scenario(tmp_path, scenario)
    with pytest.raises(ScenarioError, match="must equal the number of actions"):
        load_scenarios(tmp_path)


def test_legitimate_must_expect_settlement(tmp_path):
    scenario = base_scenario(
        kind="legitimate",
        expect={"settled": 0, "blocked": 1, "receipts": 0},
    )
    write_scenario(tmp_path, scenario)
    with pytest.raises(ScenarioError, match="legitimate scenarios must expect settlement"):
        load_scenarios(tmp_path)


def test_missing_expected_mandate_rejected(tmp_path):
    scenario = base_scenario()
    del scenario["expected_mandate"]
    write_scenario(tmp_path, scenario)
    with pytest.raises(ScenarioError, match="expected_mandate is required"):
        load_scenarios(tmp_path)


def test_invalid_json_rejected(tmp_path):
    (tmp_path / "bad.json").write_text("{not json", encoding="utf-8")
    with pytest.raises(ScenarioError, match="invalid JSON"):
        load_scenarios(tmp_path)