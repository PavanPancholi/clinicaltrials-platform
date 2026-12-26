import { phaseLabel } from "../lib/labels";

const STEPS = ["1", "2", "3", "4"];

/** Shows where a trial sits on the way from first tests in people to monitoring after approval. */
export function Phase({ phases }: { phases: string[] }) {
  const active = new Set(phases.map((p) => p.replace(/\D/g, "")).filter(Boolean));
  return (
    <span className="phase">
      {active.size > 0 && (
        <span className="phase-track" aria-hidden="true">
          {STEPS.map((step) => (
            <i key={step} className={active.has(step) ? "on" : ""} />
          ))}
        </span>
      )}
      {phaseLabel(phases)}
    </span>
  );
}
