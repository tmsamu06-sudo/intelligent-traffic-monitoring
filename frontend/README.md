# Traffic Monitor frontend

## Start a local replay

Run these commands from `frontend/`. Use Node.js 22.15 or a compatible newer release, npm and Python 3.10+. The data scripts use only the Python standard library. On Windows substitute `python` for `python3`.

```sh
npm ci
python3 -B scripts/snapshots.py
python3 -B scripts/prepare_runs.py
python3 -B scripts/prepare_evaluations.py
npm run dev
```

Open the Vite URL (normally http://127.0.0.1:5173). Direct links are `/#tracking`, `/#library` and `/#evaluation`. The UI can start without the scripts, but needs local data to play a clip.

The scripts use the five V0 runs in [the validation results file](../documentation/samu_v0_v1_results.csv). Restore their `../outputs/tracking/<run>/` folders and JPEGs in `../ai/dataset/images/val/` before generation. For accuracy metrics, also provide the matching normalized YOLO annotations in `../ai/dataset/labels/val/`. An empty label file means zero objects. A missing file means unknown ground truth and disables accuracy metrics and CSV export for that clip.

1. `snapshots.py` writes frame-30 previews and archived summaries to `public/snapshots/`.
2. `prepare_runs.py` joins frame and track rows, including zero-object frames, and copies raw images, `run.json` and `frames.json` to `public/demo/<source_id>/`. Only generator-owned folders with a `.local-v0` marker are refreshed.
3. `prepare_evaluations.py` writes `evaluation-0.50.json` and `evaluation-0.75.json` and declares both thresholds in the local run manifest. Re-run it after regenerating runs. A shared catalog at `/demo/catalog.json` takes priority over the preview list. A demo without `evaluation_ious` defaults to 0.50 only.

Generated assets are ignored by Git. The five clips require about 310 MB. Vite copies public files into the production build. Keep builds containing dataset images private.

## Demonstration

Choose MVI_20062, pause, toggle ID labels with Space and resume. The player only seeks through frames already delivered. Check frame 30 at 1.16 s with eight active tracks. When both processing and playback finish, the page moves to Evaluation once. Manual navigation remains available. A stopped or failed run does not trigger this transition.

The replay thumbnail restarts the same processed run without submitting another job. Selecting a library card starts a fresh run. Change IoU and export the displayed response. Each CSV contains Overall, Car, Bus, Van and Other. Precision, recall, F1 and mean IoU use raw 0–1 ratios. Unknown values are blank. An actual zero is exported as zero.

For each frame and class, tracked boxes in descending confidence order match the best unused ground-truth box at or above the selected IoU. Overall F1 uses summed counts. Mean IoU uses matched pairs only. This measures box agreement. Distinct track IDs do not establish vehicle identity continuity.

## Checks

```sh
npm test
npm run build
```

Use `npm run preview` to serve the production build. For browser checks, run `npm run dev -- --host 127.0.0.1 --port 5173 --strictPort` in one terminal and the following in another, using a Python environment with Playwright.

```sh
python3 -m pip install playwright
python3 -m playwright install chromium
python3 -B tests/evaluation_flow.py
python3 -B tests/player_smoke.py
python3 -B tests/evaluation_demo.py
```

| Check | Data and coverage |
| --- | --- |
| `npm test` | Synthetic frame streams, stale events, cancellation, duplicate frames and terminal states |
| `evaluation_flow.py` | Vite development server, two-frame fake client, no dataset. Tests both completion orders, reduced motion, one scroll, replay, stops, disabled cards, empty frames, late responses, pending polling and export during threshold changes |
| `player_smoke.py` | Local replay. Checks stepping, seeking, keyboard switches, labels, trails, fullscreen, missing images and retry |
| `evaluation_demo.py` | Local 800-frame replay. Pauses, hides labels, resumes, verifies automatic navigation, compares both downloaded CSVs with the table and saved evaluations and checks mobile width |

Local validation reference for MVI_20062 at IoU 0.50: 3,942 matched, 1,736 extra, 520 missed. Precision 69.4%, recall 88.3%, F1 77.8%, mean IoU 90.4%. At 0.75 the F1 is 74.2%.

## Server handoff

No live server is connected or tested in this checkout. The local demo uses recorded outputs. To integrate the server, keep `src/data/contracts.ts` and the `RunClient` interface in `src/data/runs.ts` as the boundary.

- Replace the preview catalog import in `useVideoSelection` with `listVideos(signal)`. Supply item availability and reasons. The five local validation clips are separate from the final 40-video test catalog.
- Pass a stable server client to `useRun` in `src/preview/usePreview.ts`. Implement start, subscription cleanup and stop. Each job needs a unique run ID. Use source timestamps and raw image URLs. Report connection loss as a failed end event and only emit complete, non-partial status after all frames.
- In `src/hooks/useEvaluation.ts` replace the `forDemoRun` binding with the shared `getEvaluation(run_id, iou, signal)`. Preserve the server's run ID. Return the requested source, IoU and state (pending, ready or unavailable). Advertise supported thresholds in `run.evaluation_ious`. Polling and cancellation stay in the hook.
- The preview table, chart, overlay and catalog can be replaced by the shared components when available. Keep the same data and callback contracts.
- Repeat the demonstration and both completion orders against real endpoints. Record server results separately with the server version, run ID, threshold and downloaded CSV.
