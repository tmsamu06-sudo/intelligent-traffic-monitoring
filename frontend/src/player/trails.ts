type Sample = { frame: number; id: number | null; box: number[] };

export function trail(samples: Sample[], id: number | null, index: number) {
  if (id == null) return "";
  const points = samples
    .filter((p) => p.id === id && p.frame <= index)
    .slice(-30);
  return points
    .map(
      ({ frame, box: [x, y, r, b] }, i) =>
        (points[i - 1]?.frame === frame - 1 ? "L" : "M") +
        (x + r) / 2 +
        " " +
        (y + b) / 2,
    )
    .join(" ");
}
