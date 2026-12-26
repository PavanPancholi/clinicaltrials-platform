import { useQuery } from "@tanstack/react-query";
import { useSearchParams } from "react-router";
import { request } from "../api/client";
import type { Facets } from "../api/types";
import { filterParams, type MultiKey, withToggled, withValue } from "../lib/filters";
import { label, PHASES, SPONSOR_CLASSES, STATUSES } from "../lib/labels";

/** The filter controls shared by search and the dashboard. State lives in the URL. */
export function Filters() {
  const [url, setUrl] = useSearchParams();
  const facets = useFacets();
  const active = [...filterParams(url).keys()].length;

  const setField = (key: string) => (e: { target: { value: string } }) =>
    setUrl(withValue(url, key, e.target.value), { replace: true });

  const checkboxes = (title: string, key: MultiKey, options: readonly string[]) => (
    <fieldset>
      <legend>{title}</legend>
      {options.map((option) => (
        <label key={option} className="check">
          <input
            type="checkbox"
            checked={url.getAll(key).includes(option)}
            onChange={() => setUrl(withToggled(url, key, option), { replace: true })}
          />
          {label(option)}
        </label>
      ))}
    </fieldset>
  );

  return (
    <details className="filters" open={window.matchMedia("(min-width: 60rem)").matches}>
      <summary>Filters{active > 0 && ` (${active})`}</summary>
      {active > 0 && (
        <button type="button" className="link" onClick={() => setUrl(new URLSearchParams())}>
          Clear search and filters
        </button>
      )}
      {checkboxes("Status", "status", STATUSES)}
      {checkboxes("Phase", "phase", PHASES)}
      <label className="field">
        Country
        <select value={url.get("country") ?? ""} onChange={setField("country")}>
          <option value="">Any country</option>
          {facets.data?.countries.map((c) => <option key={c}>{c}</option>)}
        </select>
      </label>
      <label className="field">
        Study type
        <select value={url.get("study_type") ?? ""} onChange={setField("study_type")}>
          <option value="">Any type</option>
          <option value="INTERVENTIONAL">Interventional</option>
          <option value="OBSERVATIONAL">Observational</option>
          <option value="EXPANDED_ACCESS">Expanded access</option>
        </select>
      </label>
      <fieldset className="pair">
        <legend>Started between</legend>
        <input type="date" aria-label="Started from" value={url.get("start_from") ?? ""} onChange={setField("start_from")} />
        <input type="date" aria-label="Started until" value={url.get("start_to") ?? ""} onChange={setField("start_to")} />
      </fieldset>
      <label className="field">
        Participants, at least
        <input type="number" min={0} inputMode="numeric" value={url.get("min_enrollment") ?? ""} onChange={setField("min_enrollment")} />
      </label>
      <label className="check">
        <input
          type="checkbox"
          checked={url.get("has_results") === "true"}
          onChange={(e) =>
            setUrl(withValue(url, "has_results", e.target.checked ? "true" : ""), { replace: true })
          }
        />
        Has posted results
      </label>
      {checkboxes("Sponsor", "sponsor_class", SPONSOR_CLASSES)}
    </details>
  );
}

export function useFacets() {
  return useQuery({
    queryKey: ["facets"],
    queryFn: ({ signal }) => request<Facets>("/trials/facets", { signal }),
  });
}

export function SearchBox({ placeholder }: { placeholder: string }) {
  const [url, setUrl] = useSearchParams();
  const q = url.get("q") ?? "";
  return (
    <form
      className="search-box"
      role="search"
      key={q} // resets the text when the URL changes, for example on Back
      onSubmit={(e) => {
        e.preventDefault();
        const value = new FormData(e.currentTarget).get("q");
        setUrl(withValue(url, "q", String(value ?? "").trim()));
      }}
    >
      <input name="q" type="search" defaultValue={q} placeholder={placeholder} aria-label="Search trials" maxLength={200} />
      <button type="submit" className="primary">
        Search
      </button>
    </form>
  );
}
