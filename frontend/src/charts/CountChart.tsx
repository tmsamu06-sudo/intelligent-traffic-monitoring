import type { SeriesPoint } from "../data/contracts";
import { series } from "./series";
import s from "./CountChart.module.css";

export function CountChart({
  points,
  mode,
}: {
  points: SeriesPoint[];
  mode: "live" | "evaluation";
}) {
  const evaluation = mode === "evaluation";
  const { end, max, tracked, truth } = series(points, evaluation);
  const step = Math.ceil(max / (evaluation ? 12 : 6));
  const ticks = Array.from(
    { length: Math.floor(max / step) + 1 },
    (_, i) => i * step,
  );
  if (!points.length) return <p role="status">Waiting for frames…</p>;
  return (
    <div className={s.chart}>
      {evaluation && (
        <div className={s.legend}>
          <h3>Objects per frame</h3>
          <span>Tracked</span>
          {truth && <span>Ground truth</span>}
        </div>
      )}
      <div className={s.plot} data-mode={mode}>
        {ticks.map((n) => (
          <div key={n} style={{ bottom: (100 * n) / max + "%" }}>
            <span>{n}</span>
          </div>
        ))}
        <svg
          viewBox="0 0 1000 100"
          preserveAspectRatio="none"
          role="img"
          aria-label={
            evaluation
              ? "Tracked objects over " + end.toFixed(2) + " seconds"
              : "Tracks through frame " +
                points.at(-1)?.frame_index +
                ", peak " +
                Math.max(...points.map((p) => p.tracked_count))
          }
        >
          <path d={tracked + "V100H0Z"} fill="#2458f51b" />
          <path d={tracked} stroke="var(--blue)" />
          {truth && <path d={truth} stroke="#667085" strokeDasharray="5 4" />}
        </svg>
      </div>
      <div className={s.axis}>
        {(end ? [0, 0.25, 0.5, 0.75, 1] : [0]).map((t) => (
          <span key={t}>{+(t * end).toFixed(2)} s</span>
        ))}
      </div>
    </div>
  );
}
