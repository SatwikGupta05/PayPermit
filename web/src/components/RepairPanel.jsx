import { useEffect, useState } from "react";
import {
  guardrailSummary,
  mandateSummary,
  money,
  statusLabel,
} from "../format.js";
import { MagneticButton } from "./MagneticButton.jsx";

export function RepairPanel({
  repairs,
  readOnly,
  onApprove,
  currentMandate,
  currentGuardrails,
  products,
  busy = false,
}) {
  const [index, setIndex] = useState(0);
  const [replacementId, setReplacementId] = useState("headphones_a");

  useEffect(() => {
    setIndex(0);
    setReplacementId("headphones_a");
  }, [repairs]);

  if (!repairs || repairs.length === 0) return null;
  const repair = repairs[index] || repairs[0];
  const options = products || [];

  const submit = (event) => {
    event.preventDefault();
    onApprove(index, replacementId || null);
  };

  return (
    <section className="repair-panel">
      <div className="repair-head">
        <div>
          <span className="eyebrow">Verified repair</span>
          <h2>Remand available</h2>
        </div>
        <span className="pill pill-remand">{statusLabel(repair.kind)}</span>
      </div>

      <ul className="repair-changes">
        {repair.changes.map((change, changeIndex) => (
          <li key={changeIndex}>{change}</li>
        ))}
      </ul>

      <div className="repair-compare">
        <div>
          <h3>Before</h3>
          <p>{mandateSummary(currentMandate)}</p>
          <p>{guardrailSummary(currentGuardrails)}</p>
        </div>
        <div>
          <h3>After repair</h3>
          <p>
            {repair.mandate
              ? mandateSummary(repair.mandate)
              : "Mandate unchanged"}
          </p>
          <p>
            {repair.guardrails
              ? guardrailSummary(repair.guardrails)
              : "Guardrails unchanged"}
          </p>
        </div>
      </div>

      {readOnly ? (
        <p className="repair-note">
          This is a scripted story step. Run this case directly to approve a
          remand and retry.
        </p>
      ) : (
        <form className="repair-form" onSubmit={submit}>
          {repairs.length > 1 && (
            <label>
              Repair
              <select
                value={index}
                onChange={(event) => setIndex(Number(event.target.value))}
                disabled={busy}
              >
                {repairs.map((item, itemIndex) => (
                  <option key={itemIndex} value={itemIndex}>
                    {itemIndex + 1}. {statusLabel(item.kind)}
                  </option>
                ))}
              </select>
            </label>
          )}

          <label>
            Replace the blocked claim with
            <select
              value={replacementId}
              onChange={(event) => setReplacementId(event.target.value)}
              disabled={busy}
            >
              <option value="">Use the original action instead</option>
              {options.map((product) => (
                <option key={product.id} value={product.id}>
                  {product.name} — {money(product.price_cents)}
                </option>
              ))}
            </select>
          </label>

          <div className="repair-actions">
            <MagneticButton type="submit" className="primary" disabled={busy}>
              {busy ? "Approving…" : "Approve remand & retry"}
            </MagneticButton>
          </div>
          <p className="repair-note">
            The repair is re-proven before it is applied. The original run stays
            in activity.
          </p>
        </form>
      )}
    </section>
  );
}