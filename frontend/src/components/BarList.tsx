import type { Count } from "../api/types";
import { formatNumber } from "../lib/format";

interface Props {
  title: string;
  note?: string;
  data: Count[];
  /** Turns a code into words. */
  format?: (label: string) => string;
}

/** A ranked bar chart in plain HTML. Every value is printed, so it doubles as its own data table. */
export function BarList({ title, note, data, format = (l) => l }: Props) {
  const max = Math.max(...data.map((d) => d.count), 1);
  return (
    <section className="chart">
      <h2>{title}</h2>
      {note && <p className="note">{note}</p>}
      {data.length === 0 ? (
        <p className="note">No data for these filters.</p>
      ) : (
        <ul className="bars">
          {data.map((d) => (
            <li key={d.label} title={`${format(d.label)}: ${formatNumber(d.count)}`}>
              <span className="bar-label">{format(d.label)}</span>
              <span className="bar-row">
                <span className="bar" style={{ width: `${(d.count / max) * 82}%` }} />
                <span className="bar-value">{formatNumber(d.count)}</span>
              </span>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
