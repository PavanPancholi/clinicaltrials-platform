import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { Link, useSearchParams } from "react-router";
import { request } from "../api/client";
import type { Overview } from "../api/types";
import { BarList } from "../components/BarList";
import { EnrollmentChart } from "../components/EnrollmentChart";
import { Empty, ErrorNote, Loading } from "../components/Feedback";
import { Filters, SearchBox } from "../components/Filters";
import { formatCompact, formatNumber } from "../lib/format";
import { filterParams } from "../lib/filters";
import { label } from "../lib/labels";

export default function DashboardPage() {
  const [url] = useSearchParams();
  const query = filterParams(url).toString();
  const { data, error, isPlaceholderData, refetch } = useQuery({
    queryKey: ["overview", query],
    queryFn: ({ signal }) => request<Overview>(`/analytics/overview?${query}`, { signal }),
    placeholderData: keepPreviousData,
  });

  return (
    <>
      <title>Dashboard | ClinicalTrials Intelligence</title>
      <div className="page-head">
        <h1>Trial landscape</h1>
        <SearchBox placeholder="Focus on a condition, treatment or sponsor" />
      </div>
      <div className="with-sidebar">
        <Filters />
        <div aria-busy={isPlaceholderData}>
          {error && <ErrorNote error={error} retry={() => void refetch()} />}
          {!data && !error && <Loading what="dashboard" />}
          {data?.total_trials === 0 && (
            <Empty title="No trials match">
              <p>Remove a filter to see more.</p>
            </Empty>
          )}
          {data && data.total_trials > 0 && (
            <div className={isPlaceholderData ? "stale" : ""}>
              <dl className="figures">
                <div>
                  <dt>Trials</dt>
                  <dd>{formatNumber(data.total_trials)}</dd>
                </div>
                <div>
                  <dt>Recruiting now</dt>
                  <dd>{formatNumber(data.recruiting_trials)}</dd>
                </div>
                <div>
                  <dt>Participants, including planned</dt>
                  <dd title={formatNumber(data.total_enrollment)}>{formatCompact(data.total_enrollment)}</dd>
                </div>
                <div>
                  <dt>Median trial size</dt>
                  <dd>{data.median_enrollment === null ? "None" : formatNumber(Math.round(data.median_enrollment))}</dd>
                </div>
                <div>
                  <dt>Results posted</dt>
                  <dd>{Math.round((data.trials_with_results / data.total_trials) * 100)}%</dd>
                </div>
              </dl>
              <p>
                <Link to={`/?${query}`}>See these trials as a list</Link>
              </p>
              <EnrollmentChart data={data.enrollment_by_year} />
              <div className="chart-grid">
                <BarList
                  title="Phase"
                  note="Phase 1/2 and 2/3 trials count in both phases."
                  data={data.by_phase.map((p) => ({ label: p.phase, count: p.trials }))}
                  format={label}
                />
                <BarList
                  title="Median participants by phase"
                  data={data.by_phase.map((p) => ({ label: p.phase, count: Math.round(p.median_enrollment ?? 0) }))}
                  format={label}
                />
                <BarList title="Status" data={data.by_status} format={label} />
                <BarList title="Sponsor type" data={data.by_sponsor_class} format={label} />
                <BarList title="Most studied conditions" data={data.top_conditions} />
                <BarList title="Largest sponsors, by trials" data={data.top_sponsors} />
                <BarList title="Countries" note="A trial counts in every country where it runs." data={data.top_countries} />
              </div>
            </div>
          )}
        </div>
      </div>
    </>
  );
}
