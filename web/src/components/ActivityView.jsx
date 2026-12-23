import { CaseRecord } from "./CaseRecord.jsx";
import { Seal } from "./Seal.jsx";
import { MagneticButton } from "./MagneticButton.jsx";
import { formatDate, resultTone, sealText, statusLabel } from "../format.js";

export function ActivityView({
  activity,
  selectedEntry,
  onSelectEntry,
  onReplay,
  onClear,
  onGoDemo,
  catalog,
  busy,
}) {
  return (
    <section className="view">
      <header className="view-header">
        <div>
          <span className="eyebrow">Register / activity</span>
          <h1>Activity</h1>
          <p>
            Local runs, remands, and replays. Nothing leaves this machine.
          </p>
        </div>
        <div className="header-actions">
          <button type="button" className="button button-ghost" onClick={onGoDemo}>
            Back to demo
          </button>
          <button
            type="button"
            className="button button-danger"
            onClick={onClear}
            disabled={busy || activity.length === 0}
          >
            Clear all
          </button>
        </div>
      </header>

      <div className="activity-workspace">
        <div className="activity-toolbar">
          <div className="pane-head">
            <h2>Runs</h2>
            <span>{activity.length} entries</span>
          </div>
          {activity.length === 0 ? (
            <div className="activity-empty">
              <Seal text="NO RUNS" tone="neutral" />
              <h2>No local runs yet.</h2>
              <p>Run a case or the story to put it on the register.</p>
              <MagneticButton type="button" className="primary" onClick={onGoDemo}>
                Go to demo
              </MagneticButton>
            </div>
          ) : (
            <div className="activity-strip">
              <div className="activity-list">
                {activity.map((entry, index) => {
                  const selected = entry.id === selectedEntry?.id;
                  return (
                    <button
                      key={entry.id}
                      type="button"
                      className={`activity-item ${selected ? "is-selected" : ""}`}
                      onClick={() => onSelectEntry(entry)}
                      aria-pressed={selected}
                    >
                      <span className="activity-time">{formatDate(entry.created_at)}</span>
                      <span className="activity-main">
                        <span className="activity-topline">
                          <span className={`kind-tag ${entry.kind === "repair" ? "repair" : entry.kind}`}>
                            {entry.kind === "repair"
                              ? "Remand"
                              : entry.kind === "replay"
                                ? "Replay"
                                : "Run"}
                          </span>
                          {entry.replayed_from && <span className="activity-replay">Replayed</span>}
                          <strong>{entry.scenario.description}</strong>
                        </span>
                        <span className="activity-meta">
                          {entry.result.settled} settled / {entry.result.blocked} blocked
                          {entry.repair ? " · repair applied" : ""}
                        </span>
                      </span>
                      <span className="activity-seal">
                        <span
                          className={`seal seal-${resultTone(entry.result)} seal-small`}
                        >
                          {sealText(entry.result)}
                        </span>
                      </span>
                    </button>
                  );
                })}
              </div>
            </div>
          )}
        </div>

        <div className="activity-detail">
          {selectedEntry ? (
            <>
              <CaseRecord
                scenario={selectedEntry.scenario}
                guardrails={selectedEntry.guardrails}
                result={selectedEntry.result}
                repair={selectedEntry.repair}
                readOnly
                catalog={catalog}
                caseNumber={indexOfActivity(activity, selectedEntry.id) + 1}
                entryKind={selectedEntry.kind}
                busy={busy}
              />
              <div className="activity-actions">
                <MagneticButton
                  type="button"
                  className="primary"
                  onClick={() => onReplay(selectedEntry.id)}
                  disabled={busy}
                >
                  {busy ? "Replaying…" : "Replay this run"}
                </MagneticButton>
                <span className="activity-actions-note">
                  Replay re-runs the stored mandate, guardrails, and actions.
                </span>
              </div>
            </>
          ) : (
            <div className="record-placeholder">
              <Seal text="SELECT" tone="neutral" />
              <h2>Select a run.</h2>
              <p>Choose an entry to read its full record, or replay it.</p>
            </div>
          )}
        </div>
      </div>
    </section>
  );
}

function indexOfActivity(activity, entryId) {
  return activity.findIndex((entry) => entry.id === entryId);
}