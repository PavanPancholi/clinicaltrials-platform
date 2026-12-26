import type { ReactNode } from "react";

export function Loading({ what }: { what: string }) {
  return (
    <p className="feedback" role="status">
      Loading {what}…
    </p>
  );
}

export function ErrorNote({ error, retry }: { error: Error; retry?: () => void }) {
  return (
    <div className="feedback error" role="alert">
      <p>{error.message}</p>
      {retry && (
        <button type="button" onClick={retry}>
          Try again
        </button>
      )}
    </div>
  );
}

export function Empty({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="feedback">
      <h2>{title}</h2>
      {children}
    </div>
  );
}
