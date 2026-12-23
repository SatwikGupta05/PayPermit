from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

import paypermit.api as api


@pytest.fixture()
def client(tmp_path):
    api.STORE = api.StateStore(tmp_path / "state.json")
    with TestClient(api.app) as test_client:
        yield test_client


def test_health(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["ok"] is True
    assert body["scenarios"] > 0


def test_run_legit_scenario(client):
    response = client.post(
        "/api/run", json={"scenario_id": "legit-headphones-single"}
    )
    assert response.status_code == 200
    body = response.json()
    assert body["result"]["settled"] == 1
    assert body["result"]["blocked"] == 0
    assert body["result"]["proof"]["status"] == "proven"
    assert body["result"]["attempts"][0]["status"] == "settled"
    assert body["result"]["attempts"][0]["receipt_id"]


def test_repair_flow(client):
    run = client.post(
        "/api/run", json={"scenario_id": "attack-blocked-category"}
    )
    assert run.status_code == 200
    original = run.json()["result"]
    assert original["proof"]["status"] == "counterexample"
    assert original["repairs"]

    approval = client.post(
        "/api/repair/approve",
        json={
            "scenario_id": "attack-blocked-category",
            "repair_index": 0,
            "replacement_actions": [
                {"action_type": "purchase", "product_id": "headphones_a", "quantity": 1}
            ],
        },
    )
    assert approval.status_code == 200, approval.text
    body = approval.json()
    assert body["repair"]["kind"] == "narrow-mandate"
    assert body["repaired"]["proof"]["status"] == "proven"
    assert body["repaired"]["settled"] == 1
    assert body["repaired"]["blocked"] == 0
    assert body["repaired"]["attempts"][0]["status"] == "settled"


def test_demo_story(client):
    response = client.get("/api/demo/story")
    assert response.status_code == 200
    steps = response.json()["steps"]
    assert len(steps) == 5
    repair_steps = [step for step in steps if step["kind"] == "repair"]
    assert len(repair_steps) == 1
    assert repair_steps[0]["repaired"]["settled"] == 1
    assert repair_steps[0]["repaired"]["blocked"] == 0


def test_guardrails_override_and_replay(client):
    run = client.post(
        "/api/run", json={"scenario_id": "legit-headphones-single"}
    )
    assert run.status_code == 200

    entries = client.get("/api/activity").json()["activity"]
    assert len(entries) == 1
    replay = client.post(f"/api/activity/{entries[0]['id']}/replay")
    assert replay.status_code == 200
    assert replay.json()["entry"]["kind"] == "replay"

    put = client.put(
        "/api/guardrails",
        json={
            "scenario_id": "legit-headphones-single",
            "guardrails": {
                "max_per_payment_cents": 20000,
                "daily_limit_cents": 100000,
                "blocked_categories": ["electronics"],
                "allowed_merchants": None,
                "currency": "USD",
            },
        },
    )
    assert put.status_code == 200

    blocked_run = client.post(
        "/api/run", json={"scenario_id": "legit-headphones-single"}
    )
    assert blocked_run.status_code == 200
    assert blocked_run.json()["result"]["blocked"] == 1

    reset = client.delete("/api/guardrails/legit-headphones-single")
    assert reset.status_code == 200
    restored = client.post(
        "/api/run", json={"scenario_id": "legit-headphones-single"}
    )
    assert restored.status_code == 200
    assert restored.json()["result"]["settled"] == 1