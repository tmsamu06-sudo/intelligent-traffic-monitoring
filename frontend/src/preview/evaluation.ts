import type { Evaluation, Run } from "../data/contracts";

export function forDemoRun(run: Run) {
  return async function getEvaluation(
    runId: string,
    iou: number,
    signal: AbortSignal,
  ): Promise<Evaluation> {
    if (runId !== run.run_id) throw new Error("Unknown replay.");
    const path = `/demo/${encodeURIComponent(run.source_id)}/evaluation-${iou.toFixed(2)}.json`;
    const response = await fetch(path, { signal, cache: "no-store" });
    if (
      response.status === 404 ||
      (response.ok &&
        response.headers.get("content-type")?.includes("text/html"))
    ) {
      return {
        run_id: runId,
        source_id: run.source_id,
        iou,
        state: "unavailable",
        reason: "No saved evaluation for this clip.",
        summary: null,
        overall: null,
        by_class: [],
        series: [],
      };
    }
    if (!response.ok) throw new Error("Could not load evaluation.");
    const data = await response.json();
    return { ...data, run_id: runId };
  };
}
