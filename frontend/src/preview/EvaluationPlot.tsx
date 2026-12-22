import type { SeriesPoint } from "../data/contracts";
import s from "../evaluation/Evaluation.module.css";

export function EvaluationPlot({ points }: { points: SeriesPoint[] }) {
  const peak = points.reduce(
    (max, p) => Math.max(max, p.tracked_count, p.gt_count ?? 0),
    1,
  );
  const interval = Math.ceil(peak / 6);
  const rows = Math.ceil(peak / interval);
  const start = points[0]?.timestamp_s ?? 0;
  const span = (points.at(-1)?.timestamp_s ?? start) - start;
  const x = (time: number) => (span ? (600 * (time - start)) / span : 0);
  const y = (n: number) => 160 * (1 - n / (rows * interval));
  const hasLabels = points.some((p) => p.gt_count != null);

  function stairs(key: "gt_count" | "tracked_count") {
    let drawing = false;
    let line = "";
    for (const point of points) {
      const n = point[key];
      if (n == null) {
        drawing = false;
        continue;
      }
      const left = x(point.timestamp_s);
      line += drawing ? `H${left}V${y(n)}` : `M${left},${y(n)}h0`;
      drawing = true;
    }
    return line;
  }
  const tracked = stairs("tracked_count");
  return (
    <>
      <div className={s.legend}>
        <h3>Objects per frame</h3>
        <span>Tracked</span>
        {hasLabels && <span>Ground truth</span>}
      </div>
      <div className={s.graph}>
        <div>
          {Array.from({ length: rows + 1 }, (_, i) => (
            <span key={i}>{(rows - i) * interval}</span>
          ))}
        </div>
        <svg
          viewBox="0 0 600 160"
          preserveAspectRatio="none"
          role="img"
          aria-label={`Objects per frame, peak ${peak}. ${hasLabels ? "With reference labels." : "Tracking only."}`}
        >
          {Array.from({ length: rows + 1 }, (_, i) => (
            <path
              key={i}
              d={`M0,${(160 * i) / rows}h600`}
              stroke="var(--rule)"
              vectorEffect="non-scaling-stroke"
            />
          ))}
          {tracked && <path d={tracked + `V160H0Z`} fill="#2458f51a" />}
          <g fill="none" strokeLinecap="round" strokeLinejoin="round">
            {hasLabels && (
              <path
                d={stairs("gt_count")}
                stroke="#586687"
                strokeWidth="1.8"
                strokeDasharray="5 6"
                vectorEffect="non-scaling-stroke"
              />
            )}
            <path
              d={tracked}
              stroke="var(--blue)"
              strokeWidth="2.5"
              vectorEffect="non-scaling-stroke"
            />
          </g>
        </svg>
      </div>
      <div className={s.axis}>
        {Array.from({ length: span ? 5 : 1 }, (_, i) => (
          <span key={i}>{(start + (span * i) / 4).toFixed(2)} s</span>
        ))}
      </div>
    </>
  );
}
