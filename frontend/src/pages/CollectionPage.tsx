import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router";
import { download, request } from "../api/client";
import type { CollectionDetail } from "../api/types";
import { Empty, ErrorNote, Loading } from "../components/Feedback";
import { TrialRow } from "../components/TrialRow";

export function CollectionPage() {
  const { id = "" } = useParams();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [confirming, setConfirming] = useState(false);
  // Sits under "collections", so saving or removing a trial anywhere refreshes this page too.
  const key = ["private", "collections", id];
  const { data, error, refetch } = useQuery({
    queryKey: key,
    queryFn: ({ signal }) => request<CollectionDetail>(`/collections/${id}`, { signal }),
  });
  const report = useMutation({
    mutationFn: () => download(`/collections/${id}/report`, `${data?.name ?? "collection"}.pdf`),
  });
  const remove = useMutation({
    mutationFn: () => request(`/collections/${id}`, { method: "DELETE" }),
    onSuccess: async () => {
      await navigate("/collections");
      queryClient.removeQueries({ queryKey: key });
      await queryClient.invalidateQueries({ queryKey: ["private", "collections"] });
    },
  });

  if (error) return <ErrorNote error={error} retry={() => void refetch()} />;
  if (!data) return <Loading what="collection" />;
  const actionError = report.error ?? remove.error;
  return (
    <>
      <title>{`${data.name} | ClinicalTrials Intelligence`}</title>
      <div className="page-head">
        <Link to="/collections">All collections</Link>
        <h1>{data.name}</h1>
        {data.description && <p>{data.description}</p>}
        <div className="actions">
          <button
            type="button"
            className="primary"
            disabled={report.isPending || data.items.length === 0}
            onClick={() => report.mutate()}
          >
            {report.isPending ? "Preparing PDF…" : "Download PDF"}
          </button>
          {confirming ? (
            <>
              <button type="button" className="danger" disabled={remove.isPending} onClick={() => remove.mutate()}>
                Delete collection and its notes
              </button>
              <button type="button" onClick={() => setConfirming(false)}>
                Keep it
              </button>
            </>
          ) : (
            <button type="button" onClick={() => setConfirming(true)}>
              Delete collection
            </button>
          )}
        </div>
        {actionError && <p className="form-error" role="alert">{actionError.message}</p>}
      </div>
      {data.items.length === 0 ? (
        <Empty title="This collection is empty">
          <p>
            Press “Save” on a trial in <Link to="/">search</Link> to add it here.
          </p>
        </Empty>
      ) : (
        <ul className="trials">
          {data.items.map((item) => (
            <TrialRow key={item.trial.nct_id} trial={item.trial}>
              <Note collectionId={id} nctId={item.trial.nct_id} saved={item.note} />
            </TrialRow>
          ))}
        </ul>
      )}
    </>
  );
}

function Note({ collectionId, nctId, saved }: { collectionId: string; nctId: string; saved: string }) {
  const queryClient = useQueryClient();
  const [text, setText] = useState(saved);
  const save = useMutation({
    mutationFn: () =>
      request(`/collections/${collectionId}/trials/${nctId}`, { method: "PATCH", body: { note: text } }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["private", "collections", collectionId] }),
  });
  const changed = text.trim() !== saved;
  return (
    <div className="trial-note">
      <textarea
        rows={2}
        value={text}
        maxLength={1000}
        placeholder="Add a note"
        aria-label={`Note on ${nctId}`}
        onChange={(e) => setText(e.target.value)}
      />
      {changed && (
        <button type="button" disabled={save.isPending} onClick={() => save.mutate()}>
          Save note
        </button>
      )}
      {save.error && <p className="form-error" role="alert">{save.error.message}</p>}
    </div>
  );
}
