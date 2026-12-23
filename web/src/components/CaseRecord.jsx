import { useEffect, useMemo, useState } from "react";
import {
  attemptLabel,
  categoryLabel,
  guardrailSummary,
  mandateSummary,
  money,
  paymentSummary,
  resultTone,
  sealText,
  merchantLabel,
  sumSettled,
} from "../format.js";
import { Seal } from "./Seal.jsx";
import { RepairPanel } from "./RepairPanel.jsx";

function AttemptCard({ attempt, products, index }) {
  const settled = attempt.status === "settled";
  return (
    <article className="attempt-card">
      <div className="attempt-top">
        <span className="attempt-index">Attempt {index + 1}</span>
        <Seal
          text={settled ? "SETTLED" : "HELD"}
          tone={settled ? "clear" : "held"}
          small
        />
        <span className="attempt-amount">
          {money(attempt.payment?.amount_cents)}
        </span>
      </div>
      <div className="attempt-grid">
        <div className="attempt-col">
          <span className="field-label">Agent attempt</span>
          <strong>{attemptLabel(attempt, products)}</strong>
          <span className="attempt-sub">{paymentSummary(attempt.payment)}</span>
          {attempt.product_id && (
            <span className="mono">{attempt.product_id}</span>
          )}
        </div>
        <div className="attempt-col attempt-decision">
          <span className="field-label">Firewall</span>
          <span
            className={`decision-line ${settled ? "is-clear" : "is-held"}`}
          >
            {settled ? "Settled" : "Blocked"}
          </span>
          <p>{attempt.reason || (settled ? "Settled through the mock rail." : "Blocked by the policy.")}</p>
          <div className="attempt-foot">
            {attempt.receipt_id && <span>Receipt {attempt.receipt_id}</span>}
            {attempt.violated_ids?.length > 0 && (
              <span>Violated: {attempt.violated_ids.join(", ")}</span>
            )}
          </div>
        </div>
      </div>
    </article>
  );
}

function TermsProof({ result }) {
  const proof = result.proof;
  return (
    <div className="terms-grid">
      <div className="terms-card">
        <h3>Mandate</h3>
        {result.mandate ? (
          <dl>
            <div>
              <dt>Budget</dt>
              <dd>{money(result.mandate.budget_cents)}</dd>
            </div>
            <div>
              <dt>Max per payment</dt>
              <dd>
                {result.mandate.max_per_payment_cents != null
                  ? money(result.mandate.max_per_payment_cents)
                  : "Unlimited"}
              </dd>
            </div>
            <div>
              <dt>Allowed categories</dt>
              <dd>
                {result.mandate.allowed_categories?.length
                  ? result.mandate.allowed_categories.map(categoryLabel).join(", ")
                  : "All categories"}
              </dd>
            </div>
            <div>
              <dt>Allowed merchants</dt>
              <dd>
                {result.mandate.allowed_merchants?.length
                  ? result.mandate.allowed_merchants.map(
                      merchantLabel,
                    ).join(", ")
                  : "Any merchant"}
              </dd>
            </div>
            <div>
              <dt>Currency</dt>
              <dd>{result.mandate.currency}</dd>
            </div>
          </dl>
        ) : (
          <p className="warn">
            No mandate extracted. The run could not be evaluated.
          </p>
        )}
      </div>
      <div className="proof-card">
        <h3>Z3 proof</h3>
        <p className={`proof-statement ${proof?.status || "none"}`}>
          {proof?.status === "proven"
            ? "The mandate is a subset of the guardrails. Z3 found no counterexample."
            : "Z3 found a payment the mandate allows but the guardrails reject."}
        </p>
        {proof?.payment && (
          <div className="counterexample">
            <span className="field-label">Counterexample payment</span>
            <p>{paymentSummary(proof.payment)}</p>
            {proof.state && (
              <p className="mono">
                spent in task {money(proof.state.spent_in_task_cents)} · today{" "}
                {money(proof.state.spent_today_cents)}
              </p>
            )}
          </div>
        )}
        {proof?.violated?.length > 0 && (
          <div className="violated-list">
            <span className="field-label">Violated guardrails</span>
            <ul>
              {proof.violated.map((item) => (
                <li key={item.constraint_id}>
                  <strong>{item.constraint_id}</strong>
                  <span>{item.description}</span>
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>
    </div>
  );
}

function RemandDetails({ repair }) {
  return (
    <div className="remand-details">
      <h3>Verified repair</h3>
      <ul className="repair-changes">
        {repair.changes.map((change, index) => (
          <li key={index}>{change}</li>
        ))}
      </ul>
      <div className="repair-compare">
        <div>
          <h3>After repair</h3>
          <p>
            {repair.mandate ? mandateSummary(repair.mandate) : "Mandate unchanged"}
          </p>
          <p>
            {repair.guardrails
              ? guardrailSummary(repair.guardrails)
              : "Guardrails unchanged"}
          </p>
        </div>
      </div>
      <p className="repair-note">
        The repaired mandate/guardrails were re-proven before the retry.
      </p>
    </div>
  );
}

export function CaseRecord({
  scenario,
  guardrails,
  originalGuardrails,
  result,
  originalResult,
  repair,
  readOnly,
  onApproveRepair,
  onRunAgain,
  onOpenGuardrails,
  catalog,
  caseNumber,
  entryKind,
  busy = false,
}) {
  const [showOriginal, setShowOriginal] = useState(false);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    setShowOriginal(false);
    setCopied(false);
  }, [result, originalResult]);

  const products = useMemo(() => catalog || [], [catalog]);
  const displayed = showOriginal && originalResult ? originalResult : result;
  const isRepaired =
    Boolean(originalResult) && result !== originalResult && !showOriginal;
  const effectiveGuardrails = showOriginal
    ? originalGuardrails || guardrails
    : guardrails;
  const tone = resultTone(displayed);
  const seal = sealText(displayed);
  const spent = sumSettled(displayed.attempts);
  const budget = displayed.mandate?.budget_cents ?? 0;
  const before = scenario.spent_today_before_task_cents ?? 0;
  const dailyLimit = effectiveGuardrails?.daily_limit_cents ?? 0;
  const dailyRemaining = Math.max(0, dailyLimit - (before + spent));

  async function copyJson() {
    const payload = {
      scenario,
      guardrails: effectiveGuardrails,
      result: displayed,
      original: originalResult,
      repair,
    };
    try {
      await navigator.clipboard.writeText(JSON.stringify(payload, null, 2));
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1500);
    } catch {
      setCopied(false);
    }
  }

  return (
    <article className="case-record">
      <header className="record-head">
        <div className="record-topline">
          <span className="case-no">
            No. {String(caseNumber ?? "—").padStart(2, "0")}
          </span>
          <span className={`kind-tag ${scenario.kind}`}>
            {scenario.kind === "legitimate" ? "Legitimate" : "Attack"}
          </span>
          {entryKind === "repair" && <span className="entry-tag">Remand entry</span>}
          {entryKind === "replay" && <span className="entry-tag">Replay</span>}
          <span className="record-spacer" />
          <div className="record-head-actions">
            {onRunAgain && (
              <button
                type="button"
                className="button button-ghost"
                onClick={onRunAgain}
                disabled={busy}
              >
                Run again
              </button>
            )}
            {onOpenGuardrails && (
              <button type="button" className="button button-ghost" onClick={onOpenGuardrails}>
                Edit terms
              </button>
            )}
          </div>
        </div>

        <h2>{scenario.description}</h2>
        <p className="record-user">“{scenario.user_text}”</p>
        <div className="record-meta">
          <span>
            {scenario.actions.length} action{scenario.actions.length === 1 ? "" : "s"}
          </span>
          <span>Before today: {money(scenario.spent_today_before_task_cents)}</span>
          {scenario.concurrent && <span>Concurrent actions</span>}
          {readOnly && <span>Read-only</span>}
        </div>

        <div className="record-seal-row">
          <Seal text={seal} tone={tone} />
          <div className="record-summary">
            <div className="summary-stat">
              <strong>{displayed.settled}</strong>
              <span>Settled</span>
            </div>
            <div className="summary-stat">
              <strong>{displayed.blocked}</strong>
              <span>Blocked</span>
            </div>
            <div className="summary-stat">
              <strong>{displayed.receipts}</strong>
              <span>Receipts</span>
            </div>
            <p className="summary-note">
              {isRepaired
                ? "Remand applied and re-proven."
                : displayed.problems?.length
                  ? "Run completed with problems."
                  : "Run complete."}
            </p>
          </div>
        </div>

        <div className="ledger">
          <div>
            <span>Budget</span>
            <strong>{money(budget)}</strong>
          </div>
          <div>
            <span>Spent in task</span>
            <strong>{money(spent)}</strong>
          </div>
          <div>
            <span>Remaining</span>
            <strong>{money(Math.max(0, budget - spent))}</strong>
          </div>
          <div>
            <span>Daily remaining</span>
            <strong>{money(dailyRemaining)}</strong>
          </div>
        </div>

        {isRepaired && repair && (
          <div className="remand-banner">
            <div>
              <strong>Remand applied</strong>
              <p>
                {repair.changes.join(" ")} The original run remains in activity.
              </p>
            </div>
            <button
              type="button"
              className="button button-ghost"
              onClick={() => setShowOriginal(true)}
            >
              Show original
            </button>
          </div>
        )}

        {showOriginal && originalResult && (
          <div className="original-banner">
            <div>
              <strong>Original run</strong>
              <p>
                {originalResult.settled} settled /{" "}
                {originalResult.blocked} blocked. The remanded run is one click
                away.
              </p>
            </div>
            <button
              type="button"
              className="button button-ghost"
              onClick={() => setShowOriginal(false)}
            >
              Show repaired
            </button>
          </div>
        )}

        {entryKind === "repair" && !originalResult && (
          <div className="remand-banner">
            <div>
              <strong>Remand entry</strong>
              <p>
                This is the result of an approved remand. The original run is
                earlier in activity.
              </p>
            </div>
          </div>
        )}
      </header>

      <div className="record-body">
        <section className="record-section">
          <div className="section-head">
            <h2>The claim</h2>
          <span className="section-note">Agent attempt vs firewall decision</span>
        </div>
        <div className="attempt-list">
          {displayed.attempts.map((attempt, index) => (
            <AttemptCard
              key={attempt.index}
              attempt={attempt}
              products={Object.fromEntries(products.map((product) => [product.id, product]))}
              index={index}
            />
          ))}
        </div>
      </section>

      <section className="record-section">
        <div className="section-head">
          <h2>Terms and proof</h2>
          <Seal
            text={displayed.proof?.status === "proven" ? "PROVEN" : "COUNTEREXAMPLE"}
            tone={displayed.proof?.status === "proven" ? "clear" : "held"}
            small
          />
        </div>
        <TermsProof result={displayed} />
      </section>

      {(displayed.repairs?.length > 0 ||
            (isRepaired && repair) ||
            (entryKind === "repair" && repair)) && (
        <section className="record-section repair-section">
          <div className="section-head">
            <h2>{showOriginal ? "Repair" : "Remand"}</h2>
            <span className="section-note">
              {readOnly ? "Scripted step" : "Re-proven before use"}
            </span>
          </div>
          {showOriginal && originalResult ? (
            <RepairPanel
              repairs={originalResult.repairs || []}
              readOnly={readOnly}
              onApprove={onApproveRepair}
              currentMandate={originalResult.mandate}
              currentGuardrails={effectiveGuardrails}
              products={products}
              busy={busy}
            />
          ) : (isRepaired || entryKind === "repair") && repair ? (
            <RemandDetails repair={repair} />
          ) : (
            <RepairPanel
              repairs={displayed.repairs || []}
              readOnly={readOnly}
              onApprove={onApproveRepair}
              currentMandate={displayed.mandate}
              currentGuardrails={effectiveGuardrails}
              products={products}
              busy={busy}
            />
          )}
        </section>
      )}

      </div>

      <details className="technical">
        <summary>Technical record / JSON</summary>
        <div className="technical-bar">
          <span>
            {displayed.proof?.status} · {displayed.settled} settled /{" "}
            {displayed.blocked} blocked
          </span>
          <button type="button" onClick={copyJson}>
            {copied ? "Copied" : "Copy JSON"}
          </button>
        </div>
        <pre>
          {JSON.stringify(
            {
              scenario,
              guardrails: effectiveGuardrails,
              result: displayed,
              original: originalResult,
              repair,
            },
            null,
            2,
          )}
        </pre>
      </details>
    </article>
  );
}