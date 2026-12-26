import { useQuery } from "@tanstack/react-query";
import { useParams } from "react-router";
import { request } from "../api/client";
import type { TrialDetail } from "../api/types";
import { ErrorNote, Loading } from "../components/Feedback";
import { Phase } from "../components/Phase";
import { SaveMenu } from "../components/SaveMenu";
import { Status } from "../components/Status";
import { CompareToggle } from "../components/TrialRow";
import { formatEnrollment, formatMoment, formatMonth, plural } from "../lib/format";
import { label } from "../lib/labels";

export function TrialPage() {
  const { nctId = "" } = useParams();
  const { data: trial, error, refetch } = useQuery({
    queryKey: ["trial", nctId],
    queryFn: ({ signal }) => request<TrialDetail>(`/trials/${encodeURIComponent(nctId)}`, { signal }),
  });
  if (error) return <ErrorNote error={error} retry={() => void refetch()} />;
  if (!trial) return <Loading what="trial" />;

  const design: [string, string][] = [
    ["Study type", label(trial.study_type)],
    ["Purpose", label(trial.primary_purpose)],
    ["Allocation", label(trial.allocation)],
    ["Design", label(trial.intervention_model)],
    ["Masking", label(trial.masking)],
    ["Sponsor type", label(trial.sponsor_class)],
    ["Results posted", trial.has_results ? "Yes" : "No"],
  ];
  const ages = [trial.minimum_age ?? "No minimum", trial.maximum_age ?? "no maximum"].join(" to ");

  return (
    <article className="detail">
      <title>{`${trial.nct_id} | ClinicalTrials Intelligence`}</title>
      <header className="page-head">
        <p className="trial-key">
          <Status status={trial.overall_status} />
          <Phase phases={trial.phases} />
          <span>{trial.nct_id}</span>
        </p>
        <h1>{trial.brief_title}</h1>
        <p>{trial.sponsor_name}</p>
        <div className="actions">
          <SaveMenu nctId={trial.nct_id} />
          <CompareToggle trial={trial} />
          <a href={`https://clinicaltrials.gov/study/${trial.nct_id}`}>View on ClinicalTrials.gov</a>
        </div>
      </header>

      <dl className="figures">
        <div>
          <dt>Participants</dt>
          <dd>{formatEnrollment(trial.enrollment_count, trial.enrollment_type)}</dd>
        </div>
        <div>
          <dt>Started</dt>
          <dd>{formatMonth(trial.start_date)}</dd>
        </div>
        <div>
          <dt>Completion</dt>
          <dd>{formatMonth(trial.completion_date)}</dd>
        </div>
        <div>
          <dt>Sites</dt>
          <dd>{trial.location_count}</dd>
        </div>
      </dl>

      <div className="detail-body">
        <div>
          {trial.brief_summary && (
            <section>
              <h2>Summary</h2>
              <p className="prose">{trial.brief_summary}</p>
            </section>
          )}
          {trial.interventions.length > 0 && (
            <section>
              <h2>What is being tested</h2>
              <ul className="plain">
                {trial.interventions.map((i, n) => (
                  <li key={n}>
                    <strong>{i.name}</strong> <span className="note">{label(i.type)}</span>
                    {i.description && <p className="prose">{i.description}</p>}
                  </li>
                ))}
              </ul>
            </section>
          )}
          {trial.primary_outcomes.length > 0 && (
            <section>
              <h2>What is being measured</h2>
              <ul className="plain">
                {trial.primary_outcomes.map((o, n) => (
                  <li key={n}>
                    {o.measure}
                    {o.time_frame && <p className="note">{o.time_frame}</p>}
                  </li>
                ))}
              </ul>
            </section>
          )}
          <section>
            <h2>Who can take part</h2>
            <p>
              Ages: {ages}. Sex: {label(trial.sex)}. Healthy volunteers:{" "}
              {trial.healthy_volunteers === null ? "not given" : trial.healthy_volunteers ? "yes" : "no"}.
            </p>
            {trial.eligibility_criteria && <p className="prose">{trial.eligibility_criteria}</p>}
          </section>
        </div>
        <aside>
          <section>
            <h2>Conditions</h2>
            <ul>
              {trial.conditions.map((c) => (
                <li key={c}>{c}</li>
              ))}
            </ul>
          </section>
          <section>
            <h2>Study design</h2>
            <dl className="pairs">
              {design.map(([name, value]) => (
                <div key={name}>
                  <dt>{name}</dt>
                  <dd>{value}</dd>
                </div>
              ))}
            </dl>
          </section>
          <section>
            <h2>{plural(trial.countries.length, "country", "countries")}</h2>
            <p>{trial.countries.join(", ") || "Not given"}</p>
          </section>
          <p className="note">Copied from ClinicalTrials.gov on {formatMoment(trial.synced_at)}.</p>
        </aside>
      </div>
    </article>
  );
}
