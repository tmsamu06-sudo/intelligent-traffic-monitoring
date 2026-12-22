import test from "node:test";
import assert from "node:assert/strict";
import { createDemoClient } from "../src/data/demoRun.ts";
import { initialRun, receive } from "../src/data/runs.ts";

const run = {
  source_id: "test",
  run_id: "new",
  fps: 25,
  width: 320,
  height: 240,
  total_frames: 2,
};
const frame = (i) => ({
  type: "frame",
  run_id: "new",
  source_id: "test",
  frame_index: i,
  source_frame_index: 119 + i,
  timestamp_s: (i - 1) / 25,
  image_url: "/sample.jpg",
  observations: [],
  tracked_count: 0,
});
const running = { ...initialRun, status: "running", run };
const end = {
  type: "end",
  run_id: "new",
  status: "completed",
  partial: false,
  error: null,
};

test("duplicate frame 30 and stale events cannot change the stored points", () => {
  const state = receive(
    { ...running, run: { ...run, total_frames: 800 } },
    frame(30),
  );
  assert.equal(state.frames.get(30).tracked_count, 0);
  for (const event of [
    frame(30),
    { ...frame(31), run_id: "old" },
    { ...end, run_id: "old" },
  ]) {
    assert.equal(receive(state, event), state);
  }
  assert.equal(state.frames.size, 1);
});

test("out of order frames, terminal state and partial flags", () => {
  const state = receive(receive(running, frame(2)), frame(1));
  assert.equal(state.frames.get(1).source_frame_index, 120);
  assert.equal(receive(state, end).status, "completed");
  assert.equal(receive(state, { ...end, partial: true }).status, "failed");
  assert.equal(receive(running, end).status, "failed");
  const stopped = receive(running, {
    ...end,
    partial: true,
    status: "stopped",
  });
  assert.equal(stopped.status, "stopped");
  assert.equal(receive(stopped, frame(1)), stopped);
});

function setup(t, frames = [frame(2), frame(1), frame(1)]) {
  t.mock.method(globalThis, "fetch", async (path) =>
    Response.json(path.endsWith("run.json") ? run : frames),
  );
  const client = createDemoClient();
  const start = () => client.startRun("test", new AbortController().signal);
  return { client, start };
}

test(
  "replays use fresh IDs, sort frames, preserve empty frames and end once",
  { timeout: 2000 },
  async (t) => {
    const { client, start } = setup(t);
    const a = await start(),
      b = await start();
    assert.notEqual(a.run_id, b.run_id);
    await client.stopRun(a.run_id);
    const seen = [];
    await new Promise((resolve) =>
      client.subscribe(b.run_id, (e) => {
        seen.push(e);
        if (e.type === "end") resolve();
      }),
    );
    assert.deepEqual(
      seen.map((e) => e.frame_index ?? e.status),
      [1, 2, "completed"],
    );
    assert.ok(seen.every((e) => e.run_id === b.run_id));
  },
);

test(
  "stopping twice emits just one partial ending",
  { timeout: 2000 },
  async (t) => {
    const { client, start } = setup(t);
    const { run_id } = await start();
    const seen = [];
    await new Promise((resolve) =>
      client.subscribe(run_id, (e) => {
        seen.push(e);
        if (e.type === "frame") void client.stopRun(run_id);
        else resolve();
      }),
    );
    await client.stopRun(run_id);
    assert.deepEqual(
      seen.map((e) => e.frame_index ?? e.status),
      [1, "stopped"],
    );
    assert.equal(seen[1].partial, true);
  },
);

test(
  "missing frames fail instead of reporting completion",
  { timeout: 2000 },
  async (t) => {
    const { client, start } = setup(t, [frame(1)]);
    const { run_id } = await start();
    const event = await new Promise((resolve) =>
      client.subscribe(run_id, resolve),
    );
    assert.equal(event.status, "failed");
    assert.equal(event.partial, true);
  },
);

test("unsubscribe cancels delivery, aborted starts do not create runs", async (t) => {
  const { client, start } = setup(t);
  const { run_id } = await start();
  const seen = [];
  const off = client.subscribe(run_id, (e) => seen.push(e));
  off();
  await new Promise((resolve) => setTimeout(resolve, 10));
  assert.equal(seen.length, 0);
  await assert.rejects(client.startRun("test", AbortSignal.abort()), {
    name: "AbortError",
  });
});
