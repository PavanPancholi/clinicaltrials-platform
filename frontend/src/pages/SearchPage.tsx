import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { Link, useSearchParams } from "react-router";
import { request } from "../api/client";
import type { Page, TrialSummary } from "../api/types";
import { hasRole, useAuth } from "../auth/AuthContext";
import { Empty, ErrorNote, Loading } from "../components/Feedback";
import { Filters, SearchBox, useFacets } from "../components/Filters";
import { TrialRow } from "../components/TrialRow";
import { formatMoment, plural } from "../lib/format";
import { filterParams, withValue } from "../lib/filters";

const PAGE_SIZE = 20;
const MAX_PAGE = 500; // the API's limit

export function SearchPage() {
  const [url, setUrl] = useSearchParams();
  const { user } = useAuth();
  const facets = useFacets();
  const params = filterParams(url, ["sort", "page"]);
  const query = params.toString();
  const page = Number(url.get("page") ?? 1);

  const { data, error, isPending, isPlaceholderData, refetch } = useQuery({
    queryKey: ["trials", query],
    queryFn: ({ signal }) => request<Page<TrialSummary>>(`/trials?${query}`, { signal }),
    placeholderData: keepPreviousData,
  });
  const pages = data ? Math.min(Math.ceil(data.total / PAGE_SIZE), MAX_PAGE) : 0;

  const goTo = (target: number) => {
    setUrl(withValue(url, "page", target > 1 ? String(target) : ""));
    window.scrollTo(0, 0);
  };

  return (
    <>
      <title>Search trials | ClinicalTrials Intelligence</title>
      <div className="page-head">
        <h1>Find clinical trials</h1>
        <SearchBox placeholder="Condition, treatment, sponsor or NCT number" />
        {facets.data?.last_synced_at && (
          <p className="note">
            {plural(facets.data.total_trials, "trial")} stored here, last updated{" "}
            {formatMoment(facets.data.last_synced_at)}
          </p>
        )}
      </div>
      <div className="with-sidebar">
        <Filters />
        <section aria-label="Results" aria-busy={isPlaceholderData}>
          {isPending && <Loading what="trials" />}
          {error && <ErrorNote error={error} retry={() => void refetch()} />}
          {data && (
            <>
              <div className="results-head">
                <p role="status">
                  <strong>{plural(data.total, "trial")}</strong>
                  {query && " found"}
                </p>
                <label>
                  Sort by{" "}
                  <select
                    value={url.get("sort") ?? "relevance"}
                    onChange={(e) => setUrl(withValue(url, "sort", e.target.value), { replace: true })}
                  >
                    <option value="relevance">Best match</option>
                    <option value="updated">Recently updated</option>
                    <option value="start_date">Newest start date</option>
                    <option value="enrollment">Most participants</option>
                  </select>
                </label>
              </div>
              {data.items.length === 0 ? (
                <Empty title="No trials match">
                  <p>Try fewer filters or a broader term. You can also open a trial by its NCT number.</p>
                  {hasRole(user, "researcher") && (
                    <p>
                      Or <Link to="/imports">import more trials</Link> from ClinicalTrials.gov.
                    </p>
                  )}
                </Empty>
              ) : (
                <ul className={`trials ${isPlaceholderData ? "stale" : ""}`}>
                  {data.items.map((trial) => (
                    <TrialRow key={trial.nct_id} trial={trial} />
                  ))}
                </ul>
              )}
              {pages > 1 && (
                <nav className="pager" aria-label="Result pages">
                  <button type="button" disabled={page <= 1} onClick={() => goTo(page - 1)}>
                    Previous
                  </button>
                  <span>
                    Page {page} of {pages}
                  </span>
                  <button type="button" disabled={page >= pages} onClick={() => goTo(page + 1)}>
                    Next
                  </button>
                </nav>
              )}
            </>
          )}
        </section>
      </div>
    </>
  );
}
