import { useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { YearTrend } from "../api/types";
import { formatCompact, formatNumber } from "../lib/format";

const VIEWS = {
  participants: {
    name: "Participants",
    note: "Everyone enrolled, by the year the trial started. A few very large studies can dominate a year.",
    series: [
      { key: "actual_enrollment", name: "Enrolled", color: "var(--series-1)" },
      { key: "estimated_enrollment", name: "Planned, not final", color: "var(--series-2)" },
    ],
  },
  trials: {
    name: "Trials started",
    note: "How many trials started each year.",
    series: [{ key: "trials", name: "Trials", color: "var(--series-1)" }],
  },
  typical: {
    name: "Typical size",
    note: "The median number of participants: half of that year's trials are larger, half are smaller.",
    series: [{ key: "median_enrollment", name: "Median participants", color: "var(--series-1)" }],
  },
} as const;
type View = keyof typeof VIEWS;

export function EnrollmentChart({ data }: { data: YearTrend[] }) {
  const [view, setView] = useState<View>("participants");
  const { note, series } = VIEWS[view];
  return (
    <section className="chart wide">
      <div className="chart-head">
        <h2>Enrollment by start year</h2>
        <div className="switch" role="group" aria-label="What to show">
          {(Object.keys(VIEWS) as View[]).map((key) => (
            <button key={key} type="button" aria-pressed={view === key} onClick={() => setView(key)}>
              {VIEWS[key].name}
            </button>
          ))}
        </div>
      </div>
      <p className="note">{note}</p>
      {data.length === 0 ? (
        <p className="note">No start dates for these filters.</p>
      ) : (
        <>
          <ResponsiveContainer width="100%" height={280}>
            <BarChart data={data} margin={{ top: 8, right: 8, bottom: 0, left: 0 }}>
              <CartesianGrid vertical={false} stroke="var(--rule)" />
              <XAxis dataKey="year" tickLine={false} axisLine={{ stroke: "var(--rule-strong)" }} minTickGap={16} />
              <YAxis tickFormatter={formatCompact} tickLine={false} axisLine={false} width={56} />
              <Tooltip
                cursor={{ fill: "var(--ground)" }}
                formatter={(value) => formatNumber(typeof value === "number" ? value : null)}
                contentStyle={{ borderColor: "var(--rule-strong)", borderRadius: 4, color: "var(--ink)" }}
                itemStyle={{ color: "var(--ink)" }}
              />
              {series.length > 1 && (
                <Legend align="left" formatter={(name) => <span className="legend">{name}</span>} />
              )}
              {series.map((s, i) => (
                <Bar
                  key={s.key}
                  dataKey={s.key}
                  name={s.name}
                  fill={s.color}
                  stackId="year"
                  maxBarSize={24}
                  stroke="var(--paper)"
                  strokeWidth={series.length > 1 ? 1 : 0}
                  radius={i === series.length - 1 ? [4, 4, 0, 0] : 0}
                  isAnimationActive={false}
                />
              ))}
            </BarChart>
          </ResponsiveContainer>
          <details>
            <summary>Show as a table</summary>
            <div className="scroll">
              <table>
                <thead>
                  <tr>
                    <th>Year</th>
                    <th>Trials</th>
                    <th>Enrolled</th>
                    <th>Planned</th>
                    <th>Median size</th>
                  </tr>
                </thead>
                <tbody>
                  {data.map((d) => (
                    <tr key={d.year}>
                      <td>{d.year}</td>
                      <td>{formatNumber(d.trials)}</td>
                      <td>{formatNumber(d.actual_enrollment)}</td>
                      <td>{formatNumber(d.estimated_enrollment)}</td>
                      <td>{formatNumber(d.median_enrollment)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </details>
        </>
      )}
    </section>
  );
}
