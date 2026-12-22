import type { Metrics } from "../data/contracts";
import s from "./Evaluation.module.css";

const metrics = [
  ["precision", "Precision"],
  ["recall", "Recall"],
  ["f1", "F1 score"],
  ["mean_iou", "Mean IoU"],
] as const;

export function percent(value?: number | null) {
  return value == null ? "—" : (value * 100).toFixed(1) + "%";
}

export function MetricStrip({ overall }: { overall: Metrics }) {
  return (
    <dl className={s.metrics}>
      {metrics.map(([key, name]) => {
        const value = overall[key];
        return (
          <div key={key}>
            <svg
              viewBox="0 0 48 48"
              aria-hidden="true"
              fill="none"
              strokeWidth="5"
            >
              <circle cx="24" cy="24" r="20" stroke="#e7edf9" />
              {value != null && (
                <circle
                  cx="24"
                  cy="24"
                  r="20"
                  stroke="var(--blue)"
                  pathLength="1"
                  strokeDasharray={`${value} 1`}
                  transform="rotate(-90 24 24)"
                />
              )}
            </svg>
            <dt>{name}</dt>
            <dd>{percent(value)}</dd>
          </div>
        );
      })}
    </dl>
  );
}
