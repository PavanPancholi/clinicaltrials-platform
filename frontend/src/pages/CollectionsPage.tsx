import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router";
import { request } from "../api/client";
import type { CollectionDetail } from "../api/types";
import { Empty, ErrorNote, Loading } from "../components/Feedback";
import { useCollections } from "../components/SaveMenu";
import { plural } from "../lib/format";

export function CollectionsPage() {
  const queryClient = useQueryClient();
  const { data, error, refetch } = useCollections();
  const create = useMutation({
    mutationFn: (form: FormData) =>
      request<CollectionDetail>("/collections", { method: "POST", body: Object.fromEntries(form) }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["private", "collections"] }),
  });

  return (
    <>
      <title>Collections | ClinicalTrials Intelligence</title>
      <div className="page-head">
        <h1>Your collections</h1>
      </div>
      <form
        className="inline-form"
        onSubmit={(e) => {
          e.preventDefault();
          const form = e.currentTarget;
          create.mutate(new FormData(form), { onSuccess: () => form.reset() });
        }}
      >
        <label className="field">
          Name
          <input name="name" required maxLength={100} />
        </label>
        <label className="field grow">
          Description (optional)
          <input name="description" maxLength={500} />
        </label>
        <button type="submit" className="primary" disabled={create.isPending}>
          Create collection
        </button>
      </form>
      {create.error && <p className="form-error" role="alert">{create.error.message}</p>}
      {error && <ErrorNote error={error} retry={() => void refetch()} />}
      {!data && !error && <Loading what="collections" />}
      {data?.length === 0 && (
        <Empty title="No collections yet">
          <p>
            Create one above, or press “Save” on a trial in <Link to="/">search</Link>.
          </p>
        </Empty>
      )}
      <ul className="rows">
        {data?.map((c) => (
          <li key={c.id}>
            <Link to={`/collections/${c.id}`}>{c.name}</Link>
            <span>{c.description}</span>
            <span className="note">{plural(c.trial_ids.length, "trial")}</span>
          </li>
        ))}
      </ul>
    </>
  );
}
