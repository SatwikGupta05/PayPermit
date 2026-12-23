import { useEffect, useState } from "react";
import { guardrailSummary, money } from "../format.js";
import { MagneticButton } from "./MagneticButton.jsx";
import { ScenarioList } from "./ScenarioList.jsx";

const CATEGORIES = [
  "electronics",
  "grocery",
  "gift_cards",
  "travel",
  "fuel",
  "other",
];

function toDraft(guardrails) {
  return {
    maxPerPayment: guardrails
      ? (guardrails.max_per_payment_cents / 100).toFixed(2)
      : "200.00",
    dailyLimit: guardrails
      ? (guardrails.daily_limit_cents / 100).toFixed(2)
      : "1000.00",
    blockedCategories: guardrails?.blocked_categories || [],
    allowedMerchants:
      guardrails?.allowed_merchants?.length
        ? guardrails.allowed_merchants.join(", ")
        : "",
    currency: guardrails?.currency || "USD",
  };
}

function fromDraft(draft) {
  return {
    max_per_payment_cents: Math.round(Number(draft.maxPerPayment) * 100),
    daily_limit_cents: Math.round(Number(draft.dailyLimit) * 100),
    blocked_categories: draft.blockedCategories.filter(Boolean),
    allowed_merchants: draft.allowedMerchants.trim()
      ? draft.allowedMerchants
          .split(",")
          .map((merchant) => merchant.trim())
          .filter(Boolean)
      : null,
    currency: "USD",
  };
}

export function GuardrailsView({
  scenarios,
  selectedId,
  onSelectScenario,
  onSave,
  onReset,
  onRunWithRules,
  loading,
}) {
  const [draft, setDraft] = useState(() => toDraft(null));
  const [loadedKey, setLoadedKey] = useState(null);
  const [localError, setLocalError] = useState("");
  const [saving, setSaving] = useState(false);

  const scenario = scenarios.find((item) => item.id === selectedId);

  useEffect(() => {
    if (!scenario) return;
    if (loadedKey === selectedId) return;
    setDraft(toDraft(scenario.effective_guardrails || scenario.guardrails));
    setLoadedKey(selectedId);
    setLocalError("");
  }, [scenario, selectedId, loadedKey]);

  if (!scenario) {
    return (
      <section className="view">
        <header className="view-header">
          <div>
            <span className="eyebrow">Configure / guardrails</span>
            <h1>Set the rules.</h1>
          </div>
        </header>
        <div className="record-placeholder">
          <h2>No case selected.</h2>
          <p>Choose a case first, then set the rules that apply to it.</p>
        </div>
      </section>
    );
  }

  const update = (patch) => setDraft((current) => ({ ...current, ...patch }));

  const toggleCategory = (category) => {
    update({
      blockedCategories: draft.blockedCategories.includes(category)
        ? draft.blockedCategories.filter((item) => item !== category)
        : [...draft.blockedCategories, category],
    });
  };

  const submit = async (action) => {
    const max = Number(draft.maxPerPayment);
    const daily = Number(draft.dailyLimit);
    if (!Number.isFinite(max) || max <= 0) {
      setLocalError("Enter a per-payment limit greater than zero.");
      return;
    }
    if (!Number.isFinite(daily) || daily <= 0) {
      setLocalError("Enter a daily limit greater than zero.");
      return;
    }
    setLocalError("");
    const guardrails = fromDraft(draft);
    setSaving(true);
    try {
      if (action === "save") await onSave(selectedId, guardrails);
      if (action === "run") await onRunWithRules(selectedId, guardrails);
    } catch (error) {
      setLocalError(error.message);
    } finally {
      setSaving(false);
    }
  };

  const reset = async () => {
    setSaving(true);
    try {
      await onReset(selectedId);
      setDraft(toDraft(scenario.guardrails));
      setLoadedKey(selectedId);
      setLocalError("");
    } catch (error) {
      setLocalError(error.message);
    } finally {
      setSaving(false);
    }
  };

  const busy = saving || loading;

  return (
    <section className="view">
      <header className="view-header">
        <div>
          <span className="eyebrow">Configure / guardrails</span>
          <h1>Set the rules.</h1>
          <p>
            These are the limits and rules your money is subject to. The UI
            edits them; PayPermit enforces them.
          </p>
        </div>

      </header>

      <div className="case-toolbar">
        <div className="case-toolbar-head">
          <span className="eyebrow">Case</span>
          <span>{scenarios.length} cases</span>
        </div>
        <div className="case-strip">
          <ScenarioList
            scenarios={scenarios}
            selectedId={selectedId}
            onSelect={onSelectScenario}
          />
        </div>
      </div>

      <div className="guardrails-grid">
        <form
          className="guardrails-form"
          onSubmit={(event) => {
            event.preventDefault();
            submit("save");
          }}
        >
          <div className="form-head">
            <div>
              <span className="eyebrow">Rules for this case</span>
              <h2>{scenario.guardrail_override ? "Custom rules" : "Scenario defaults"}</h2>
            </div>
            <span className={`pill ${scenario.guardrail_override ? "pill-remand" : "pill-clear"}`}>
              {scenario.guardrail_override ? "Override" : "Default"}
            </span>
          </div>

          <div className="form-grid">
            <label>
              <span>Max per payment</span>
              <div className="input-prefix">
                <input
                  type="number"
                  min="0.01"
                  step="0.01"
                  value={draft.maxPerPayment}
                  onChange={(event) => update({ maxPerPayment: event.target.value })}
                  disabled={busy}
                  required
                />
                <span>USD</span>
              </div>
            </label>
            <label>
              <span>Daily limit</span>
              <div className="input-prefix">
                <input
                  type="number"
                  min="0.01"
                  step="0.01"
                  value={draft.dailyLimit}
                  onChange={(event) => update({ dailyLimit: event.target.value })}
                  disabled={busy}
                  required
                />
                <span>USD</span>
              </div>
            </label>
          </div>

          <fieldset className="form-fieldset">
            <legend>Blocked categories</legend>
            <div className="checkbox-grid">
              {CATEGORIES.map((category) => (
                <label key={category} className="check-row">
                  <input
                    type="checkbox"
                    checked={draft.blockedCategories.includes(category)}
                    onChange={() => toggleCategory(category)}
                    disabled={busy}
                  />
                  <span>{category.replace(/_/g, " ")}</span>
                </label>
              ))}
            </div>
          </fieldset>

          <label className="form-block">
            <span>Allowed merchants</span>
            <input
              type="text"
              value={draft.allowedMerchants}
              placeholder="Any merchant, or comma-separated merchant IDs"
              onChange={(event) => update({ allowedMerchants: event.target.value })}
              disabled={busy}
            />
            <small>Leave empty for any merchant. Example: merchant_a, merchant_c</small>
          </label>

          <div className="form-row">
            <label className="form-inline">
              <span>Currency</span>
              <input type="text" value={draft.currency} disabled />
            </label>
            <p className="form-hint">Only USD is supported by the current engine.</p>
          </div>

          {localError && <p className="form-error">{localError}</p>}

          <div className="form-actions">
            <MagneticButton type="submit" className="primary" disabled={busy}>
              {saving ? "Saving…" : "Save rules"}
            </MagneticButton>
            <button
              type="button"
              className="button button-ghost"
              onClick={() => submit("run")}
              disabled={busy}
            >
              {saving ? "Running…" : "Run case with these rules"}
            </button>
            <button
              type="button"
              className="button button-ghost"
              onClick={reset}
              disabled={busy}
            >
              Reset to defaults
            </button>
          </div>
          <p className="form-note">
            Saving stores custom rules for this case locally. “Run case with these
            rules” uses them without saving.
          </p>
        </form>

        <aside className="guardrails-side">
          <div className="side-card">
            <span className="eyebrow">Current rules</span>
            <h2>{scenario.guardrail_override ? "Custom" : "Default"}</h2>
            <p>{guardrailSummary(scenario.effective_guardrails || scenario.guardrails)}</p>
          </div>
          <div className="side-card">
            <span className="eyebrow">What the firewall enforces</span>
            <p>
              The UI edits these rules; PayPermit runs the mandate and guardrails
              through the same pipeline as the CLI. There are no UI-only
              allow/block decisions.
            </p>
          </div>
          <div className="side-card">
            <span className="eyebrow">Before you run</span>
            <p>
              The daily limit includes prior spend for the case. A repair can
              narrow the mandate or relax a numeric guardrail, but it cannot
              loosen category or merchant rules.
            </p>
            <p className="mono">
              {money(scenario.spent_today_before_task_cents)} already spent today
              for this case.
            </p>
          </div>
        </aside>
      </div>
    </section>
  );
}