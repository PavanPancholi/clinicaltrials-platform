import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect } from "react";
import { request } from "../api/client";
import type { ImportJob } from "../api/types";
import { Empty, ErrorNote, Loading } from "../components/Feedback";
import { formatMoment, formatNumber } from "../lib/format";

const isActive = (job: ImportJob) => job.status === "queued" || job.status === "running";

export function ImportsPage() {
  const queryClient = useQueryClient();
  const { data, error, refetch } = useQuery({
    queryKey: ["private", "imports"],
    queryFn: ({ signal }) => request<ImportJob[]>("/imports", { signal }),
    // Poll only while something is running.
    refetchInterval: (query) => (query.state.data?.some(isActive) ? 1500 : false),
  });
  const running = data?.some(isActive) ?? false;

  useEffect(() => {
    // When imports finish, everything cached about trials may be out of date.
    if (!running) {
      for (const key of ["trials", "facets", "overview", "trial", "compare"]) {
        void queryClient.invalidateQueries({ queryKey: [key] });
      }
    }
  }, [running, queryClient]);

  const start = useMutation({
    mutationFn: (form: FormData) =>
      request<ImportJob>("/imports", {
        method: "POST",
        body: {
          condition: form.get("condition"),
          term: form.get("term"),
          max_studies: Number(form.get("max_studies")),
        },
      }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["private", "imports"] }),
  });

  return (
    <>
      <title>Imports | ClinicalTrials Intelligence</title>
      <div className="page-head">
        <h1>Import trials</h1>
        <p>
          Copies matching studies from ClinicalTrials.gov. Importing a trial again updates it. You can leave
          this page while an import runs.
        </p>
      </div>
      <form
        className="inline-form"
        onSubmit={(e) => {
          e.preventDefault();
          start.mutate(new FormData(e.currentTarget));
        }}
      >
        <label className="field grow">
          Condition
          <input name="condition" placeholder="type 2 diabetes" maxLength={200} />
        </label>
        <label className="field grow">
          Other words (optional)
          <input name="term" placeholder="semaglutide" maxLength={200} />
        </label>
        <label className="field">
          At most
          <input name="max_studies" type="number" min={1} max={5000} defaultValue={500} required />
        </label>
        <button type="submit" className="primary" disabled={start.isPending}>
          Start import
        </button>
      </form>
      {start.error && <p className="form-error" role="alert">{start.error.message}</p>}
      {error && <ErrorNote error={error} retry={() => void refetch()} />}
      {!data && !error && <Loading what="imports" />}
      {data?.length === 0 && (
        <Empty title="Nothing imported yet">
          <p>Start with a condition you know well.</p>
        </Empty>
      )}
      <ul className="rows">
        {data?.map((job) => (
          <ImportRow key={job.id} job={job} />
        ))}
      </ul>
    </>
  );
}

function ImportRow({ job }: { job: ImportJob }) {
  const target = Math.min(job.max_studies, job.total_available ?? job.max_studies);
  const text = {
    queued: "Waiting to start",
    running: `${formatNumber(job.processed)} of ${formatNumber(target)}`,
    succeeded: `${formatNumber(job.processed - job.skipped)} trials imported`,
    failed: `Stopped after ${formatNumber(job.processed)}: ${job.error ?? "unknown error"}`,
  }[job.status];
  return (
    <li>
      <strong>{[job.condition, job.term].filter(Boolean).join(", ")}</strong>
      <span className={job.status === "failed" ? "form-error" : ""}>
        {isActive(job) && <progress max={target} value={job.processed} aria-label="Import progress" />} {text}
      </span>
      <span className="note">{formatMoment(job.created_at)}</span>
    </li>
  );
}
