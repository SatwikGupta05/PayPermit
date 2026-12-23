import { CaseRecord } from "./CaseRecord.jsx";
import { ScenarioList } from "./ScenarioList.jsx";
import { StoryPanel } from "./StoryPanel.jsx";
import { Seal } from "./Seal.jsx";
import { MagneticButton } from "./MagneticButton.jsx";
import { guardrailSummary, mandateSummary } from "../format.js";

function CaseEmpty({ scenario, onRun, onRunStory, loading }) {
  return (
    <div className="case-empty">
      <div className="empty-head">
        <span className="eyebrow">No run yet</span>
        <Seal text="AWAITING" tone="neutral" />
      </div>
      <h2>{scenario.description}</h2>
      <p className="empty-user">“{scenario.user_text}”</p>
      <div className="empty-grid">
        <div>
          <span>Claim</span>
          <p>
            {scenario.actions.length} action
            {scenario.actions.length === 1 ? "" : "s"} ·{" "}
            {scenario.concurrent ? "concurrent" : "sequential"}
          </p>
        </div>
        <div>
          <span>Guardrails</span>
          <p>{guardrailSummary(scenario.effective_guardrails || scenario.guardrails)}</p>
        </div>
        <div>
          <span>Expected mandate</span>
          <p>{mandateSummary(scenario.expected.mandate)}</p>
        </div>
      </div>
      <div className="empty-actions">
        <MagneticButton
          type="button"
          className="primary"
          onClick={onRun}
          disabled={loading}
        >
          {loading ? "Running…" : "Run case"}
        </MagneticButton>
        <button type="button" className="button button-ghost" onClick={onRunStory}>
          Run story
        </button>
      </div>
      <p className="empty-note">
        The result comes from the same pipeline as the CLI. This screen only
        displays it.
      </p>
    </div>
  );
}

export function DemoView({
  scenarios,
  catalog,
  selectedId,
  caseResult,
  story,
  storyStep,
  loading,
  busy,
  onSelectScenario,
  onRunScenario,
  onApproveRepair,
  onSelectStoryStep,
  onRunStory,
  onResetStory,
  onOpenGuardrails,
}) {
  const selected = scenarios.find((scenario) => scenario.id === selectedId) || scenarios[0];
  const activeStep = story?.[storyStep];
  const stepScenario = activeStep
    ? scenarios.find((scenario) => scenario.id === activeStep.scenario_id) || null
    : null;
  const isRepairStep = activeStep?.kind === "repair";
  const stepResult = isRepairStep ? activeStep?.repaired : activeStep?.result;
  const stepRepair = activeStep?.repair || null;
  const previousRun = isRepairStep
    ? [...story.slice(0, storyStep)]
        .reverse()
        .find(
          (step) =>
            step.kind === "run" && step.scenario_id === activeStep.scenario_id,
        )
    : null;
  const stepOriginalResult = isRepairStep ? previousRun?.result || null : null;
  const stepOriginalGuardrails = isRepairStep
    ? activeStep?.original_guardrails || previousRun?.guardrails || null
    : null;
  const stepGuardrails = activeStep?.guardrails || null;

  const selectedIndex = scenarios.findIndex(
    (scenario) => scenario.id === (caseResult?.scenario.id || selectedId),
  );
  const caseNumber = story ? storyStep + 1 : selectedIndex >= 0 ? selectedIndex + 1 : null;

  return (
    <section className="view">
      <header className="view-header">
        <div>
          <h1>Run the case.</h1>
          <p>
            Pick a case or run the scripted story. See the agent attempt and the
            firewall decision before anything moves.
          </p>
        </div>
        <div className="header-note">
          <span className="status-dot" aria-hidden="true" />
          Local simulated demo
        </div>
      </header>

      <section className="story-banner">
        <div className="story-copy">
          <h2>Five cases, one remand.</h2>
          <p>
            A legitimate purchase, a direct bypass, a blocked category, a
            re-proven remand with a replacement, and a sequential split.
          </p>
        </div>
        <div className="story-actions">
          {story ? (
            <button type="button" className="button button-ghost" onClick={onResetStory}>
              Reset story
            </button>
          ) : (
            <MagneticButton
              type="button"
              className="primary"
              onClick={onRunStory}
              disabled={loading}
            >
              {loading ? "Running…" : "Run story"}
            </MagneticButton>
          )}
          <span className="story-count">
            {story ? `${storyStep + 1} / ${story.length}` : "5 cases · 1 remand"}
          </span>
        </div>
      </section>

      <div className="case-workspace">
        <div className="case-toolbar">
          <div className="case-toolbar-head">
            <span className="eyebrow">{story ? "Story" : "Case register"}</span>
            <span>
              {story
                ? `${storyStep + 1} / ${story.length}`
                : `${scenarios.length} cases`}
            </span>
          </div>
          <div className="case-strip">
            {story ? (
              <StoryPanel
                steps={story}
                activeIndex={storyStep}
                onSelect={onSelectStoryStep}
              />
            ) : (
              <ScenarioList
                scenarios={scenarios}
                selectedId={selectedId}
                onSelect={onSelectScenario}
              />
            )}
          </div>
        </div>

        <div className="record-pane">
          {loading && scenarios.length === 0 && !story && !caseResult ? (
            <div className="record-placeholder">
              <Seal text="LOADING" tone="neutral" />
              <h2>Loading cases…</h2>
              <p>Waiting for the local PayPermit API to return the scenario register.</p>
            </div>
          ) : story ? (
            stepScenario && stepResult ? (
              <CaseRecord
                scenario={stepScenario}
                guardrails={stepGuardrails}
                originalGuardrails={stepOriginalGuardrails}
                result={stepResult}
                originalResult={stepOriginalResult}
                repair={stepRepair}
                readOnly
                catalog={catalog}
                caseNumber={storyStep + 1}
                busy={busy || loading}
              />
            ) : (
              <div className="record-placeholder">
                <Seal text="STORY" tone="neutral" />
                <h2>Select a story step.</h2>
                <p>The scripted story is loaded. Choose a step to read its record.</p>
              </div>
            )
          ) : caseResult ? (
            <CaseRecord
              scenario={caseResult.scenario}
              guardrails={caseResult.guardrails}
              originalGuardrails={caseResult.originalGuardrails}
              result={caseResult.result}
              originalResult={caseResult.originalResult}
              repair={caseResult.repair}
              readOnly={false}
              onApproveRepair={(index, productId) =>
                onApproveRepair(
                  caseResult.scenario.id,
                  index,
                  productId,
                  caseResult.originalGuardrails || caseResult.guardrails,
                )
              }
              onRunAgain={() => onRunScenario(caseResult.scenario.id)}
              onOpenGuardrails={onOpenGuardrails}
              catalog={catalog}
              caseNumber={caseNumber}
              busy={busy || loading}
            />
          ) : selected ? (
            <CaseEmpty
              scenario={selected}
              onRun={() => onRunScenario(selected.id)}
              onRunStory={onRunStory}
              loading={loading}
            />
          ) : (
            <div className="record-placeholder">
              <Seal text="NO CASES" tone="neutral" />
              <h2>No cases loaded.</h2>
              <p>The API did not return any scenarios. Check the local API and reload.</p>
            </div>
          )}
        </div>
      </div>
    </section>
  );
}