import type { ReactNode } from "react";
import { Link } from "react-router";
import type { TrialSummary } from "../api/types";
import { formatEnrollment, formatMonth, listSome } from "../lib/format";
import { MAX_COMPARED, useSelection } from "../lib/selection";
import { Phase } from "./Phase";
import { SaveMenu } from "./SaveMenu";
import { Status } from "./Status";

export function CompareToggle({ trial }: { trial: TrialSummary }) {
  const { selected, toggle } = useSelection();
  const checked = selected.some((t) => t.id === trial.nct_id);
  const full = !checked && selected.length >= MAX_COMPARED;
  return (
    <label className="check compare" title={full ? `You can compare up to ${MAX_COMPARED} trials` : undefined}>
      <input
        type="checkbox"
        checked={checked}
        disabled={full}
        aria-label={`Compare ${trial.nct_id}`}
        onChange={() => toggle({ id: trial.nct_id, title: trial.brief_title })}
      />
      Compare
    </label>
  );
}

export function TrialRow({ trial, children }: { trial: TrialSummary; children?: ReactNode }) {
  return (
    <li className="trial">
      <div className="trial-main">
        <h2>
          <Link to={`/trials/${trial.nct_id}`}>{trial.brief_title}</Link>
        </h2>
        <p className="trial-key">
          <Status status={trial.overall_status} />
          <Phase phases={trial.phases} />
          <span>{trial.nct_id}</span>
        </p>
        <p className="trial-meta">
          {listSome(trial.conditions, 3)}
          <br />
          {trial.sponsor_name ?? "Sponsor not given"}
        </p>
        {children}
      </div>
      <dl className="trial-facts">
        <div>
          <dt>Participants</dt>
          <dd>{formatEnrollment(trial.enrollment_count, trial.enrollment_type)}</dd>
        </div>
        <div>
          <dt>Started</dt>
          <dd>{formatMonth(trial.start_date)}</dd>
        </div>
        <div>
          <dt>Countries</dt>
          <dd>{listSome(trial.countries, 2)}</dd>
        </div>
      </dl>
      <div className="trial-actions">
        <SaveMenu nctId={trial.nct_id} />
        <CompareToggle trial={trial} />
      </div>
    </li>
  );
}
