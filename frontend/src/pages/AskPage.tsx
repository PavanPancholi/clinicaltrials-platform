import { useMutation, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router";
import { request } from "../api/client";
import type { Answer } from "../api/types";
import { useAuth } from "../auth/AuthContext";
import { Empty, ErrorNote, Loading } from "../components/Feedback";
import { numberSources, searchUrl } from "../lib/citations";
import { plural } from "../lib/format";

const EXAMPLES = [
  "How many phase 3 breast cancer trials are recruiting?",
  "What do the largest semaglutide trials measure?",
  "Who can join type 2 diabetes trials in Canada?",
];

export function useQuestionsEnabled() {
  return useQuery({
    queryKey: ["questions-status"],
    queryFn: ({ signal }) => request<{ enabled: boolean }>("/questions/status", { signal }),
    staleTime: Infinity,
  });
}

export function AskPage() {
  const { user } = useAuth();
  const status = useQuestionsEnabled();
  const [question, setQuestion] = useState("");
  const ask = useMutation({
    mutationFn: (text: string) => request<Answer>("/questions", { method: "POST", body: { question: text } }),
  });

  if (status.error) return <ErrorNote error={status.error} retry={() => void status.refetch()} />;
  if (!status.data) return <Loading what="page" />;
  if (!status.data.enabled) {
    return (
      <Empty title="Questions are switched off">
        <p>
          This site has no Claude API key. <Link to="/">Search</Link> works without one.
        </p>
      </Empty>
    );
  }
  return (
    <>
      <title>Ask | ClinicalTrials Intelligence</title>
      <div className="page-head">
        <h1>Ask about trials</h1>
        <p>
          Claude, an AI model, answers from the trials stored here and shows its sources. It can make mistakes,
          so check the quotes.
        </p>
        {user ? (
          <form
            className="search-box"
            onSubmit={(e) => {
              e.preventDefault();
              ask.mutate(question);
            }}
          >
            <input
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              aria-label="Your question"
              placeholder={EXAMPLES[0]}
              minLength={5}
              maxLength={500}
              required
            />
            <button type="submit" className="primary" disabled={ask.isPending}>
              Ask
            </button>
          </form>
        ) : (
          <Link className="button primary" to="/login" state={{ from: "/ask" }}>
            Log in to ask
          </Link>
        )}
        {user && !ask.data && !ask.isPending && (
          <ul className="examples">
            {EXAMPLES.map((example) => (
              <li key={example}>
                <button type="button" className="link" onClick={() => setQuestion(example)}>
                  {example}
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>
      <div aria-live="polite">
        {ask.isPending && <p className="feedback">Reading the matching trials…</p>}
        {ask.error && <ErrorNote error={ask.error} />}
        {ask.data && !ask.isPending && <AnswerView answer={ask.data} />}
      </div>
    </>
  );
}

function AnswerView({ answer }: { answer: Answer }) {
  const { texts, sources } = numberSources(answer.passages);
  const read = answer.trials_read.length;
  return (
    <article className="answer">
      <p className="prose">
        {texts.map((t, i) => (
          <span key={i}>
            {t.text}
            {t.numbers.map((n) => (
              <sup key={n}>
                <a href={`#source-${n}`} aria-label={`Source ${n}`}>
                  {n}
                </a>
              </sup>
            ))}
          </span>
        ))}
      </p>
      <p className="note">
        {plural(answer.total_matches, "trial")} matched{read > 0 && `, and Claude read the top ${read}`}.{" "}
        <Link to={searchUrl(answer.filters)}>See the search that was used</Link>
      </p>
      {read > 0 && sources.length === 0 && <p className="form-error">This answer names no source. Treat it with care.</p>}
      {sources.length > 0 && (
        <section>
          <h2>Sources</h2>
          <ol className="sources">
            {sources.map((s, i) => (
              <li key={s.nctId ?? "counts"} id={`source-${i + 1}`}>
                {s.nctId ? <Link to={`/trials/${s.nctId}`}>{s.nctId}</Link> : "Counts from this database"}
                {s.quotes.map((quote) => (
                  <blockquote key={quote}>{quote}</blockquote>
                ))}
              </li>
            ))}
          </ol>
        </section>
      )}
    </article>
  );
}
