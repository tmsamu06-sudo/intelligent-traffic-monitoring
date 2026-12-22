import test from "node:test";
import assert from "node:assert/strict";
import { trail } from "../src/player/trails.ts";
import { series } from "../src/charts/series.ts";
import { evaluationFor, getEvaluation } from "../src/data/evaluation.ts";

test("trails stop at gaps, ignore anonymous detections and limit history", () => {
  const samples = [1, 2, 4, 5].map((frame) => ({
    frame,
    id: 1,
    box: [100, 60, 300, 160],
  }));
  assert.equal(trail(samples, 1, 4), "M200 110 L200 110 M200 110");
  assert.equal(trail(samples, null, 4), "");
  assert.equal(trail(Array(40).fill(samples[0]), 1, 1).split("M").length, 31);
});

test("zero is measured, missing reference breaks the path", () => {
  const points = [0, null, 2].map((gt_count, timestamp_s) => ({
    gt_count,
    timestamp_s,
    tracked_count: 0,
  }));
  assert.equal(series(points, true).truth, "M0 100h0M1000 0h0");
  for (const rows of [[], points.slice(0, 1), points]) {
    assert.doesNotMatch(series(rows, false).tracked, /NaN|Infinity/);
  }
});

test("replay UUID is bound to the selected clip and unsupported thresholds omit metrics", async (t) => {
  t.mock.method(globalThis, "fetch", async () =>
    Response.json({
      source_id: "sample",
      iou: 0.5,
      series: [],
      state: "ready",
      by_class: [],
      overall: { tp: 0 },
    }),
  );
  const getEvaluation = evaluationFor("sample");
  const signal = new AbortController().signal;
  assert.equal((await getEvaluation("new", 0.5, signal)).run_id, "new");
  assert.equal((await getEvaluation("next", 0.75, signal)).overall, null);
});

test("API evaluation preserves the run ID, polls pending responses and rejects stale data", async (t) => {
  const signal = new AbortController().signal;
  const response = { run_id: "live/a", iou: 0.75, state: "pending" };
  t.mock.method(globalThis, "fetch", async (url, options) => {
    assert.equal(url, "/api/runs/live%2Fa/evaluation?iou=0.75");
    assert.equal(options.signal, signal);
    return Response.json(response, { status: 202 });
  });
  assert.equal((await getEvaluation("live/a", 0.75, signal)).state, "pending");
  response.run_id = "old";
  await assert.rejects(getEvaluation("live/a", 0.75, signal), /Inconsistent/);
});
