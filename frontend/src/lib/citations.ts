import type { Answer } from "../api/types";

export interface NumberedSource {
  nctId: string | null;
  quotes: string[];
}

/** Numbers each source once, in the order the answer first uses it, like footnotes. */
export function numberSources(passages: Answer["passages"]) {
  const sources: NumberedSource[] = [];
  const texts = passages.map((passage) => {
    const numbers = new Set<number>();
    for (const { nct_id, quote } of passage.sources) {
      let index = sources.findIndex((s) => s.nctId === nct_id);
      if (index === -1) index = sources.push({ nctId: nct_id, quotes: [] }) - 1;
      const quotes = sources[index]?.quotes;
      if (quotes && !quotes.includes(quote)) quotes.push(quote);
      numbers.add(index + 1);
    }
    return { text: passage.text, numbers: [...numbers] };
  });
  return { texts, sources };
}

/** The search page's URL for the filters that a question was turned into. */
export function searchUrl(filters: Answer["filters"]): string {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(filters)) {
    if (Array.isArray(value)) for (const v of value) params.append(key, v);
    else if (value !== null) params.set(key, String(value));
  }
  return `/?${params}`;
}
