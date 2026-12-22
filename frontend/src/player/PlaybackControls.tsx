import type { Playback } from "../hooks/usePlayback";
import s from "./Player.module.css";

interface Props {
  playback: Playback;
  index: number;
  timestamp: number;
  total: number;
  fps: number;
  action: string;
  disabled: boolean;
  onPlay: () => void;
  fullscreen: boolean;
  onFullscreen: () => void;
}

function time(seconds: number) {
  const hundredths = Math.round(seconds * 100);
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${pad(Math.floor(hundredths / 6000))}:${pad(Math.floor(hundredths / 100) % 60)}.${pad(hundredths % 100)}`;
}

export function PlaybackControls({
  playback,
  index,
  timestamp,
  total,
  fps,
  action,
  disabled,
  onPlay,
  fullscreen,
  onFullscreen,
}: Props) {
  const { paused, available, seek, seeking, playable, shown } = playback;
  const enabled = playable && !!shown && !playback.imageError;
  const expand = fullscreen ? "Exit fullscreen" : "Enter fullscreen";
  const percent = (n: number) =>
    (100 * Math.max(0, n - 1)) / Math.max(1, total - 1);
  return (
    <figcaption className={s.controls}>
      <button
        type="button"
        aria-label={action}
        title={action}
        disabled={disabled || seeking}
        onClick={onPlay}
      >
        <svg viewBox="0 0 24 24" aria-hidden="true">
          <path
            d={
              action === "Pause" ? "M5 4h5v16H5zm9 0h5v16h-5z" : "M6 3v18l15-9z"
            }
          />
        </svg>
      </button>
      <button
        type="button"
        aria-label="Next frame"
        title="Next frame"
        onClick={() => seek(index + 1)}
        disabled={!enabled || !paused || seeking || index >= available}
      >
        <svg viewBox="0 0 24 24" aria-hidden="true">
          <path d="M4 4v16l12-8zM17 4h3v16h-3z" />
        </svg>
      </button>
      <input
        type="range"
        min={1}
        max={total}
        step={1}
        value={index || 1}
        disabled={!enabled}
        aria-label="Seek to frame"
        aria-valuetext={`Frame ${index} of ${total}, ${time(timestamp)}`}
        style={{
          backgroundImage: `linear-gradient(to right, var(--blue) ${percent(index)}%, #94a8ce ${percent(index)}% ${percent(available)}%, #dce2ed ${percent(available)}%)`,
        }}
        onChange={(event) =>
          seek(Math.min(event.currentTarget.valueAsNumber, available))
        }
      />
      <span>
        {time(timestamp)} / {time(total / fps)}
      </span>
      <button
        type="button"
        aria-label={expand}
        title={expand}
        onClick={onFullscreen}
        disabled={!document.fullscreenEnabled}
      >
        <svg
          viewBox="0 0 24 24"
          aria-hidden="true"
          fill="none"
          stroke="currentColor"
          strokeWidth="2.2"
        >
          <path
            d={
              fullscreen
                ? "M3 9h6V3m6 0v6h6M3 15h6v6m6 0v-6h6"
                : "M3 9V3h6m6 0h6v6M3 15v6h6m6 0h6v-6"
            }
          />
        </svg>
      </button>
    </figcaption>
  );
}
