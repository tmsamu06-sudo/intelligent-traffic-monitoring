import type { Evaluation } from "./contracts";

export async function getEvaluation(
  runId: string,
  iou: number,
  signal: AbortSignal,
): Promise<Evaluation> {
  const url =
    "/api/runs/" +
    encodeURIComponent(runId) +
    "/evaluation?iou=" +
    iou.toFixed(2);
  const response = await fetch(url, { signal, cache: "no-store" });
  if (!response.ok) throw new Error("Evaluation request failed.");
  const data: Evaluation = await response.json();
  if (
    data.run_id !== runId ||
    data.iou !== iou ||
    (response.status === 202) !== (data.state === "pending")
  ) {
    throw new Error("Inconsistent evaluation response.");
  }
  return data;
}

export function evaluationFor(sourceId: string) {
  return async function getEvaluation(
    runId: string,
    iou: number,
    signal: AbortSignal,
  ): Promise<Evaluation> {
    const url =
      "/demo/" + encodeURIComponent(sourceId) + "/evaluation-" + iou.toFixed(2) + ".json";
    const response = await fetch(url, { signal });
    if (
      response.status === 404 ||
      (response.ok &&
        response.headers.get("content-type")?.includes("text/html"))
    ) {
      return {
        run_id: runId,
        source_id: sourceId,
        iou,
        state: "unavailable",
        summary: null,
        overall: null,
        by_class: [],
        series: [],
        reason: "No saved evaluation.",
      };
    }
    if (!response.ok) throw new Error("Evaluation request failed.");
    const result: Evaluation = await response.json();
    if (
      result.source_id !== sourceId ||
      ![0.5, 0.75].includes(result.iou) ||
      !Array.isArray(result.series) ||
      !Array.isArray(result.by_class)
    )
      throw new Error("Unexpected evaluation data.");
    if (iou !== result.iou || result.state !== "ready") {
      return {
        ...result,
        run_id: runId,
        iou,
        overall: null,
        by_class: [],
        state: iou === result.iou ? result.state : "unavailable",
        reason:
          iou === result.iou
            ? result.reason
            : "No matching saved evaluation for this threshold.",
      };
    }
    return { ...result, run_id: runId };
  };
}
