import { EvaluationPlot } from "./EvaluationPlot";
import type { SeriesPoint } from "../data/contracts";
import s from "../App.module.css";

export function CountChart({
  points,
  mode,
}: {
  points: SeriesPoint[];
  mode: "live" | "evaluation";
}) {
  if (mode === "evaluation") return <EvaluationPlot points={points} />;
  const first = points[0];
  const last = points.at(-1);
  const peak = points.reduce(
    (max, point) => Math.max(max, point.tracked_count),
    0,
  );
  const duration = last ? last.timestamp_s - first.timestamp_s : 0;
  const line = points
    .map(({ timestamp_s, tracked_count }) => {
      const x =
        duration > 0 ? (360 * (timestamp_s - first.timestamp_s)) / duration : 0;
      return `${x},${105 - (100 * tracked_count) / Math.max(1, peak)}`;
    })
    .join(" ");
  return (
    <>
      <svg
        className={s.plot}
        viewBox="0 0 360 110"
        preserveAspectRatio="none"
        role="img"
        aria-label={
          last
            ? `Tracks through frame ${last.frame_index}, peak ${peak}`
            : "Waiting for frames"
        }
      >
        {duration > 0 && (
          <polygon points={`0,110 ${line} 360,110`} fill="#2458f51b" />
        )}
        <polyline
          points={line}
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          vectorEffect="non-scaling-stroke"
        />
        {last && (
          <circle
            cx={duration ? 360 : 0}
            cy={105 - (100 * last.tracked_count) / Math.max(1, peak)}
            r="4"
            fill="currentColor"
          />
        )}
      </svg>
      <div className={s.times}>
        <span>{(first?.timestamp_s ?? 0).toFixed(2)} s</span>
        <span>{last ? `${last.timestamp_s.toFixed(2)} s` : "—"}</span>
      </div>
    </>
  );
}
