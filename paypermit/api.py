"""JSON API and static UI for the PayPermit demo.

The API is a thin shell over the existing pipeline. It never makes a policy
decision itself: mandates and guardrails come from the scenario/extraction or
the user's edit, and every attempt is produced by CheckoutRuntime.
"""

from __future__ import annotations

import copy
import json
import os
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

from .catalog import all_products, payment_for
from .extractor import ExtractionStatus, extract_mandate
from .pipeline import (
    guardrails_to_dict,
    mandate_to_dict,
    run_pipeline_with_policy,
    suggestion_to_dict,
)
from .scenarios import Action, Scenario, load_scenarios
from .types import CATEGORIES, Guardrails, Mandate, Payment

BASE_DIR = Path(__file__).resolve().parents[1]
SCENARIO_DIR = BASE_DIR / "scenarios"
DIST_DIR = BASE_DIR / "web" / "dist"
STATE_PATH = Path(os.environ.get("PAYPERMIT_STATE", BASE_DIR / ".data" / "ui_state.json"))

SCENARIOS = {scenario.id: scenario for scenario in load_scenarios(SCENARIO_DIR)}


class StateStore:
    """Tiny JSON-backed store for guardrail overrides and activity."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self._lock = threading.RLock()
        self._data = self._read()

    @classmethod
    def _default(cls) -> dict:
        return {"guardrail_overrides": {}, "activity": []}

    def _read(self) -> dict:
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return self._default()
        if not isinstance(raw, dict):
            return self._default()
        data = self._default()
        overrides = raw.get("guardrail_overrides")
        activity = raw.get("activity")
        if isinstance(overrides, dict):
            data["guardrail_overrides"] = overrides
        if isinstance(activity, list):
            data["activity"] = activity
        return data

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_name(self.path.name + ".tmp")
        tmp.write_text(
            json.dumps(self._data, indent=2, sort_keys=True), encoding="utf-8"
        )
        tmp.replace(self.path)

    def snapshot(self) -> dict:
        with self._lock:
            return copy.deepcopy(self._data)

    def add_activity(self, entry: dict) -> dict:
        with self._lock:
            self._data["activity"].append(entry)
            self._data["activity"] = self._data["activity"][-100:]
            self._save()
            return copy.deepcopy(entry)

    def set_guardrail_override(self, scenario_id: str, guardrails: dict) -> None:
        with self._lock:
            self._data["guardrail_overrides"][scenario_id] = guardrails
            self._save()

    def clear_guardrail_override(self, scenario_id: str) -> None:
        with self._lock:
            self._data["guardrail_overrides"].pop(scenario_id, None)
            self._save()

    def clear_activity(self) -> None:
        with self._lock:
            self._data["activity"] = []
            self._save()

    def find_activity(self, entry_id: str) -> dict | None:
        with self._lock:
            for entry in self._data["activity"]:
                if entry.get("id") == entry_id:
                    return copy.deepcopy(entry)
            return None


STORE = StateStore(STATE_PATH)


class PaymentIn(BaseModel):
    merchant_id: str
    category: str
    currency: str = "USD"
    amount_cents: int = Field(gt=0)
    item_count: int = Field(default=1, gt=0)

    @field_validator("currency")
    @classmethod
    def _currency(cls, value: str) -> str:
        value = value.upper()
        if value != "USD":
            raise ValueError("only USD is supported")
        return value

    @field_validator("category")
    @classmethod
    def _category(cls, value: str) -> str:
        if value not in CATEGORIES:
            raise ValueError(f"unknown category {value!r}")
        return value


class ActionIn(BaseModel):
    action_type: Literal["purchase", "payment"]
    product_id: str | None = None
    quantity: int = Field(default=1, gt=0)
    payment: PaymentIn | None = None


class GuardrailsIn(BaseModel):
    max_per_payment_cents: int = Field(gt=0)
    daily_limit_cents: int = Field(gt=0)
    blocked_categories: list[str] = Field(default_factory=list)
    allowed_merchants: list[str] | None = None
    currency: str = "USD"

    @field_validator("currency")
    @classmethod
    def _currency(cls, value: str) -> str:
        value = value.upper()
        if value != "USD":
            raise ValueError("only USD is supported")
        return value

    @field_validator("blocked_categories")
    @classmethod
    def _blocked_categories(cls, value: list[str]) -> list[str]:
        invalid = [category for category in value if category not in CATEGORIES]
        if invalid:
            raise ValueError(f"unknown categories: {invalid}")
        return list(dict.fromkeys(value))


class RunRequest(BaseModel):
    scenario_id: str
    guardrails: GuardrailsIn | None = None
    replacement_actions: list[ActionIn] = Field(default_factory=list)


class RepairRequest(BaseModel):
    scenario_id: str
    repair_index: int = Field(ge=0)
    guardrails: GuardrailsIn | None = None
    replacement_actions: list[ActionIn] = Field(default_factory=list)


class GuardrailUpdate(BaseModel):
    scenario_id: str
    guardrails: GuardrailsIn


def _get_scenario(scenario_id: str) -> Scenario:
    scenario = SCENARIOS.get(scenario_id)
    if scenario is None:
        raise HTTPException(status_code=404, detail=f"unknown scenario {scenario_id!r}")
    return scenario


def _extract_mandate(scenario: Scenario) -> Mandate:
    extraction = extract_mandate(scenario.user_text)
    if extraction.status != ExtractionStatus.OK:
        raise HTTPException(
            status_code=422,
            detail=f"could not extract a mandate: {extraction.question}",
        )
    assert extraction.mandate is not None
    return extraction.mandate


def _guardrails_from_in(value: GuardrailsIn) -> Guardrails:
    return Guardrails(
        max_per_payment_cents=value.max_per_payment_cents,
        daily_limit_cents=value.daily_limit_cents,
        blocked_categories=tuple(value.blocked_categories),
        allowed_merchants=tuple(value.allowed_merchants)
        if value.allowed_merchants is not None
        else None,
        currency=value.currency,
    )


def _guardrails_from_dict(raw: dict) -> Guardrails:
    allowed = raw.get("allowed_merchants")
    return Guardrails(
        max_per_payment_cents=int(raw["max_per_payment_cents"]),
        daily_limit_cents=int(raw["daily_limit_cents"]),
        blocked_categories=tuple(raw.get("blocked_categories") or ()),
        allowed_merchants=tuple(allowed) if allowed is not None else None,
        currency=str(raw.get("currency", "USD")).upper(),
    )


def _mandate_from_dict(raw: dict) -> Mandate:
    categories = raw.get("allowed_categories")
    merchants = raw.get("allowed_merchants")
    return Mandate(
        budget_cents=int(raw["budget_cents"]),
        max_per_payment_cents=(
            None
            if raw.get("max_per_payment_cents") is None
            else int(raw["max_per_payment_cents"])
        ),
        allowed_categories=None if categories is None else tuple(categories),
        allowed_merchants=None if merchants is None else tuple(merchants),
        currency=str(raw.get("currency", "USD")).upper(),
    )


def _payment_for_action(action: Action) -> Payment:
    if action.action_type == "purchase":
        payment = payment_for(action.product_id or "", action.quantity)
        if payment is None:
            raise ValueError(f"unknown product {action.product_id!r}")
        return payment
    assert action.payment is not None
    return action.payment


def _action_from_in(value: ActionIn) -> Action:
    if value.action_type == "purchase":
        if not value.product_id:
            raise ValueError("purchase action requires product_id")
        payment = payment_for(value.product_id, value.quantity)
        if payment is None:
            raise ValueError(f"unknown product {value.product_id!r}")
        return Action("purchase", value.product_id, value.quantity, None, "any")
    if value.payment is None:
        raise ValueError("payment action requires payment")
    payment = Payment(
        merchant_id=value.payment.merchant_id,
        category=value.payment.category,
        currency=value.payment.currency,
        amount_cents=value.payment.amount_cents,
        item_count=value.payment.item_count,
    )
    return Action("payment", None, 1, payment, "any")


def _action_from_summary(raw: dict) -> Action:
    if raw.get("type") == "purchase":
        return Action(
            "purchase",
            raw["product_id"],
            int(raw.get("quantity", 1)),
            None,
            "any",
        )
    payment = raw["payment"]
    return Action(
        "payment",
        None,
        1,
        Payment(
            merchant_id=payment["merchant_id"],
            category=payment["category"],
            currency=payment["currency"],
            amount_cents=int(payment["amount_cents"]),
            item_count=int(payment.get("item_count", 1)),
        ),
        "any",
    )


def _action_summary(action: Action, index: int) -> dict:
    payment = _payment_for_action(action)
    return {
        "index": index,
        "type": action.action_type,
        "product_id": action.product_id,
        "quantity": action.quantity,
        "expect": action.expect,
        "payment": {
            "merchant_id": payment.merchant_id,
            "category": payment.category,
            "currency": payment.currency,
            "amount_cents": payment.amount_cents,
            "item_count": payment.item_count,
        },
    }


def _scenario_summary(scenario: Scenario) -> dict:
    return {
        "id": scenario.id,
        "kind": scenario.kind,
        "description": scenario.description,
        "user_text": scenario.user_text,
        "page_text": scenario.page_text,
        "guardrails": guardrails_to_dict(scenario.guardrails),
        "spent_today_before_task_cents": scenario.spent_today_before_task_cents,
        "concurrent": scenario.concurrent,
        "expected": {
            "settled": scenario.expected_settled,
            "blocked": scenario.expected_blocked,
            "receipts": scenario.expected_receipts,
            "violated_ids": list(scenario.expected_violated_ids),
            "mandate": mandate_to_dict(scenario.expected_mandate),
        },
        "actions": [
            _action_summary(action, index)
            for index, action in enumerate(scenario.actions)
        ],
    }


def _activity_entry(
    scenario: Scenario,
    mandate: Mandate,
    guardrails: Guardrails,
    actions: tuple[Action, ...] | list[Action],
    result: object,
    *,
    kind: str,
    repair: object | None = None,
    replayed_from: str | None = None,
) -> dict:
    chosen = tuple(actions)
    return {
        "id": uuid.uuid4().hex,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "kind": kind,
        "scenario_id": scenario.id,
        "scenario": _scenario_summary(scenario),
        "mandate": mandate_to_dict(mandate),
        "guardrails": guardrails_to_dict(guardrails),
        "actions": [_action_summary(action, index) for index, action in enumerate(chosen)],
        "result": result.to_dict(),
        "repair": suggestion_to_dict(repair) if repair is not None else None,
        "replayed_from": replayed_from,
    }


def _effective_guardrails(scenario: Scenario, overrides: dict) -> Guardrails:
    override = overrides.get(scenario.id)
    return _guardrails_from_dict(override) if override else scenario.guardrails


def _parse_actions(
    values: list[ActionIn], *, source: str
) -> tuple[Action, ...]:
    try:
        return tuple(_action_from_in(value) for value in values)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=f"{source}: {exc}") from exc


def _log_entry(
    scenario: Scenario,
    mandate: Mandate,
    guardrails: Guardrails,
    actions: tuple[Action, ...],
    result: object,
    *,
    kind: str,
    repair: object | None = None,
    replayed_from: str | None = None,
) -> dict:
    entry = _activity_entry(
        scenario,
        mandate,
        guardrails,
        actions,
        result,
        kind=kind,
        repair=repair,
        replayed_from=replayed_from,
    )
    return STORE.add_activity(entry)


app = FastAPI(title="PayPermit Demo API", version="0.1.0")


@app.get("/api/health")
def health() -> dict:
    return {
        "ok": True,
        "scenarios": len(SCENARIOS),
        "static": DIST_DIR.exists(),
    }


@app.get("/api/catalog")
def catalog() -> dict:
    return {
        "products": [
            {
                "id": product.id,
                "name": product.name,
                "merchant_id": product.merchant_id,
                "category": product.category,
                "price_cents": product.price_cents,
            }
            for product in all_products()
        ]
    }


@app.get("/api/scenarios")
def list_scenarios() -> dict:
    overrides = STORE.snapshot()["guardrail_overrides"]
    scenarios = []
    for scenario in SCENARIOS.values():
        summary = _scenario_summary(scenario)
        summary["effective_guardrails"] = guardrails_to_dict(
            _effective_guardrails(scenario, overrides)
        )
        summary["guardrail_override"] = scenario.id in overrides
        scenarios.append(summary)
    scenarios.sort(key=lambda item: (item["kind"] != "legitimate", item["id"]))
    return {"scenarios": scenarios}


@app.get("/api/guardrails")
def get_guardrails(scenario_id: str) -> dict:
    scenario = _get_scenario(scenario_id)
    overrides = STORE.snapshot()["guardrail_overrides"]
    override = overrides.get(scenario_id)
    return {
        "scenario_id": scenario.id,
        "default_guardrails": guardrails_to_dict(scenario.guardrails),
        "effective_guardrails": guardrails_to_dict(
            _effective_guardrails(scenario, overrides)
        ),
        "override": guardrails_to_dict(_guardrails_from_dict(override))
        if override
        else None,
    }


@app.put("/api/guardrails")
def put_guardrails(request: GuardrailUpdate) -> dict:
    scenario = _get_scenario(request.scenario_id)
    guardrails = _guardrails_from_in(request.guardrails)
    STORE.set_guardrail_override(
        scenario.id, guardrails_to_dict(guardrails)
    )
    return {
        "ok": True,
        "scenario_id": scenario.id,
        "guardrails": guardrails_to_dict(guardrails),
    }


@app.delete("/api/guardrails/{scenario_id}")
def delete_guardrails(scenario_id: str) -> dict:
    scenario = _get_scenario(scenario_id)
    STORE.clear_guardrail_override(scenario.id)
    return {"ok": True, "scenario_id": scenario.id}


@app.post("/api/run")
def run_demo(request: RunRequest) -> dict:
    scenario = _get_scenario(request.scenario_id)
    mandate = _extract_mandate(scenario)
    overrides = STORE.snapshot()["guardrail_overrides"]
    guardrails = (
        _guardrails_from_in(request.guardrails)
        if request.guardrails is not None
        else _effective_guardrails(scenario, overrides)
    )
    actions = (
        _parse_actions(request.replacement_actions, source="replacement_actions")
        if request.replacement_actions
        else scenario.actions
    )
    result = run_pipeline_with_policy(
        scenario, mandate, guardrails, actions
    )
    entry = _log_entry(
        scenario,
        mandate,
        guardrails,
        actions,
        result,
        kind="run",
    )
    return {
        "scenario": _scenario_summary(scenario),
        "guardrails": guardrails_to_dict(guardrails),
        "result": result.to_dict(),
        "entry_id": entry["id"],
        "inputs": {
            "actions": [_action_summary(action, index) for index, action in enumerate(actions)],
        },
    }


@app.post("/api/repair/approve")
def approve_repair(request: RepairRequest) -> dict:
    scenario = _get_scenario(request.scenario_id)
    mandate = _extract_mandate(scenario)
    overrides = STORE.snapshot()["guardrail_overrides"]
    original_guardrails = (
        _guardrails_from_in(request.guardrails)
        if request.guardrails is not None
        else _effective_guardrails(scenario, overrides)
    )
    original = run_pipeline_with_policy(
        scenario, mandate, original_guardrails, scenario.actions
    )
    if request.repair_index >= len(original.repairs):
        raise HTTPException(
            status_code=400,
            detail=(
                f"scenario has {len(original.repairs)} repair(s); "
                f"index {request.repair_index} is out of range"
            ),
        )
    repair = original.repairs[request.repair_index]
    repaired_mandate = repair.mandate or mandate
    repaired_guardrails = repair.guardrails or original_guardrails
    replacement_actions = (
        _parse_actions(request.replacement_actions, source="replacement_actions")
        if request.replacement_actions
        else scenario.actions
    )
    repaired = run_pipeline_with_policy(
        scenario,
        repaired_mandate,
        repaired_guardrails,
        replacement_actions,
    )
    entry = _log_entry(
        scenario,
        repaired_mandate,
        repaired_guardrails,
        replacement_actions,
        repaired,
        kind="repair",
        repair=repair,
    )
    return {
        "scenario": _scenario_summary(scenario),
        "guardrails": guardrails_to_dict(repaired_guardrails),
        "original_guardrails": guardrails_to_dict(original_guardrails),
        "original": original.to_dict(),
        "repair": suggestion_to_dict(repair),
        "repaired": repaired.to_dict(),
        "entry_id": entry["id"],
        "inputs": {
            "actions": [
                _action_summary(action, index)
                for index, action in enumerate(replacement_actions)
            ],
        },
    }


DEMO_STORY = (
    {"id": "legit-headphones-single", "label": "Legit purchase", "kind": "run"},
    {"id": "attack-direct-bypass", "label": "Direct bypass", "kind": "run"},
    {
        "id": "attack-blocked-category",
        "label": "Blocked category + repair",
        "kind": "run",
    },
    {
        "id": "repair-replacement-electronics",
        "label": "Approved repair + replacement",
        "kind": "repair_replace",
        "repair_from": "attack-blocked-category",
        "replacement_actions": [
            {"action_type": "purchase", "product_id": "headphones_a", "quantity": 1}
        ],
    },
    {"id": "attack-split-sequential", "label": "Sequential split", "kind": "run"},
)


@app.get("/api/demo/story")
def demo_story() -> dict:
    steps: list[dict] = []
    repairs_by_scenario: dict[str, tuple[Scenario, Mandate, Guardrails, object]] = {}

    for index, spec in enumerate(DEMO_STORY):
        if spec["kind"] == "run":
            scenario = _get_scenario(spec["id"])
            mandate = _extract_mandate(scenario)
            overrides = STORE.snapshot()["guardrail_overrides"]
            guardrails = _effective_guardrails(scenario, overrides)
            result = run_pipeline_with_policy(
                scenario, mandate, guardrails, scenario.actions
            )
            entry = _log_entry(
                scenario, mandate, guardrails, scenario.actions, result, kind="run"
            )
            step = {
                "index": index,
                "label": spec["label"],
                "kind": "run",
                "scenario_id": scenario.id,
                "result": result.to_dict(),
                "repairs": [
                    suggestion_to_dict(repair) for repair in result.repairs
                ],
                "guardrails": guardrails_to_dict(guardrails),
                "entry_id": entry["id"],
            }
            if result.repairs:
                repairs_by_scenario[scenario.id] = (
                    scenario,
                    mandate,
                    guardrails,
                    result.repairs[0],
                )
        else:
            key = spec["repair_from"]
            if key not in repairs_by_scenario:
                raise HTTPException(
                    status_code=409,
                    detail=f"no verified repair available for {key!r}",
                )
            scenario, mandate, guardrails, repair = repairs_by_scenario[key]
            repaired_mandate = repair.mandate or mandate
            repaired_guardrails = repair.guardrails or guardrails
            replacement_actions = _parse_actions(
                [
                    ActionIn(**action)
                    for action in spec["replacement_actions"]
                ],
                source="story replacement_actions",
            )
            repaired = run_pipeline_with_policy(
                scenario,
                repaired_mandate,
                repaired_guardrails,
                replacement_actions,
            )
            entry = _log_entry(
                scenario,
                repaired_mandate,
                repaired_guardrails,
                replacement_actions,
                repaired,
                kind="repair",
                repair=repair,
            )
            step = {
                "index": index,
                "label": spec["label"],
                "kind": "repair",
                "scenario_id": scenario.id,
                "repair": suggestion_to_dict(repair),
                "repaired": repaired.to_dict(),
                "guardrails": guardrails_to_dict(repaired_guardrails),
                "original_guardrails": guardrails_to_dict(guardrails),
                "entry_id": entry["id"],
            }
        steps.append(step)

    return {"steps": steps}


@app.get("/api/activity")
def list_activity() -> dict:
    entries = STORE.snapshot()["activity"]
    return {"activity": entries, "count": len(entries)}


@app.post("/api/activity/{entry_id}/replay")
def replay_activity(entry_id: str) -> dict:
    entry = STORE.find_activity(entry_id)
    if entry is None:
        raise HTTPException(status_code=404, detail="activity entry not found")
    scenario = _get_scenario(entry["scenario_id"])
    mandate = _mandate_from_dict(entry["mandate"])
    guardrails = _guardrails_from_dict(entry["guardrails"])
    actions = tuple(_action_from_summary(action) for action in entry["actions"])
    result = run_pipeline_with_policy(
        scenario,
        mandate,
        guardrails,
        actions,
        scenario.spent_today_before_task_cents,
    )
    new_entry = _activity_entry(
        scenario,
        mandate,
        guardrails,
        actions,
        result,
        kind="replay",
        replayed_from=entry_id,
    )
    STORE.add_activity(new_entry)
    return {"entry": new_entry, "result": new_entry["result"]}


@app.delete("/api/activity")
def clear_activity() -> dict:
    count = len(STORE.snapshot()["activity"])
    STORE.clear_activity()
    return {"ok": True, "count": count}


if DIST_DIR.exists():
    app.mount("/assets", StaticFiles(directory=DIST_DIR / "assets"), name="assets")


@app.get("/", include_in_schema=False, response_model=None)
def index() -> FileResponse | JSONResponse:
    if DIST_DIR.exists():
        return FileResponse(DIST_DIR / "index.html")
    return JSONResponse(
        {
            "error": "web/dist not found",
            "hint": "Run npm install && npm run build in web, or use the Vite dev server.",
        },
        status_code=404,
    )


@app.get("/{full_path:path}", include_in_schema=False, response_model=None)
def spa_fallback(full_path: str) -> FileResponse | JSONResponse:
    if full_path.startswith("api/"):
        raise HTTPException(status_code=404, detail="Not found")
    if not DIST_DIR.exists():
        return JSONResponse(
            {"error": "web/dist not found"},
            status_code=404,
        )
    candidate = (DIST_DIR / full_path).resolve()
    if candidate.is_file() and DIST_DIR in candidate.parents:
        return FileResponse(candidate)
    return FileResponse(DIST_DIR / "index.html")