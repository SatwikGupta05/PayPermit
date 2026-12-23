const JSON_HEADERS = { "Content-Type": "application/json" };

async function request(path, options = {}) {
  const response = await fetch(path, {
    ...options,
    headers: {
      Accept: "application/json",
      ...(options.body ? JSON_HEADERS : {}),
      ...(options.headers || {}),
    },
  });

  const text = await response.text();
  let data = null;
  if (text) {
    try {
      data = JSON.parse(text);
    } catch {
      data = text;
    }
  }

  if (!response.ok) {
    const detail =
      data && typeof data === "object" && data.detail
        ? data.detail
        : data && typeof data === "object" && data.error
          ? data.error
          : response.statusText;
    const message =
      typeof detail === "string"
        ? detail
        : JSON.stringify(detail);
    throw new Error(message || `Request failed (${response.status})`);
  }

  return data;
}

export const api = {
  health: () => request("/api/health"),
  catalog: () => request("/api/catalog"),
  scenarios: () => request("/api/scenarios"),
  run: (scenarioId, guardrails, replacementActions) =>
    request("/api/run", {
      method: "POST",
      body: JSON.stringify({
        scenario_id: scenarioId,
        ...(guardrails ? { guardrails } : {}),
        ...(replacementActions && replacementActions.length
          ? { replacement_actions: replacementActions }
          : {}),
      }),
    }),
  approveRepair: (scenarioId, repairIndex, guardrails, replacementActions) =>
    request("/api/repair/approve", {
      method: "POST",
      body: JSON.stringify({
        scenario_id: scenarioId,
        repair_index: repairIndex,
        ...(guardrails ? { guardrails } : {}),
        ...(replacementActions && replacementActions.length
          ? { replacement_actions: replacementActions }
          : {}),
      }),
    }),
  story: () => request("/api/demo/story"),
  activity: () => request("/api/activity"),
  replay: (entryId) =>
    request(`/api/activity/${encodeURIComponent(entryId)}/replay`, {
      method: "POST",
    }),
  clearActivity: () => request("/api/activity", { method: "DELETE" }),
  putGuardrails: (scenarioId, guardrails) =>
    request("/api/guardrails", {
      method: "PUT",
      body: JSON.stringify({ scenario_id: scenarioId, guardrails }),
    }),
  deleteGuardrails: (scenarioId) =>
    request(`/api/guardrails/${encodeURIComponent(scenarioId)}`, {
      method: "DELETE",
    }),
};