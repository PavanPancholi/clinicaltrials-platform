import { useMutation, useQuery } from "@tanstack/react-query";
import { type ReactNode, useMemo, useState } from "react";
import { Link, useSearchParams } from "react-router";
import { download, request } from "../api/client";
import type { Comparison, TrialDetail } from "../api/types";
import { compareUrl } from "../components/CompareTray";
import { Empty, ErrorNote, Loading } from "../components/Feedback";
import { Phase } from "../components/Phase";
import { Status } from "../components/Status";
import { formatEnrollment, formatMonth, listSome } from "../lib/format";
import { label } from "../lib/labels";
import { useSelection } from "../lib/selection";
import { buildTimeline } from "../lib/timeline";

/** Each row names the API fields it shows, so it can be marked when any of them differ. */
const ROWS: { name: string; fields: string[]; show: (t: TrialDetail) => ReactNode }[] = [
  { name: "Status", fields: ["overall_status"], show: (t) => <Status status={t.overall_status} /> },
  { name: "Phase", fields: ["phases"], show: (t) => <Phase phases={t.phases} /> },
  {
    name: "Participants",
    fields: ["enrollment_count", "enrollment_type"],
    show: (t) => formatEnrollment(t.enrollment_count, t.enrollment_type),
  },
  { name: "Sponsor", fields: ["sponsor_name"], show: (t) => t.sponsor_name ?? "Not given" },
  { name: "Conditions", fields: ["conditions"], show: (t) => listSome(t.conditions, 6) },
  { name: "Treatments", fields: ["interventions"], show: (t) => listSome(t.interventions.map((i) => i.name), 6) },
  { name: "Primary outcomes", fields: ["primary_outcomes"], show: (t) => listSome(t.primary_outcomes.map((o) => o.measure), 3) },
  { name: "Study type", fields: ["study_type"], show: (t) => label(t.study_type) },
  { name: "Purpose", fields: ["primary_purpose"], show: (t) => label(t.primary_purpose) },
  { name: "Allocation", fields: ["allocation"], show: (t) => label(t.allocation) },
  { name: "Design", fields: ["intervention_model"], show: (t) => label(t.intervention_model) },
  { name: "Masking", fields: ["masking"], show: (t) => label(t.masking) },
  {
    name: "Ages",
    fields: ["minimum_age", "maximum_age"],
    show: (t) => `${t.minimum_age ?? "No minimum"} to ${t.maximum_age ?? "no maximum"}`,
  },
  { name: "Sex", fields: ["sex"], show: (t) => label(t.sex) },
  { name: "Countries", fields: ["countries"], show: (t) => listSome(t.countries, 8) },
  { name: "Results posted", fields: ["has_results"], show: (t) => (t.has_results ? "Yes" : "No") },
];

export function ComparePage() {
  const [url] = useSearchParams();
  const { selected, toggle } = useSelection();
  const [onlyDifferences, setOnlyDifferences] = useState(false);
  const ids = url.getAll("id");
  const query = new URLSearchParams(ids.map((id) => ["id", id])).toString();
  const { data, error, refetch } = useQuery({
    queryKey: ["compare", query],
    queryFn: ({ signal }) => request<Comparison>(`/trials/compare?${query}`, { signal }),
    enabled: ids.length >= 2,
  });
  const report = useMutation({
    mutationFn: () => download(`/trials/compare/report?${query}`, "trial-comparison.pdf"),
  });

  if (ids.length < 2) {
    return (
      <Empty title="Pick trials to compare">
        <p>
          Tick “Compare” on two to four trials in <Link to="/">search</Link>.
        </p>
      </Empty>
    );
  }
  if (error) return <ErrorNote error={error} retry={() => void refetch()} />;
  if (!data) return <Loading what="comparison" />;

  const differing = new Set(data.differing_fields);
  const rows = ROWS.map((row) => ({ ...row, differs: row.fields.some((f) => differing.has(f)) }));

  return (
    <>
      <title>Compare trials | ClinicalTrials Intelligence</title>
      <div className="page-head">
        <h1>Compare {data.trials.length} trials</h1>
        <div className="actions">
          <button type="button" className="primary" disabled={report.isPending} onClick={() => report.mutate()}>
            {report.isPending ? "Preparing PDF…" : "Download PDF"}
          </button>
          <label className="check">
            <input type="checkbox" checked={onlyDifferences} onChange={(e) => setOnlyDifferences(e.target.checked)} />
            Show only differences
          </label>
        </div>
        {report.error && <p className="form-error" role="alert">{report.error.message}</p>}
      </div>

      <TimelineChart trials={data.trials} />

      <p className="note">
        {data.shared_conditions.length > 0 && `All study ${data.shared_conditions.join(", ")}. `}
        {data.shared_countries.length > 0 && `All run in ${listSome(data.shared_countries, 6)}. `}
        Highlighted rows differ.
      </p>
      <div className="scroll">
        <table className="compare-table">
          <thead>
            <tr>
              <td />
              {data.trials.map((t) => (
                <th key={t.nct_id} scope="col">
                  <Link to={`/trials/${t.nct_id}`}>{t.brief_title}</Link>
                  <span className="note">{t.nct_id}</span>
                  {data.trials.length > 2 && (
                    <Link
                      className="note"
                      to={compareUrl(ids.filter((id) => id.toUpperCase() !== t.nct_id))}
                      onClick={() => {
                        const match = selected.find((s) => s.id === t.nct_id);
                        if (match) toggle(match);
                      }}
                    >
                      Remove
                    </Link>
                  )}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows
              .filter((r) => r.differs || !onlyDifferences)
              .map((row) => (
                <tr key={row.name} className={row.differs ? "differs" : ""}>
                  <th scope="row">{row.name}</th>
                  {data.trials.map((t) => (
                    <td key={t.nct_id}>{row.show(t)}</td>
                  ))}
                </tr>
              ))}
          </tbody>
        </table>
      </div>
    </>
  );
}

function TimelineChart({ trials }: { trials: TrialDetail[] }) {
  const timeline = useMemo(() => buildTimeline(trials, new Date()), [trials]);
  if (!timeline) return null;
  return (
    <section className="timeline" aria-label="Timelines">
      <h2>When each trial runs</h2>
      <p className="note">
        <i className="key main" /> Start to primary completion <i className="key tail" /> Follow-up until
        completion
      </p>
      <div className="timeline-plot">
        <div className="timeline-grid" aria-hidden="true">
          {timeline.years.map((y) => (
            <span key={y.year} style={{ left: `${y.at}%` }}>
              {y.at < 95 && y.year}
            </span>
          ))}
          {timeline.today !== null && (
            <span className="today" style={{ left: `${timeline.today}%` }}>
              Today
            </span>
          )}
        </div>
        <ul>
          {timeline.rows.map((row, i) => {
            const trial = trials[i];
            if (!trial) return null;
            const dates = `${formatMonth(trial.start_date)} to ${formatMonth(trial.completion_date ?? trial.primary_completion_date)}`;
            return (
              <li key={row.id} title={`${trial.brief_title}: ${dates}`}>
                <span className="timeline-label">
                  {row.id} <span className="note">{dates}</span>
                </span>
                <span className="timeline-lane">
                  {row.start !== null && row.end !== null && (
                    <>
                      <i className="tail" style={{ left: `${row.start}%`, width: `${row.end - row.start}%` }} />
                      {row.primary !== null && (
                        <i className="main" style={{ left: `${row.start}%`, width: `${row.primary - row.start}%` }} />
                      )}
                    </>
                  )}
                </span>
              </li>
            );
          })}
        </ul>
      </div>
    </section>
  );
}
