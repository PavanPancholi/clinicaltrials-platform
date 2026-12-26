import { formatEnrollment, formatMonth, listSome } from "./format";
import { filterParams, withToggled, withValue } from "./filters";
import { label, phaseLabel } from "./labels";
import { buildTimeline } from "./timeline";

const url = (s: string) => new URLSearchParams(s);

describe("labels and formats", () => {
  it("names phases the way people write them", () => {
    expect(phaseLabel(["PHASE1", "PHASE2"])).toBe("Phase 1/2");
    expect(phaseLabel(["EARLY_PHASE1"])).toBe("Early phase 1");
    expect(phaseLabel(["NA"])).toBe("No phase");
    expect(phaseLabel([])).toBe("No phase given");
  });
  it("turns unknown codes into words", () => {
    expect(label("SOMETHING_NEW")).toBe("Something new");
    expect(label(null)).toBe("Not given");
  });
  it("does not shift dates across time zones", () => {
    expect(formatMonth("2024-05-01")).toBe("May 2024");
  });
  it("separates planned from actual enrollment", () => {
    expect(formatEnrollment(1200, "ESTIMATED")).toBe("1,200 planned");
    expect(formatEnrollment(0, "ACTUAL")).toBe("0");
    expect(formatEnrollment(null, null)).toBe("Not given");
  });
  it("shortens long lists", () => {
    expect(listSome(["a", "b", "c"], 2)).toBe("a, b and 1 more");
  });
});

describe("filters in the URL", () => {
  it("drops empty and unknown parameters and ignores order", () => {
    const a = filterParams(url("status=RECRUITING&status=COMPLETED&q=x&country=&utm=1"));
    const b = filterParams(url("q=x&status=COMPLETED&status=RECRUITING"));
    expect(a.toString()).toBe("q=x&status=COMPLETED&status=RECRUITING");
    expect(b.toString()).toBe(a.toString());
  });
  it("returns to page 1 when a filter changes", () => {
    expect(withValue(url("q=x&page=4"), "country", "Peru").get("page")).toBeNull();
    expect(withToggled(url("page=4"), "phase", "PHASE1").toString()).toBe("phase=PHASE1");
    expect(withValue(url("q=x"), "page", "2").get("page")).toBe("2");
  });
  it("toggles one value and keeps the others", () => {
    expect(withToggled(url("phase=PHASE1&phase=PHASE2"), "phase", "PHASE1").getAll("phase")).toEqual(["PHASE2"]);
  });
});

describe("buildTimeline", () => {
  const trial = (start: string | null, primary: string | null, end: string | null) => ({
    nct_id: "NCT00000001",
    start_date: start,
    primary_completion_date: primary,
    completion_date: end,
  });
  it("places trials on a shared axis of whole years", () => {
    const timeline = buildTimeline([trial("2020-01-01", "2021-01-01", "2022-01-01")], new Date("2030-01-01"));
    expect(timeline?.rows[0]?.start).toBe(0);
    expect(timeline?.rows[0]?.primary).toBeCloseTo(33.4, 0);
    expect(timeline?.today).toBeNull();
  });
  it("copes with missing dates", () => {
    expect(buildTimeline([trial(null, null, null)], new Date())).toBeNull();
    const timeline = buildTimeline([trial("2020-01-01", "2021-01-01", null)], new Date("2020-06-01"));
    expect(timeline?.rows[0]?.end).toBe(timeline?.rows[0]?.primary);
    expect(timeline?.today).toBeGreaterThan(0);
  });
});
