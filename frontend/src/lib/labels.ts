export const STATUSES = [
  "RECRUITING",
  "NOT_YET_RECRUITING",
  "ENROLLING_BY_INVITATION",
  "ACTIVE_NOT_RECRUITING",
  "COMPLETED",
  "SUSPENDED",
  "TERMINATED",
  "WITHDRAWN",
  "UNKNOWN",
] as const;
export const PHASES = ["EARLY_PHASE1", "PHASE1", "PHASE2", "PHASE3", "PHASE4", "NA"] as const;
export const SPONSOR_CLASSES = ["INDUSTRY", "NIH", "FED", "OTHER_GOV", "NETWORK", "OTHER"] as const;

const SPECIAL: Record<string, string> = {
  EARLY_PHASE1: "Early phase 1",
  PHASE1: "Phase 1",
  PHASE2: "Phase 2",
  PHASE3: "Phase 3",
  PHASE4: "Phase 4",
  NA: "Not applicable",
  ACTIVE_NOT_RECRUITING: "Active, not recruiting",
  NIH: "NIH",
  FED: "U.S. federal agency",
  OTHER_GOV: "Other government",
  INDIV: "Individual",
  OTHER: "University, hospital or other",
  NETWORK: "Research network",
};

/** Readable names for ClinicalTrials.gov codes. */
export function label(code: string | null | undefined): string {
  if (!code) return "Not given";
  return SPECIAL[code] ?? (code.charAt(0) + code.slice(1).toLowerCase()).replaceAll("_", " ");
}

/** "Phase 1/2" for trials that span two phases. */
export function phaseLabel(phases: string[]): string {
  if (phases.length === 0) return "No phase given";
  if (phases.length === 1) return phases[0] === "NA" ? "No phase" : label(phases[0]);
  return `Phase ${phases.map((p) => p.replace(/\D/g, "")).join("/")}`;
}
