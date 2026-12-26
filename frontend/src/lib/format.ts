const number = new Intl.NumberFormat("en-US");
const compact = new Intl.NumberFormat("en-US", { notation: "compact", maximumFractionDigits: 1 });
// Dates arrive without a time; reading them as UTC stops them shifting by a day in the Americas.
const month = new Intl.DateTimeFormat("en-US", { month: "short", year: "numeric", timeZone: "UTC" });
const moment = new Intl.DateTimeFormat("en-US", { dateStyle: "medium", timeStyle: "short" });

export const formatNumber = (n: number | null): string => (n === null ? "Not given" : number.format(n));
export const formatCompact = (n: number): string => (n < 10_000 ? number.format(n) : compact.format(n));
export const formatMonth = (d: string | null): string => (d ? month.format(new Date(d)) : "Not given");
export const formatMoment = (d: string): string => moment.format(new Date(d));

export const plural = (n: number, one: string, many = `${one}s`): string =>
  `${number.format(n)} ${n === 1 ? one : many}`;

export function formatEnrollment(count: number | null, type: string | null): string {
  if (count === null) return "Not given";
  return type === "ESTIMATED" ? `${number.format(count)} planned` : number.format(count);
}

export function listSome(values: string[], limit: number): string {
  if (values.length === 0) return "Not given";
  const rest = values.length - limit;
  return values.slice(0, limit).join(", ") + (rest > 0 ? ` and ${rest} more` : "");
}
