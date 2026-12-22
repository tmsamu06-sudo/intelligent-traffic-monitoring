import type { Frame, Run, RunEvent } from "./contracts";
import type { RunClient } from "./runs";

type Listener = (event: RunEvent) => void;

async function read(path: string, signal: AbortSignal) {
  const response = await fetch(path, { signal });
  if (
    !response.ok ||
    !response.headers.get("content-type")?.includes("application/json")
  ) {
    throw new Error(
      "Demo data unavailable. Prepare the local replay data and retry.",
    );
  }
  return response.json();
}

function validateFrames(data: Frame[], run: Run): Frame[] {
  if (!Array.isArray(data)) throw new Error("Invalid frame list.");
  const unique = new Map<number, Frame>();
  for (const frame of data) {
    const i = frame.frame_index;
    if (
      frame.source_id !== run.source_id ||
      !Number.isInteger(i) ||
      i < 1 ||
      i > run.total_frames ||
      !frame.image_url ||
      !Number.isFinite(frame.timestamp_s) ||
      !Array.isArray(frame.observations) ||
      frame.tracked_count !==
        frame.observations.filter((o) => o.track_id != null).length ||
      frame.observations.some(
        (o) => !Array.isArray(o.bbox_xyxy) || o.bbox_xyxy.length !== 4,
      )
    ) {
      throw new Error(`Invalid data for frame ${i}.`);
    }
    if (!unique.has(i)) unique.set(i, frame);
  }
  if (unique.size !== run.total_frames)
    throw new Error("Missing frames in this replay.");
  return Array.from(unique.values()).sort(
    (a, b) => a.frame_index - b.frame_index,
  );
}

export function createDemoClient(): RunClient {
  const active = new Map<string, { run: Run; stop?: () => void }>();

  return {
    async startRun(sourceId, signal) {
      const data = await read(
        `/demo/${encodeURIComponent(sourceId)}/run.json`,
        signal,
      );
      signal.throwIfAborted();
      if (
        data.source_id !== sourceId ||
        !Number.isInteger(data.total_frames) ||
        data.total_frames < 1 ||
        !Number.isFinite(data.fps) ||
        data.fps <= 0 ||
        !(data.width > 0 && data.height > 0)
      )
        throw new Error("Invalid run metadata.");
      const run: Run = { ...data, run_id: crypto.randomUUID(), mode: "replay" };
      active.set(run.run_id, { run });
      return run;
    },

    subscribe(runId, emit: Listener) {
      const entry = active.get(runId);
      if (!entry || entry.stop)
        throw new Error("Replay is unavailable or already subscribed.");
      const { run } = entry;
      const controller = new AbortController();
      let timer: ReturnType<typeof setTimeout>;
      let sent = 0;

      function dispose() {
        clearTimeout(timer);
        controller.abort();
        active.delete(runId);
      }

      function finish(event: Extract<RunEvent, { type: "end" }>) {
        if (controller.signal.aborted) return;
        dispose();
        emit(event);
      }

      const end = { type: "end", run_id: runId } as const;
      const completed = () =>
        finish({ ...end, status: "completed", partial: false, error: null });
      entry.stop = () =>
        sent === run.total_frames
          ? completed()
          : finish({ ...end, status: "stopped", partial: true, error: null });

      read(
        `/demo/${encodeURIComponent(run.source_id)}/frames.json`,
        controller.signal,
      )
        .then((data) => {
          if (controller.signal.aborted) return;
          const frames = validateFrames(data, run);
          function sendNext() {
            if (controller.signal.aborted) return;
            const frame = frames[sent++];
            emit({ ...frame, type: "frame", run_id: runId });
            if (controller.signal.aborted) return;
            if (sent === frames.length) completed();
            else timer = setTimeout(sendNext, 1000 / run.fps);
          }
          sendNext();
        })
        .catch((error) =>
          finish({
            ...end,
            status: "failed",
            partial: true,
            error:
              error instanceof Error
                ? error.message
                : "Replay connection failed.",
          }),
        );
      return dispose;
    },

    async stopRun(runId) {
      active.get(runId)?.stop?.();
      active.delete(runId);
    },
  };
}

export const demoClient = createDemoClient();
