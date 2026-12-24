import { useEffect, useRef, useState, type CSSProperties } from "react";
import type { Layers, VideoItem } from "../data/contracts";
import type { RunState } from "../data/runs";
import type { Playback } from "../hooks/usePlayback";
import type { Snapshot } from "../preview/SnapshotView";
import { TrackingOverlay } from "./TrackingOverlay";
import { PlaybackControls } from "./PlaybackControls";
import s from "./Player.module.css";

interface Props {
  item: VideoItem;
  snapshot?: Snapshot;
  stream: RunState;
  playback: Playback;
  layers: Layers;
  start: () => void;
  stop: () => void;
}

export function Player({
  item,
  snapshot,
  stream,
  playback,
  layers,
  start,
  stop,
}: Props) {
  const container = useRef<HTMLElement>(null);
  const [fullscreen, setFullscreen] = useState(false);
  const [screenError, setScreenError] = useState(false);
  useEffect(() => {
    const update = () =>
      setFullscreen(document.fullscreenElement === container.current);
    document.addEventListener("fullscreenchange", update);
    return () => document.removeEventListener("fullscreenchange", update);
  }, []);

  async function toggleFullscreen() {
    setScreenError(false);
    try {
      if (fullscreen) await document.exitFullscreen();
      else await container.current?.requestFullscreen();
    } catch {
      setScreenError(true);
    }
  }

  const { shown, history, paused, ended, playable, imageError } = playback;
  const { run, status } = stream;
  const active = status === "starting" || status === "running";
  const size = run ?? snapshot;
  const ratio = size ? size.width / size.height : 16 / 9;
  const image = shown?.image_url ?? snapshot?.image;
  const index = shown?.frame_index ?? (snapshot ? 30 : 0);
  const fps = run?.fps ?? item.fps;
  const error = imageError ? "Frame image unavailable." : stream.error;
  const resume = playable && !ended && !error;
  const action = error
    ? "Retry"
    : resume
      ? paused
        ? "Resume"
        : "Pause"
      : status === "idle"
        ? (import.meta.env.VITE_RUN_MODE === "demo" ? "Start replay" : "Start processing")
        : "Replay";
  const message = !item.available
    ? item.reason
    : status === "stopped"
      ? "Stopped"
      : status === "idle"
        ? "Ready to play"
        : "Loading frames…";

  return (
    <figure ref={container} className={s.player}>
      <div className={s.screen}>
        <div
          className={s.stage}
          style={{ aspectRatio: ratio, "--ratio": ratio } as CSSProperties}
        >
          {image && size ? (
            <>
              <img
                src={image}
                alt={`Traffic in ${item.source_id}, frame ${index}`}
              />
              <TrackingOverlay
                frame={shown}
                history={history}
                width={size.width}
                height={size.height}
                layers={layers}
                snapshot={snapshot}
              />
            </>
          ) : (
            <span role="status">{error ? "Input unavailable" : message}</span>
          )}
        </div>
      </div>
      <PlaybackControls
        playback={playback}
        index={index}
        timestamp={shown?.timestamp_s ?? (snapshot ? 29 / fps : 0)}
        total={run?.total_frames ?? item.total_frames}
        fps={fps}
        action={action}
        disabled={
          !item.available ||
          (!error && (status === "starting" || (resume && !shown)))
        }
        onPlay={resume ? playback.togglePause : start}
        fullscreen={fullscreen}
        onFullscreen={toggleFullscreen}
      />
      <div className={s.message}>
        {error || screenError ? (
          <span role="alert">{error || "Fullscreen unavailable."}</span>
        ) : (
          <span>
            {!item.available
              ? item.reason
              : run
                ? `${stream.frames.size} / ${run.total_frames} frames received`
                : snapshot
                  ? "Validation snapshot"
                  : message}
          </span>
        )}
        {active && (
          <button type="button" onClick={stop}>
            Stop
          </button>
        )}
      </div>
    </figure>
  );
}
