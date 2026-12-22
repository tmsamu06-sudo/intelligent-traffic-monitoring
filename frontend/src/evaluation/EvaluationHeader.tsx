import type { Run, Evaluation } from "../data/contracts";
import { exportCsv } from "./exportCsv";
import s from "./Evaluation.module.css";

interface Props {
  run: Run;
  thumbnail: string;
  replay: () => void;
  data?: Evaluation;
  iou: number;
  setIou: (iou: number) => void;
}

export function EvaluationHeader({
  run,
  thumbnail,
  replay,
  data,
  iou,
  setIou,
}: Props) {
  const thresholds = run.evaluation_ious?.length ? run.evaluation_ious : [0.5];
  return (
    <div className={s.top}>
      <button
        className={s.replay}
        type="button"
        onClick={replay}
        aria-label="Replay processed video"
      >
        <img src={thumbnail} alt="" />
        <svg
          viewBox="0 0 24 24"
          aria-hidden="true"
          stroke="white"
          strokeWidth="2"
          fill="none"
        >
          <path d="M4 11a8 8 0 1 1 1.5 6M4 4v7h7" />
        </svg>
      </button>
      <div>
        <h2 id="evaluation-title">Evaluation</h2>
        <p>
          {run.source_id} · {run.total_frames} frames ·{" "}
          {(run.total_frames / run.fps).toFixed(2)} s
        </p>
      </div>
      <div className={s.actions}>
        <label>
          IoU{" "}
          <select value={iou} onChange={(e) => setIou(Number(e.target.value))}>
            {thresholds.map((n) => (
              <option key={n} value={n}>
                {n.toFixed(2)}
              </option>
            ))}
          </select>
        </label>
        <button
          type="button"
          disabled={data?.state !== "ready"}
          onClick={() => data && exportCsv(data)}
        >
          <svg
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
            aria-hidden="true"
          >
            <path d="M12 3v12m-5-5 5 5 5-5M4 15v5h16v-5" />
          </svg>
          Export CSV
        </button>
      </div>
    </div>
  );
}
