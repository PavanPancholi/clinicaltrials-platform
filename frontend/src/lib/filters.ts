/**
 * Search and dashboard filters live in the URL, so any view can be bookmarked or shared, and the Back
 * button works. The same parameter names go straight to the API.
 */
export const MULTI = ["status", "phase", "sponsor_class"] as const;
export const SINGLE = [
  "q",
  "country",
  "study_type",
  "start_from",
  "start_to",
  "min_enrollment",
  "has_results",
] as const;
export type MultiKey = (typeof MULTI)[number];
export type SingleKey = (typeof SINGLE)[number];

/** Keep known, non-empty filters in a fixed order, so equal filters give equal cache keys. */
export function filterParams(url: URLSearchParams, extra: string[] = []): URLSearchParams {
  const result = new URLSearchParams();
  for (const key of [...SINGLE, ...extra]) {
    const value = url.get(key)?.trim();
    if (value) result.set(key, value);
  }
  for (const key of MULTI) {
    for (const value of url.getAll(key).sort()) result.append(key, value);
  }
  return result;
}

export function withValue(url: URLSearchParams, key: string, value: string): URLSearchParams {
  const next = new URLSearchParams(url);
  if (value) next.set(key, value);
  else next.delete(key);
  if (key !== "page") next.delete("page"); // a new filter starts again at page 1
  return next;
}

export function withToggled(url: URLSearchParams, key: MultiKey, value: string): URLSearchParams {
  const next = new URLSearchParams(url);
  const values = next.getAll(key);
  next.delete(key);
  next.delete("page");
  const updated = values.includes(value) ? values.filter((v) => v !== value) : [...values, value];
  for (const v of updated) next.append(key, v);
  return next;
}
