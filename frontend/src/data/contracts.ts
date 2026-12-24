export type Section = "tracking" | "library" | "evaluation";
export type Layers = { boxes: boolean; labels: boolean; trails: boolean };

export type VideoItem = {
  source_id: string;
  thumbnail_url: string;
  fps: number;
  total_frames: number;
} & ({ available: true; reason: null } | { available: false; reason: string });

export interface Run {
  run_id: string;
  source_id: string;
  width: number;
  height: number;
  fps: number;
  total_frames: number;
  model_name: string;
  model_id?: string | null;
  tracker_name: string;
  evaluation_ious?: number[];
  mode?: "live" | "replay";
}

export interface ModelOption {
  id: string;
  name: string;
  available: boolean;
}

export type ClassId = 0 | 1 | 2 | 3;
export interface Observation {
  track_id: number | null;
  class_id: ClassId;
  class_name: "car" | "bus" | "van" | "others";
  confidence: number;
  bbox_xyxy: [number, number, number, number];
}

export interface Frame {
  source_id: string;
  frame_index: number;
  source_frame_index: number | null;
  timestamp_s: number;
  image_url: string;
  tracked_count: number;
  observations: Observation[];
}

export type RunEvent =
  | ({ type: "frame"; run_id: string } & Frame)
  | ({ type: "end"; run_id: string } & (
      | { status: "completed"; partial: false; error: null }
      | { status: "stopped"; partial: true; error: null }
      | { status: "failed"; partial: true; error: string }
    ));

export interface Summary {
  distinct_track_ids: number;
  max_simultaneous_tracks: number;
  tracked_observations: number;
  average_processing_ms: number | null;
}

export interface Metrics {
  tp: number;
  fp: number;
  fn: number;
  precision: number | null;
  recall: number | null;
  f1: number | null;
  mean_iou: number | null;
}

export interface SeriesPoint {
  frame_index: number;
  timestamp_s: number;
  tracked_count: number;
  gt_count: number | null;
}

export interface Evaluation {
  run_id: string;
  source_id: string;
  iou: number;
  state: "pending" | "ready" | "unavailable";
  reason: string | null;
  summary: Summary | null;
  overall: Metrics | null;
  by_class: (Omit<Metrics, "mean_iou"> & {
    class_id: ClassId;
    mean_iou?: number | null;
  })[];
  series: SeriesPoint[];
}
