import { numberSources, searchUrl } from "./citations";

it("numbers sources like footnotes and merges repeats", () => {
  const { texts, sources } = numberSources([
    { text: "A", sources: [{ nct_id: "NCT00000002", quote: "x" }] },
    { text: "B", sources: [] },
    { text: "C", sources: [{ nct_id: null, quote: "9 trials" }, { nct_id: "NCT00000002", quote: "y" }] },
  ]);
  expect(texts.map((t) => t.numbers)).toEqual([[1], [], [2, 1]]);
  expect(sources).toEqual([
    { nctId: "NCT00000002", quotes: ["x", "y"] },
    { nctId: null, quotes: ["9 trials"] },
  ]);
});

it("links to the same search", () => {
  const url = searchUrl({ q: "asthma", phase: ["PHASE2", "PHASE3"], country: null, has_results: true });
  expect(url).toBe("/?q=asthma&phase=PHASE2&phase=PHASE3&has_results=true");
});
