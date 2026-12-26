import type { TrialSummary } from "../api/types";

export interface TimelineRow {
  id: string;
  /** Percent of the axis, 0 to 100. Null when the record has no start or no end date. */
  start: number | null;
  primary: number | null;
  end: number | null;
}
export interface Timeline {
  rows: TimelineRow[];
  years: { year: number; at: number }[];
  today: number | null;
}

type Dates = Pick<TrialSummary, "nct_id" | "start_date" | "primary_completion_date" | "completion_date">;

/** Places several trials on one shared axis that covers whole years. */
export function buildTimeline(trials: Dates[], now: Date): Timeline | null {
  const time = (d: string | null) => (d ? Date.parse(d) : null);
  const all = trials
    .flatMap((t) => [time(t.start_date), time(t.primary_completion_date), time(t.completion_date)])
    .filter((t) => t !== null);
  if (all.length === 0) return null;

  const firstYear = new Date(Math.min(...all)).getUTCFullYear();
  const lastYear = new Date(Math.max(...all)).getUTCFullYear() + 1;
  const from = Date.UTC(firstYear, 0);
  const span = Date.UTC(lastYear, 0) - from;
  const at = (t: number) => ((t - from) / span) * 100;
  const place = (d: string | null) => {
    const t = time(d);
    return t === null ? null : at(t);
  };

  const step = Math.max(1, Math.ceil((lastYear - firstYear) / 8));
  const years = [];
  for (let year = firstYear; year <= lastYear; year += step) years.push({ year, at: at(Date.UTC(year, 0)) });
  const today = at(now.getTime());

  return {
    rows: trials.map((t) => ({
      id: t.nct_id,
      start: place(t.start_date),
      primary: place(t.primary_completion_date),
      end: place(t.completion_date) ?? place(t.primary_completion_date),
    })),
    years,
    today: today >= 0 && today <= 100 ? today : null,
  };
}
