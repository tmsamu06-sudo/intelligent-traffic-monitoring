import type { SeriesPoint } from "../data/contracts";

export function series(points: SeriesPoint[], evaluation: boolean) {
  const end = points.at(-1)?.timestamp_s ?? 0;
  const max = points.reduce(
    (m, p) => Math.max(m, p.tracked_count, evaluation ? (p.gt_count ?? 0) : 0),
    1,
  );
  function path(key: "tracked_count" | "gt_count") {
    let d = "";
    let connected = false;
    for (const p of points) {
      const count = p[key];
      if (count == null) {
        connected = false;
        continue;
      }
      const x = end ? (1000 * p.timestamp_s) / end : 0;
      const y = 100 - (100 * count) / max;
      d += connected ? "H" + x + "V" + y : "M" + x + " " + y + "h0";
      connected = true;
    }
    return d;
  }
  return {
    end,
    max,
    tracked: path("tracked_count"),
    truth: evaluation ? path("gt_count") : "",
  };
}
