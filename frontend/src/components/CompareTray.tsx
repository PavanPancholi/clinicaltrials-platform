import { Link, useLocation } from "react-router";
import { useSelection } from "../lib/selection";

export function compareUrl(ids: string[]): string {
  return `/compare?${new URLSearchParams(ids.map((id) => ["id", id]))}`;
}

/** Stays at the bottom of the window while trials are selected for comparison. */
export function CompareTray() {
  const { selected, toggle, clear } = useSelection();
  const { pathname } = useLocation();
  if (selected.length === 0 || pathname === "/compare") return null;
  return (
    <aside className="tray" aria-label="Trials to compare">
      <ul>
        {selected.map((t) => (
          <li key={t.id}>
            <span title={t.title}>{t.id}</span>
            <button type="button" aria-label={`Remove ${t.id}`} onClick={() => toggle(t)}>
              ×
            </button>
          </li>
        ))}
      </ul>
      {selected.length === 1 ? (
        <span>Pick at least one more trial</span>
      ) : (
        <Link className="button primary" to={compareUrl(selected.map((t) => t.id))}>
          Compare {selected.length} trials
        </Link>
      )}
      <button type="button" className="link" onClick={clear}>
        Clear
      </button>
    </aside>
  );
}
