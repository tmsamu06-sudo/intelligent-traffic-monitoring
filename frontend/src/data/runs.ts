import type { Frame, Run, RunEvent } from "./contracts";

export interface RunClient {
  startRun(sourceId: string, signal: AbortSignal, modelId?: string): Promise<Run>;
  subscribe(runId: string, onEvent: (event: RunEvent) => void): () => void;
  stopRun(runId: string): Promise<void>;
}

export type RunState = {
  run: Run | null;
  status: "idle" | "starting" | "running" | "completed" | "stopped" | "failed";
  frames: ReadonlyMap<number, Frame>;
  error: string | null;
};

export const initialRun: RunState = {
  run: null,
  status: "idle",
  frames: new Map(),
  error: null,
};

export function receive(state: RunState, event: RunEvent): RunState {
  const { run, frames } = state;
  if (!run || run.run_id !== event.run_id || state.status !== "running")
    return state;

  if (event.type === "end") {
    if (
      event.partial !== (event.status !== "completed") ||
      (event.status === "completed" && frames.size !== run.total_frames)
    ) {
      return {
        ...state,
        status: "failed",
        error: "Incomplete or inconsistent run.",
      };
    }
    return { ...state, status: event.status, error: event.error };
  }

  const i = event.frame_index;
  if (
    event.source_id !== run.source_id ||
    frames.has(i) ||
    !Number.isInteger(i) ||
    i < 1 ||
    i > run.total_frames
  )
    return state;

  return { ...state, frames: new Map(frames).set(i, event) };
}

async function post(path: string, body?: object) {
  const response = await fetch("/api/runs" + path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: body && JSON.stringify(body),
  });
  const data = await response.json();
  if (!response.ok) {
    throw new Error(
      typeof data.detail === "string"
        ? data.detail
        : "Tracking request failed.",
    );
  }
  return data;
}

let pending = Promise.resolve();
function enqueue<T>(operation: () => Promise<T>) {
  const task = pending.then(operation);
  pending = task.then(
    () => {},
    () => {},
  );
  return task;
}

async function stop(runId: string) {
  const end = await post("/" + encodeURIComponent(runId) + "/stop");
  if (end.run_id !== runId || end.type !== "end")
    throw new Error("Unexpected stop response.");
}

export function startRun(
  sourceId: string,
  signal: AbortSignal,
  modelId = "v0",
): Promise<Run> {
  return enqueue(async () => {
    signal.throwIfAborted();
    const run: Run = await post("", { source_id: sourceId, model_id: modelId });
    if (!run.run_id) throw new Error("Missing tracking run ID.");
    if (signal.aborted || run.source_id !== sourceId) {
      await stop(run.run_id);
      signal.throwIfAborted();
      throw new Error("Unexpected video in tracking response.");
    }
    return run;
  });
}

export function stopRun(runId: string) {
  return enqueue(() => stop(runId));
}

export function subscribe(runId: string, onEvent: (event: RunEvent) => void) {
  const url = new URL(
    "/api/runs/" + encodeURIComponent(runId) + "/events",
    location.origin,
  );
  url.protocol = location.protocol === "https:" ? "wss:" : "ws:";
  const socket = new WebSocket(url);
  let closed = false;
  let pendingFrame: Extract<RunEvent, { type: "frame" }> | null = null;
  socket.binaryType = "blob";

  function disconnect() {
    closed = true;
    socket.close();
  }

  function fail() {
    if (closed) return;
    disconnect();
    void stopRun(runId).catch(console.error);
    onEvent({
      type: "end",
      run_id: runId,
      status: "failed",
      partial: true,
      error: "Tracking connection interrupted.",
    });
  }

  socket.onmessage = (message) => {
    if (closed) return;
    if (message.data instanceof Blob) {
      if (!pendingFrame) return fail();
      const frame = pendingFrame;
      pendingFrame = null;
      onEvent({ ...frame, image_url: URL.createObjectURL(message.data) });
      return;
    }
    if (pendingFrame) return fail();
    let event: RunEvent & { image_transport?: string };
    try {
      event = JSON.parse(message.data);
    } catch {
      return fail();
    }
    if (
      !event ||
      event.run_id !== runId ||
      !["frame", "end"].includes(event.type)
    )
      return fail();
    if (event.type === "frame" && event.image_transport === "websocket") {
      pendingFrame = event;
      return;
    }
    if (event.type === "end") closed = true;
    onEvent(event);
  };
  socket.onerror = fail;
  socket.onclose = fail;
  return disconnect;
}

export const apiClient: RunClient = { startRun, subscribe, stopRun };
