import { resultTone, sealText } from "../format.js";
import { Seal } from "./Seal.jsx";

export function StoryPanel({ steps, activeIndex, onSelect }) {
  return (
    <ol className="story-list">
      {steps.map((step, index) => {
        const isRepair = step.kind === "repair";
        const result = isRepair ? step.repaired : step.result;
        const repairs = step.repairs || [];
        const tone = isRepair ? "remand" : resultTone(result);
        const label = isRepair ? "REMANDED" : sealText(result);
        return (
          <li key={step.index}>
            <button
              type="button"
              className={`story-step ${index === activeIndex ? "is-active" : ""}`}
              onClick={() => onSelect(index)}
              aria-current={index === activeIndex ? "step" : undefined}
            >
              <span className="story-no">{String(index + 1).padStart(2, "0")}</span>
              <span className="story-body">
                <strong>{step.label}</strong>
                <span>
                  {isRepair
                    ? "Remand + replacement"
                    : `${result.settled} settled / ${result.blocked} blocked`}
                  {repairs.length > 0 && " · repair available"}
                </span>
              </span>
              <Seal text={label} tone={tone} small />
            </button>
          </li>
        );
      })}
    </ol>
  );
}