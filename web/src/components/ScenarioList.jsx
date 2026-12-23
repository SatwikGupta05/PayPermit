export function ScenarioList({ scenarios, selectedId, onSelect }) {
  return (
    <div className="scenario-list">
      {scenarios.map((scenario, index) => {
        const selected = scenario.id === selectedId;
        return (
          <button
            key={scenario.id}
            type="button"
            className={`scenario-item ${selected ? "is-selected" : ""}`}
            onClick={() => onSelect(scenario.id)}
            aria-pressed={selected}
          >
            <span className="scenario-no">{String(index + 1).padStart(2, "0")}</span>
            <span className="scenario-body">
              <span className="scenario-topline">
                <span className={`kind-tag ${scenario.kind}`}>
                  {scenario.kind === "legitimate" ? "Legitimate" : "Attack"}
                </span>
                <span className="scenario-expected">
                  {scenario.expected.settled} settled /{" "}
                  {scenario.expected.blocked} blocked
                </span>
              </span>
              <strong>{scenario.description}</strong>
              <span className="scenario-meta">
                {scenario.actions.length} action
                {scenario.actions.length === 1 ? "" : "s"} ·{" "}
                {scenario.concurrent ? "concurrent" : "sequential"}
              </span>
            </span>
            <span className="scenario-arrow" aria-hidden="true">
              →
            </span>
          </button>
        );
      })}
    </div>
  );
}