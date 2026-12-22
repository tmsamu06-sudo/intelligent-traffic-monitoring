import type { Frame, Layers } from "../data/contracts";
import type { Snapshot } from "../preview/SnapshotView";

import { trackColor } from "./trackColors";
import { trail } from "./trails";

export function TrackingOverlay({
  frame,
  history,
  width,
  height,
  layers,
  snapshot,
}: {
  frame: Frame | null;
  history: Frame[];
  width: number;
  height: number;
  layers: Layers;
  snapshot?: Snapshot;
}) {
  const index = frame?.frame_index ?? 30;
  const tracks = frame
    ? [
        ...history
          .filter(
            (p) => p.source_id === frame.source_id && p.frame_index < index,
          )
          .slice(-29),
        frame,
      ].flatMap((point) =>
        point.observations.map((obs) => ({
          frame: point.frame_index,
          id: obs.track_id,
          box: obs.bbox_xyxy,
          label: obs.class_name,
          score: obs.confidence,
        })),
      )
    : (snapshot?.tracks ?? []);
  const visible = tracks.filter((track) => track.frame === index);
  const labels: [number, number][] = [];
  function placeLabel(x: number, y: number) {
    const left = Math.max(0, Math.min(x, width - 122));
    for (let step = 0; step <= Math.ceil(height / 23); step++) {
      for (const top of [y - 21 - step * 23, y + step * 23]) {
        if (top < 0 || top + 21 > height) continue;
        if (
          labels.some(
            ([a, b]) => Math.abs(a - left) < 124 && Math.abs(b - top) < 23,
          )
        )
          continue;
        labels.push([left, top]);
        return "translate(" + left + " " + top + ")";
      }
    }
    return "translate(" + left + " 0)";
  }
  return (
    <svg viewBox={`0 0 ${width} ${height}`} aria-hidden="true">
      <g data-layer="trails" fill="none" strokeWidth="3">
        {layers.trails &&
          visible.map(
            ({ id }) =>
              id != null && (
                <path
                  key={id}
                  d={trail(tracks, id, index)}
                  stroke={trackColor(id)}
                />
              ),
          )}
      </g>
      <g data-layer="boxes" fill="none" strokeWidth="2.5">
        {layers.boxes &&
          visible.map(({ id, box: [x, y, right, bottom] }, i) => (
            <rect
              key={id ?? -i - 1}
              x={x}
              y={y}
              width={right - x}
              height={bottom - y}
              stroke={trackColor(id)}
            />
          ))}
      </g>
      <g data-layer="labels">
        {layers.labels &&
          visible.map(({ id, box: [x, y], label, score }, i) => (
            <g key={id ?? -i - 1} transform={placeLabel(x, y)}>
              <rect width="122" height="21" rx="3" fill="#101828ed" />
              <rect width="4" height="21" fill={trackColor(id)} />
              <text x="8" y="15" fontSize="13" fontWeight="600" fill="#fff">
                {label} #{id ?? "?"} {Math.round(score * 100)}%
              </text>
            </g>
          ))}
      </g>
    </svg>
  );
}
