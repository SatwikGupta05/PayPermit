import { useEffect, useMemo, useRef, useState } from "react";
import { api } from "./api.js";
import { Topbar } from "./components/Topbar.jsx";
import { DemoView } from "./components/DemoView.jsx";
import { GuardrailsView } from "./components/GuardrailsView.jsx";
import { ActivityView } from "./components/ActivityView.jsx";
import "./styles.css";
import "./app.css";

export default function App() {
  useEffect(() => {
    document.title = "PayPermit — local payment firewall demo";
  }, []);
  const [view, setView] = useState("demo");
  const [scenarios, setScenarios] = useState([]);
  const [catalog, setCatalog] = useState([]);
  const [activity, setActivity] = useState([]);
  const [selectedId, setSelectedId] = useState("");
  const [caseResult, setCaseResult] = useState(null);
  const [story, setStory] = useState(null);
  const [storyStep, setStoryStep] = useState(0);
  const [activityEntry, setActivityEntry] = useState(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [apiStatus, setApiStatus] = useState("checking");
  const mainRef = useRef(null);

  const selectedScenario = useMemo(
    () => scenarios.find((scenario) => scenario.id === selectedId),
    [scenarios, selectedId],
  );

  async function refreshScenarios() {
    const data = await api.scenarios();
    setScenarios(data.scenarios);
    return data.scenarios;
  }

  async function refreshActivity() {
    const data = await api.activity();
    setActivity(data.activity);
    return data.activity;
  }

  useEffect(() => {
    let cancelled = false;

    async function load() {
      setLoading(true);
      try {
        const [healthData, catalogData, scenariosData, activityData] =
          await Promise.all([
            api.health(),
            api.catalog(),
            api.scenarios(),
            api.activity(),
          ]);
        if (cancelled) return;
        setApiStatus(healthData.ok ? "connected" : "offline");
        setCatalog(catalogData.products);
        setScenarios(scenariosData.scenarios);
        setActivity(activityData.activity);
        const initial =
          scenariosData.scenarios.find(
            (scenario) => scenario.id === "legit-headphones-single",
          ) || scenariosData.scenarios[0];
        if (initial) setSelectedId(initial.id);
      } catch (err) {
        if (!cancelled) {
          setError(err.message);
          setApiStatus("offline");
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    }

    load();
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    const element = mainRef.current;
    if (!element) return;
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;

    function onMove(event) {
      const rect = element.getBoundingClientRect();
      element.style.setProperty("--mx", `${event.clientX - rect.left}px`);
      element.style.setProperty("--my", `${event.clientY - rect.top}px`);
    }

    element.addEventListener("pointermove", onMove);
    return () => element.removeEventListener("pointermove", onMove);
  }, []);

  async function runScenario(scenarioId, guardrailsOverride) {
    setLoading(true);
    setError("");
    setNotice("");
    try {
      const body = await api.run(scenarioId, guardrailsOverride || null);
      setCaseResult({
        scenario: body.scenario,
        guardrails: body.guardrails,
        originalGuardrails: null,
        result: body.result,
        originalResult: null,
        repair: null,
        mode: "run",
      });
      setStory(null);
      setStoryStep(0);
      setActivityEntry(null);
      setView("demo");
      await refreshActivity();
      setNotice(
        body.result.repairs?.length
          ? "Repair available. Approve a remand to retry with a new action."
          : "Run complete. The result came from the PayPermit API.",
      );
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  async function runStory() {
    setLoading(true);
    setError("");
    setNotice("");
    try {
      const data = await api.story();
      setStory(data.steps);
      setStoryStep(0);
      setCaseResult(null);
      setActivityEntry(null);
      setView("demo");
      await refreshActivity();
      setNotice("Scripted story loaded. Select a step to read its record.");
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  function selectScenario(scenarioId) {
    setSelectedId(scenarioId);
    setCaseResult(null);
    setStory(null);
    setStoryStep(0);
    setActivityEntry(null);
    setError("");
    setNotice("");
  }

  function selectStoryStep(index) {
    setStoryStep(index);
    setCaseResult(null);
    setActivityEntry(null);
    setNotice("");
  }

  function resetStory() {
    setStory(null);
    setStoryStep(0);
    setCaseResult(null);
    setNotice("");
  }

  async function handleApproveRepair(
    scenarioId,
    repairIndex,
    replacementProductId,
    guardrails,
  ) {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const replacement = replacementProductId
        ? [
            {
              action_type: "purchase",
              product_id: replacementProductId,
              quantity: 1,
            },
          ]
        : [];
      const body = await api.approveRepair(
        scenarioId,
        repairIndex,
        guardrails,
        replacement,
      );
      setCaseResult({
        scenario: body.scenario,
        guardrails: body.guardrails,
        originalGuardrails: body.original_guardrails || guardrails,
        result: body.repaired,
        originalResult: body.original,
        repair: body.repair,
        mode: "repaired",
      });
      setStory(null);
      setStoryStep(0);
      setActivityEntry(null);
      await refreshActivity();
      setNotice("Remand applied and re-proven. The original run remains in activity.");
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function handleSaveGuardrails(scenarioId, guardrails) {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      await api.putGuardrails(scenarioId, guardrails);
      await refreshScenarios();
      setNotice("Guardrails saved for this case.");
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function handleResetGuardrails(scenarioId) {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      await api.deleteGuardrails(scenarioId);
      await refreshScenarios();
      setNotice("Reset to the scenario defaults.");
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function handleRunWithRules(scenarioId, guardrails) {
    await runScenario(scenarioId, guardrails);
  }

  function selectActivityEntry(entry) {
    setActivityEntry(entry);
    setView("activity");
  }

  async function handleReplay(entryId) {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const data = await api.replay(entryId);
      setActivity((current) => [...current, data.entry]);
      setActivityEntry(data.entry);
      setNotice("Replayed from the recorded policy.");
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function handleClearActivity() {
    if (!window.confirm("Clear all local activity? This cannot be undone.")) {
      return;
    }
    setBusy(true);
    setError("");
    setNotice("");
    try {
      await api.clearActivity();
      setActivity([]);
      setActivityEntry(null);
      setNotice("Activity cleared.");
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="app-shell">
      <Topbar
        view={view}
        onView={setView}
        activityCount={activity.length}
        scenarioCount={scenarios.length}
        apiStatus={apiStatus}
      />
      <main className="main" ref={mainRef}>
        {error && (
          <div className="banner banner-error" role="alert">
            {error}
          </div>
        )}
        {notice && (
          <div className="banner banner-notice" role="status">
            {notice}
          </div>
        )}

        {view === "demo" && (
          <DemoView
            scenarios={scenarios}
            catalog={catalog}
            selectedId={selectedId}
            caseResult={caseResult}
            story={story}
            storyStep={storyStep}
            loading={loading}
            busy={busy}
            onSelectScenario={selectScenario}
            onRunScenario={runScenario}
            onApproveRepair={handleApproveRepair}
            onSelectStoryStep={selectStoryStep}
            onRunStory={runStory}
            onResetStory={resetStory}
            onOpenGuardrails={() => setView("guardrails")}
          />
        )}

        {view === "guardrails" && (
          <GuardrailsView
            scenarios={scenarios}
            selectedId={selectedId}
            onSelectScenario={selectScenario}
            onSave={handleSaveGuardrails}
            onReset={handleResetGuardrails}
            onRunWithRules={handleRunWithRules}
            loading={loading}
          />
        )}

        {view === "activity" && (
          <ActivityView
            activity={activity}
            selectedEntry={activityEntry}
            onSelectEntry={selectActivityEntry}
            onReplay={handleReplay}
            onClear={handleClearActivity}
            onGoDemo={() => setView("demo")}
            catalog={catalog}
            busy={busy}
          />
        )}

        {!selectedScenario && view === "guardrails" && scenarios.length === 0 && (
          <div className="record-placeholder">
            <h2>Loading cases…</h2>
            <p>Waiting for the local PayPermit API.</p>
          </div>
        )}
      </main>
    </div>
  );
}