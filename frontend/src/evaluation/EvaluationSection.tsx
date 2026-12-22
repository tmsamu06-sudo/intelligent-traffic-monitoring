import { useMemo, useState } from "react";
import type { Frame, Run, Summary } from "../data/contracts";
import { useEvaluation } from "../hooks/useEvaluation";
import { ClassTable } from "./ClassTable";
import { CountChart } from "../charts/CountChart";
import { EvaluationHeader } from "./EvaluationHeader";
import { MetricStrip } from "./MetricStrip";
import grid from "../layout/Workspace.module.css";
import app from "../App.module.css";
import s from "./Evaluation.module.css";

function RunSummary({ summary }: { summary: Summary }) {
  return (
    <div>
      <h3>Run summary</h3>
      <div className={app.row}>
        Distinct track IDs <b>{summary.distinct_track_ids}</b>
      </div>
      <div className={app.row}>
        Peak active tracks <b>{summary.max_simultaneous_tracks}</b>
      </div>
      <div className={app.row}>
        Tracked boxes{" "}
        <b>{summary.tracked_observations.toLocaleString("en-US")}</b>
      </div>
      <div className={app.row}>
        Mean frame time{" "}
        <b>
          {summary.average_processing_ms == null
            ? "—"
            : summary.average_processing_ms.toFixed(1) + " ms"}
        </b>
      </div>
    </div>
  );
}

function fromFrames(frames: ReadonlyMap<number, Frame>) {
  const ids = new Set<number>();
  let peak = 0;
  let total = 0;
  const series = Array.from({ length: frames.size }, (_, i) => {
    const frame = frames.get(i + 1)!;
    for (const obs of frame.observations)
      if (obs.track_id !== null) ids.add(obs.track_id);
    peak = Math.max(peak, frame.tracked_count);
    total += frame.tracked_count;
    return {
      frame_index: i + 1,
      timestamp_s: frame.timestamp_s,
      tracked_count: frame.tracked_count,
      gt_count: null,
    };
  });
  return {
    series,
    summary: {
      distinct_track_ids: ids.size,
      max_simultaneous_tracks: peak,
      tracked_observations: total,
      average_processing_ms: null,
    },
  };
}

interface Props {
  run: Run;
  frames: ReadonlyMap<number, Frame>;
  thumbnail: string;
  replay: () => void;
  summary?: Summary;
}

export function EvaluationSection({
  run,
  frames,
  thumbnail,
  replay,
  summary,
}: Props) {
  const [iou, setIou] = useState(run.evaluation_ious?.[0] ?? 0.5);
  const api =
    import.meta.env.VITE_RUN_MODE === "api" || thumbnail.startsWith("/api/");
  const { data, failed, retry } = useEvaluation(run, iou, api);
  const fallback = useMemo(() => fromFrames(frames), [frames]);
  const ready = data?.state === "ready" ? data : null;
  const series = data?.series?.length ? data.series : fallback.series;
  return (
    <>
      <EvaluationHeader {...{ run, thumbnail, replay, data, iou, setIou }} />
      {ready?.overall ? (
        <MetricStrip overall={ready.overall} />
      ) : (
        <div className={s.notice} role={failed ? "alert" : "status"}>
          {failed ? (
            <>
              Could not load evaluation. <button onClick={retry}>Retry</button>
            </>
          ) : data?.state === "unavailable" ? (
            data.reason || "Reference labels unavailable."
          ) : (
            "Waiting for evaluation…"
          )}
        </div>
      )}
      <div className={grid.summary}>
        <div>
          <CountChart points={series} mode="evaluation" />
        </div>
        <RunSummary summary={data?.summary ?? summary ?? fallback.summary} />
      </div>
      {ready && <ClassTable rows={ready.by_class} />}
    </>
  );
}
