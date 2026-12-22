import { useEffect, useState } from "react";
import type { Evaluation } from "../data/contracts";
import type { Snapshot } from "../preview/SnapshotView";
import { evaluationFor } from "../data/evaluation";
import { CountChart } from "../charts/CountChart";
import { ClassTable } from "./ClassTable";
import grid from "../layout/Workspace.module.css";
import s from "../App.module.css";

export function RunSummary({ clip, runId }: { clip: Snapshot; runId: string }) {
  const [result, setResult] = useState<Evaluation>();
  const [error, setError] = useState(false);
  const [attempt, retry] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    const { signal } = controller;
    evaluationFor(clip.id)(runId, 0.5, signal)
      .then((data) => {
        if (!signal.aborted) setResult(data);
      })
      .catch(() => {
        if (!signal.aborted) setError(true);
      });
    return () => controller.abort();
  }, [clip.id, runId, attempt]);

  const summary = result?.summary ?? clip.summary;
  const points = result?.series.length
    ? result.series
    : clip.counts.map((tracked_count, i) => ({
        frame_index: i + 1,
        timestamp_s: i / clip.fps,
        tracked_count,
        gt_count: null,
      }));
  return (
    <>
      <div className={grid.summary}>
        <CountChart mode="evaluation" points={points} />
        <div>
          <h3>Run summary</h3>
          <div className={s.row}>
            Distinct track IDs <b>{summary.distinct_track_ids}</b>
          </div>
          <div className={s.row}>
            Peak active tracks <b>{summary.max_simultaneous_tracks}</b>
          </div>
          <div className={s.row}>
            Tracked boxes{" "}
            <b>{summary.tracked_observations.toLocaleString("en-US")}</b>
          </div>
          <div className={s.row}>
            Mean frame time{" "}
            <b>
              {summary.average_processing_ms == null
                ? "—"
                : summary.average_processing_ms.toFixed(1) + " ms"}
            </b>
          </div>
        </div>
      </div>
      {error ? (
        <p role="alert">
          Could not load evaluation.{" "}
          <button
            onClick={() => {
              setError(false);
              retry(attempt + 1);
            }}
          >
            Retry
          </button>
        </p>
      ) : (
        <p role="status">
          {result?.state === "ready"
            ? "Box matching · IoU ≥ 0.50"
            : (result?.reason ?? "Evaluation pending…")}
        </p>
      )}
      <ClassTable rows={result?.by_class ?? []} />
    </>
  );
}
