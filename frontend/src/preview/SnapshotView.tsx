import type { ReactNode } from "react";
import { EvaluationSection } from "../evaluation/EvaluationSection";
import { navigateTo, useEvaluationScroll } from "../hooks/useEvaluation";
import { TrackingPanel } from "../tracking/TrackingPanel";
import { Player } from "../player/Player";
import { usePreview } from "./usePreview";
import type {
  Layers,
  SeriesPoint,
  Summary,
  VideoItem,
} from "../data/contracts";
import s from "../layout/Workspace.module.css";
import { RunSummary } from "../evaluation/RunSummary";

type Track = {
  frame: number;
  id: number | null;
  box: number[];
  label: string;
  score: number;
};
export interface Snapshot {
  id: string;
  image: string;
  width: number;
  height: number;
  fps: number;
  counts: number[];
  tracks: Track[];
  summary: Summary;
}

function snapshotPoints(
  clip: Snapshot,
  limit = clip.counts.length,
): SeriesPoint[] {
  return clip.counts.slice(0, limit).map((tracked_count, i) => ({
    frame_index: i + 1,
    timestamp_s: i / clip.fps,
    tracked_count,
    gt_count: null,
  }));
}

function panelStatus(
  { stream, playback }: ReturnType<typeof usePreview>,
  preview: boolean,
  autoStart: boolean,
) {
  if (stream.status === "failed" || playback.imageError) return "Failed";
  if (stream.status === "stopped") return "Stopped";
  if (preview) return "Snapshot";
  if (stream.status === "idle" && !autoStart) return "Ready";
  if (!playback.shown) return "Loading";
  if (playback.ended && stream.status === "completed") return "Completed";
  if (playback.paused) return "Paused";
  return "Playing";
}

export function SnapshotView({
  item,
  clip,
  layers,
  onToggle,
  revision,
  isCurrent,
  children,
}: {
  item: VideoItem;
  clip?: Snapshot;
  layers: Layers;
  onToggle: (key: keyof Layers) => void;
  revision: number;
  isCurrent: () => boolean;
  children: ReactNode;
}) {
  const autoStart = revision > 0;
  const preview = usePreview(item, autoStart, isCurrent);
  const { stream, start, playback } = preview;
  const { history } = playback;
  const snapshot = !autoStart && stream.status === "idle" ? clip : undefined;
  const { run } = stream;
  const completed = stream.status === "completed" ? run : null;
  useEvaluationScroll(
    completed?.run_id,
    playback.ended && !playback.imageError,
    isCurrent,
  );

  function replay() {
    playback.reset();
    navigateTo("tracking");
  }

  const points = snapshot
    ? snapshotPoints(snapshot, 30)
    : history.map(({ frame_index, timestamp_s, tracked_count }) => ({
        frame_index,
        timestamp_s,
        tracked_count,
        gt_count: null,
      }));
  return (
    <>
      <section id="tracking" aria-label="Tracking" className={s.workspace}>
        <Player
          item={item}
          snapshot={snapshot}
          stream={stream}
          playback={playback}
          layers={layers}
          start={completed ? playback.reset : start}
          stop={stream.stop}
        />
        <TrackingPanel
          sourceId={run?.source_id ?? item.source_id}
          status={panelStatus(preview, !!snapshot, autoStart)}
          model={
            run
              ? [run.model_name, run.tracker_name].join(" + ")
              : "YOLO11 + ByteTrack"
          }
          points={points}
          totalFrames={run?.total_frames ?? item.total_frames}
          fps={run?.fps ?? item.fps}
          layers={layers}
          onToggle={onToggle}
        />
      </section>
      {children}
      <section id="evaluation" aria-labelledby="evaluation-title">
        {completed ? (
          <EvaluationSection
            key={completed.run_id}
            run={completed}
            frames={stream.frames}
            thumbnail={item.thumbnail_url}
            replay={replay}
            summary={clip?.summary}
          />
        ) : (
          <>
            <h2 id="evaluation-title">
              Evaluation <small>{item.source_id}</small>
            </h2>
            {snapshot ? (
              <RunSummary clip={snapshot} runId={snapshot.id} />
            ) : (
              <p>
                {stream.status === "stopped" || stream.status === "failed"
                  ? "No evaluation for an incomplete run."
                  : "Results will appear when processing finishes."}
              </p>
            )}
          </>
        )}
      </section>
    </>
  );
}
