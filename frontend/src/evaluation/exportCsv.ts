import type { Evaluation } from "../data/contracts";

export const classes = ["Car", "Bus", "Van", "Other"] as const;

function field(value: string | number | null | undefined) {
  if (value == null) return "";
  const text =
    typeof value === "string" && /^\s*[=+@-]/.test(value)
      ? "'" + value
      : String(value);
  return /[",\r\n]/.test(text) ? '"' + text.replaceAll('"', '""') + '"' : text;
}

export function evaluationCsv(data: Evaluation) {
  if (data.state !== "ready" || !data.overall)
    throw new Error("Evaluation unavailable");
  const header = [
    "run_id",
    "source_id",
    "iou_threshold",
    "class",
    "tp",
    "fp",
    "fn",
    "precision_0_1",
    "recall_0_1",
    "f1_0_1",
    "mean_iou_0_1",
  ];
  const rows = [
    data.overall,
    ...[...data.by_class].sort((a, b) => a.class_id - b.class_id),
  ];
  return (
    [
      header.join(","),
      ...rows.map((row, i) =>
        [
          data.run_id,
          data.source_id,
          data.iou,
          i ? classes[i - 1] : "Overall",
          row.tp,
          row.fp,
          row.fn,
          row.precision,
          row.recall,
          row.f1,
          row.mean_iou,
        ]
          .map(field)
          .join(","),
      ),
    ].join("\r\n") + "\r\n"
  );
}

export function exportCsv(data: Evaluation) {
  const blob = new Blob([evaluationCsv(data)], {
    type: "text/csv;charset=utf-8",
  });
  const link = document.createElement("a");
  link.href = URL.createObjectURL(blob);
  link.download = `${data.source_id}-iou-${data.iou.toFixed(2)}.csv`;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}
