import { useCallback, useEffect, useRef, useState } from "react";
import {
  initialRun,
  receive,
  type RunClient,
  type RunState,
} from "../data/runs";
import { demoClient } from "../data/demoRun";

interface Attempt {
  controller: AbortController;
  runId?: string;
  unsubscribe?: () => void;
}

const alwaysCurrent = () => true;

export function useRun(
  sourceId: string,
  client: RunClient = demoClient,
  isCurrent = alwaysCurrent,
) {
  const [state, setState] = useState<RunState>(initialRun);
  const current = useRef<Attempt | null>(null);
  const frameUrls = useRef(new Set<string>());

  const release = useCallback(() => {
    for (const url of frameUrls.current) URL.revokeObjectURL(url);
    frameUrls.current.clear();
    const previous = current.current;
    current.current = null;
    if (!previous) return;
    previous.controller.abort();
    previous.unsubscribe?.();
    if (previous.runId)
      void client.stopRun(previous.runId).catch(console.error);
  }, [client]);

  useEffect(() => {
    setState(initialRun);
    return release;
  }, [release, sourceId]);

  const start = useCallback(async (modelId = "v0") => {
    if (!isCurrent()) return;
    release();
    const attempt: Attempt = { controller: new AbortController() };
    current.current = attempt;
    setState({ ...initialRun, status: "starting" });
    try {
      const run = await client.startRun(sourceId, attempt.controller.signal, modelId);
      if (!isCurrent() || current.current !== attempt) {
        await client.stopRun(run.run_id);
        return;
      }
      attempt.runId = run.run_id;
      setState({ ...initialRun, run, status: "running" });
      const unsubscribe = client.subscribe(run.run_id, (event) => {
        if (event.type === "frame" && event.image_url.startsWith("blob:")) {
          if (!isCurrent() || current.current !== attempt) {
            URL.revokeObjectURL(event.image_url);
            return;
          }
          frameUrls.current.add(event.image_url);
        }
        if (
          !isCurrent() ||
          current.current !== attempt ||
          event.run_id !== run.run_id
        )
          return;
        setState((previous) => receive(previous, event));
        if (event.type === "end") {
          current.current = null;
          attempt.unsubscribe?.();
        }
      });
      if (current.current === attempt) attempt.unsubscribe = unsubscribe;
      else unsubscribe();
    } catch (error) {
      if (!isCurrent() || current.current !== attempt) return;
      release();
      setState((previous) => ({
        ...previous,
        status: "failed",
        error:
          error instanceof Error ? error.message : "Could not start tracking.",
      }));
    }
  }, [client, release, sourceId, isCurrent]);

  const stop = useCallback(async () => {
    const attempt = current.current;
    if (!attempt) return;
    if (!attempt.runId) {
      release();
      setState({ ...initialRun, status: "stopped" });
      return;
    }
    try {
      await client.stopRun(attempt.runId);
    } catch {
      if (!isCurrent() || current.current !== attempt) return;
      release();
      setState((previous) => ({
        ...previous,
        status: "failed",
        error: "Could not stop the run.",
      }));
    }
  }, [client, release, isCurrent]);

  return { ...state, start, stop, retry: start };
}
