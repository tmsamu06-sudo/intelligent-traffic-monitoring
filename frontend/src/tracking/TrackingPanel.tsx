import type { Layers, ModelOption, SeriesPoint } from "../data/contracts";
import { CountChart } from "../charts/CountChart";
import { LayerSwitches } from "./LayerSwitches";
import s from "../App.module.css";

interface Props {
  sourceId: string;
  status:
    | "Snapshot"
    | "Ready"
    | "Loading"
    | "Playing"
    | "Paused"
    | "Completed"
    | "Stopped"
    | "Failed";
  model: string;
  modelId: string;
  models: ModelOption[];
  modelLocked: boolean;
  onModelChange: (modelId: string) => void;
  points: SeriesPoint[];
  totalFrames: number;
  fps: number;
  layers: Layers;
  onToggle: (key: keyof Layers) => void;
}

export function TrackingPanel({
  sourceId,
  status,
  model,
  modelId,
  models,
  modelLocked,
  onModelChange,
  points,
  totalFrames,
  fps,
  layers,
  onToggle,
}: Props) {
  const current = points.at(-1);
  return (
    <aside className={s.panel} aria-label="Tracking details">
      <div className={s.heading}>
        <h1>{sourceId}</h1>
        <span className={s.badge} role="status" data-state={status}>
          {status}
        </span>
      </div>
      <p>{model}</p>
      {models.length > 0 && <div className={s.modelSelect}>
        <span>Detection model</span>
        <div className={s.modelChoices} role="radiogroup" aria-label="Detection model">
          {models.map((option) => (
            <button
              className={option.id === modelId ? s.modelActive : undefined}
              key={option.id}
              type="button"
              role="radio"
              aria-checked={option.id === modelId}
              aria-label={option.name}
              title={option.name}
              disabled={modelLocked || !option.available}
              onClick={() => onModelChange(option.id)}
            >
              <strong>{option.name.replace("YOLO11n ", "")}</strong>
              <small>Detector</small>
            </button>
          ))}
        </div>
      </div>}
      <div className={s.count}>
        <strong>
          {current ? String(current.tracked_count).padStart(2, "0") : "—"}
        </strong>
        Active tracks
      </div>
      <CountChart points={points} mode="live" />
      <div className={s.row}>
        Frame{" "}
        <span>
          {current?.frame_index ?? "—"} / {totalFrames}
        </span>
      </div>
      <div className={s.row}>
        Source FPS <span>{fps}</span>
      </div>
      <LayerSwitches layers={layers} onToggle={onToggle} />
    </aside>
  );
}
