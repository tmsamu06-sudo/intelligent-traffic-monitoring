# Tracking handoff

**Ready for backend integration.** The verified component accepts a local image sequence or video, yields per-frame observations, and exports a replayable result. This review covers the Python tracking module. HTTP routes, WebSocket delivery and the browser player belong to the next phase.

[Setup and CLI](tracking.md) · [Python interface](tracking.md#python-integration) · [Tests](../ai/tests/TRACKING_TESTS.md) · [Validation results](validation_report.md)

## Acceptance record

The local check used the tracking code from Git revision `229abc9` and the accompanying documentation update. A separate local Git clone used the existing Python environment. This checks repository completeness, without claiming a fresh dependency installation.

| Check             | Evidence                                                                                                                                                                                                                                                              |
| ----------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Repository alone  | The CLI help loaded. 87 tests passed and the opt-in real-model test skipped without the dataset or trained weights.                                                                                                                                                   |
| Full local suite  | 88 tests passed with `TRACKING_DEVICE=cpu`, including actual YOLO11n and ByteTrack inference.                                                                                                                                                                         |
| Checkpoint        | The trained model returned the four classes in order, car, bus, van and others. A box without an ID retained a null ID.                                                                                                                                               |
| Two fresh exports | Only the checkpoint and images 1–12 of MVI_20062 were added to the clone. Both profiles completed on CPU at 25 source FPS, preview off, with 12 decoded frames, 117 observations and 10 distinct IDs each. Both exports and the configuration pair passed validation. |
| Paired results    | Revalidating Samu’s ten original exports and regenerating both comparison CSVs reproduced the published files byte for byte.                                                                                                                                          |
| Independent run   | [Bendegúz’s report](tracking_independent_review.md) records 87 tests plus the separate CUDA test on revision `8f1cc4a`. The AI code was unchanged between that revision and `229abc9`. His report also covers the other ten exports and visual review of S41 and S01. |

The twelve-frame clip checks integration only. It cannot exercise the difference between 30 and 60 frames of retention. The [ten-sequence study](validation_results.csv) is the relevant comparison. Samu’s historical preview settings differed between profiles, and the requested MPS device was not confirmed. Do not use those runs to claim a speed improvement.

## Data and lifecycle checks

The following checks used temporary inputs and outputs. The [test guide](../ai/tests/TRACKING_TESTS.md) describes how to repeat them.

| Scenario                        | Result                                                                                                                                                                                                                                                                                                |
| ------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Clip from source images 120–131 | Local frames 1, 6 and 12 mapped to source frames 120, 125 and 131 at 0.00, 0.20 and 0.44 seconds. Raw pixels matched the packet. The CSV IDs and boxes matched all eight tracked observations on each selected frame. Decoded images were closer to the rendered frames than to the raw images.       |
| New source after a failure      | Two valid videos completed. A truncated MP4 failed before session creation. A third video completed in the same process. A separate injected processing error preserved four frames with failed status. The next valid run completed. Earlier exports remained unchanged.                             |
| Headless consumer               | A background worker produced JSON without image arrays. A coordinated stop after four frames yielded a partial result. A second source started cleanly. A stop at the known last frame yielded a complete result. Each simulated consumer saw one terminal event. No network connection was involved. |
| Replay lookup                   | The original 800-frame MVI_20062 baseline has eight tracked observations at local frame 30 and time 1.16 s. The raw JPEG exists. The short acceptance clip does not include this frame.                                                                                                               |

## Contract for the next phase

1. Give each live selection its own session, output folder and cancellation event. Treat IDs as local to that run. Keep V0 as the demo default and V1 as a separate fixed comparison profile.
2. Read the packet generator in a worker. Keep the raw BGR image out of JSON. Use the local frame index to resolve the image and the original frame index to align source annotations.
3. On a switch, signal cancellation, close the generator, writer and session, then release the run. A stop request cannot interrupt inference already in progress. Determine completion from the exported count and reason for termination.
4. For replay, use every frame row and attach only matching track rows. Empty frames remain visible. Keep the original export read-only. An observation without a track ID can appear live and be absent from replay.
5. Check final status before showing results. Failed and stopped runs are partial. ID counts are diagnostics. Reserve accuracy claims for evaluation with appropriate reference labels.

## Scope of the sign-off

The automated checks and independent review support a technical handoff. No additional personal sign-off is assumed. The team should still exchange operator roles for the live demonstration. The final 40-sequence test and any ground-truth accuracy measurements are separate work.
