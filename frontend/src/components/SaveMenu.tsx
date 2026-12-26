import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { Link, useLocation } from "react-router";
import { request } from "../api/client";
import type { CollectionDetail, CollectionSummary } from "../api/types";
import { useAuth } from "../auth/AuthContext";

export function useCollections() {
  const { user } = useAuth();
  return useQuery({
    queryKey: ["private", "collections"],
    queryFn: ({ signal }) => request<CollectionSummary[]>("/collections", { signal }),
    enabled: user !== null,
  });
}

/** Saves a trial to one or more collections, or to a new one. */
export function SaveMenu({ nctId }: { nctId: string }) {
  const { user } = useAuth();
  const location = useLocation();
  const queryClient = useQueryClient();
  const collections = useCollections();
  const [open, setOpen] = useState(false);
  const [name, setName] = useState("");
  const root = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    const close = (e: Event) => {
      const escape = e instanceof KeyboardEvent && e.key === "Escape";
      const outside = e.type === "pointerdown" && !root.current?.contains(e.target as Node);
      if (escape || outside) setOpen(false);
    };
    document.addEventListener("pointerdown", close);
    document.addEventListener("keydown", close);
    return () => {
      document.removeEventListener("pointerdown", close);
      document.removeEventListener("keydown", close);
    };
  }, [open]);

  const refresh = () => queryClient.invalidateQueries({ queryKey: ["private", "collections"] });
  const add = (id: string) =>
    request(`/collections/${id}/trials`, { method: "POST", body: { nct_id: nctId } });
  const toggle = useMutation({
    mutationFn: (c: CollectionSummary) =>
      c.trial_ids.includes(nctId)
        ? request(`/collections/${c.id}/trials/${nctId}`, { method: "DELETE" })
        : add(c.id),
    onSettled: refresh,
  });
  const create = useMutation({
    mutationFn: async () => {
      const created = await request<CollectionDetail>("/collections", { method: "POST", body: { name } });
      await add(created.id);
    },
    onSuccess: () => setName(""),
    onSettled: refresh,
  });

  if (!user) {
    return (
      <Link className="button" to="/login" state={{ from: location.pathname + location.search }}>
        Save
      </Link>
    );
  }

  const saved = collections.data?.some((c) => c.trial_ids.includes(nctId)) ?? false;
  const error = toggle.error ?? create.error ?? collections.error;
  return (
    <div className="menu" ref={root}>
      <button type="button" aria-expanded={open} aria-label={`${saved ? "Saved" : "Save"} ${nctId}`} onClick={() => setOpen(!open)}>
        {saved ? "Saved" : "Save"}
      </button>
      {open && (
        <div className="menu-panel">
          {collections.data?.map((c) => (
            <label key={c.id} className="check">
              <input
                type="checkbox"
                checked={c.trial_ids.includes(nctId)}
                disabled={toggle.isPending}
                onChange={() => toggle.mutate(c)}
              />
              {c.name}
            </label>
          ))}
          <form
            onSubmit={(e) => {
              e.preventDefault();
              if (name.trim()) create.mutate();
            }}
          >
            <input
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="New collection"
              aria-label="New collection name"
              maxLength={100}
            />
            <button type="submit" disabled={create.isPending || !name.trim()}>
              Create
            </button>
          </form>
          {error && <p className="form-error" role="alert">{error.message}</p>}
        </div>
      )}
    </div>
  );
}
