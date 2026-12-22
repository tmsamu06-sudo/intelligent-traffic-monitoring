import { useEffect, useMemo, useRef, useState } from "react";
import type { Evaluation, Run } from "../data/contracts";
import { getEvaluation as getApiEvaluation } from "../data/evaluation";
import { forDemoRun } from "../preview/evaluation";

export function navigateTo(id: "tracking" | "evaluation") {
  history.replaceState(history.state, "", "#" + id);
  const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  document
    .getElementById(id)
    ?.scrollIntoView({ behavior: reduced ? "instant" : "smooth" });
}

export function useEvaluationScroll(
  completedId: string | undefined,
  ended: boolean,
  isCurrent: () => boolean,
) {
  const lastScrolled = useRef<string | null>(null);
  useEffect(() => {
    if (
      !completedId ||
      !ended ||
      !isCurrent() ||
      lastScrolled.current === completedId
    )
      return;
    lastScrolled.current = completedId;
    async function reveal() {
      if (document.fullscreenElement)
        await document.exitFullscreen().catch(() => {});
      if (isCurrent() && lastScrolled.current === completedId)
        navigateTo("evaluation");
    }
    void reveal();
  }, [completedId, ended, isCurrent]);
}

interface Result {
  key: string;
  data?: Evaluation;
  failed?: boolean;
}

export function useEvaluation(run: Run, iou: number, api: boolean) {
  const getEvaluation = useMemo(
    () => (api ? getApiEvaluation : forDemoRun(run)),
    [run, api],
  );
  const [attempt, retry] = useState(0);
  const key = JSON.stringify([run.run_id, iou, attempt]);
  const [result, setResult] = useState<Result>();
  useEffect(() => {
    const controller = new AbortController();
    const { signal } = controller;
    let timer: ReturnType<typeof setTimeout>;
    async function load() {
      try {
        const data = await getEvaluation(run.run_id, iou, signal);
        if (signal.aborted) return;
        if (
          data.run_id !== run.run_id ||
          data.source_id !== run.source_id ||
          data.iou !== iou ||
          !["ready", "pending", "unavailable"].includes(data.state)
        )
          throw new Error("Unexpected result");
        if (
          data.state === "ready" &&
          (!data.overall ||
            !Array.isArray(data.by_class) ||
            ![0, 1, 2, 3].every(
              (id) =>
                data.by_class.filter((row) => row.class_id === id).length === 1,
            ) ||
            data.by_class.length !== 4)
        )
          throw new Error("Incomplete result");
        setResult({ key, data });
        if (data.state === "pending") timer = setTimeout(load, 1000);
      } catch {
        if (!signal.aborted) setResult({ key, failed: true });
      }
    }
    queueMicrotask(() => {
      if (!signal.aborted) void load();
    });
    return () => {
      controller.abort();
      clearTimeout(timer);
    };
  }, [run, iou, key, getEvaluation]);

  return {
    ...(result?.key === key ? result : {}),
    retry: () => retry((n) => n + 1),
  };
}
