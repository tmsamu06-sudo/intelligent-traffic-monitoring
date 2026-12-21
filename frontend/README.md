# Traffic Monitor frontend

Run the following from `frontend/` with Node.js and npm. Tested with Node 22.15.0 and npm 10.9.2.

```sh
npm ci
npm run dev
```

The three sections are `/#tracking`, `/#library` and `/#evaluation`. Use `npm run build` to type-check and build. Use `npm run preview` to serve the build locally.

## Local validation replay

Run these commands from the frontend directory with Python 3.10 or newer. On Windows use `python` in place of `python3`.

```sh
python3 -B scripts/snapshots.py
python3 -B scripts/prepare_runs.py
npm run dev
```

Both scripts use the Python standard library and look up the five recorded V0 directories listed in [Samu's table](../documentation/samu_v0_v1_results.csv). A fresh clone needs the corresponding exports in `../outputs/tracking/` and raw frames in `../ai/dataset/images/val/`. The scripts skip missing sources. The frontend can start without those assets, but the library will be empty.

- The first command builds the five frame-30 previews and archived summaries in `public/snapshots/`.
- The second joins frame rows and track rows, including frames with zero objects. It writes `run.json`, ordered `frames.json` and raw JPEGs to `public/demo/<source_id>/`. It leaves existing demo folders alone unless they have the generator's `.local-v0` marker. All five local runs use about 310 MB. The original exports remain untouched.
- Both generated directories are ignored by Git. Vite copies the public files into the local build. Keep builds containing dataset images private.

Select a video to start replay automatically, or press play on the initial snapshot. Pause freezes the display while delivery continues. Step advances one frame while paused. Seeking pauses playback and is limited to the continuous range of received frames. Use fullscreen to enlarge the image, overlay and controls together. Stop ends delivery. Replay and Retry start fresh runs. A saved summary appears on the initial snapshot or after playback finishes.

## Single validation replay and display tests

For the current MVI_20062 export, use this alternative to the five archived runs.
Run from frontend with PyYAML in the gtl-dl environment. The command refreshes
the local MVI_20062 replay and catalog. Avoid mixing exports in the same folder.
The generated catalog takes precedence over the legacy snapshot index.

```sh
python -B scripts/prepare_demo.py ../outputs/frontend_demo/MVI_20062_20261221_213624
PYTHONPATH=scripts python -B -m unittest discover -s tests
npm test
npm run build
```

The replay catalog contains one playable clip. The separate test_catalog.json
records numeric continuity, not replay availability. Expect 37 of 40 continuous
sequences and gaps in MVI_39051, MVI_39211 and MVI_39271. Test FPS defaults to
25 and can be overridden with --test-fps. The synthetic empty fixture is only
for tests. Never publish public/demo or the resulting dist directory.

Check 800 raw images at 960 × 540, 25 FPS, 32 seconds, 5,709 tracked boxes,
55 distinct IDs, peak 12 and no empty frames. Frame 30 has eight tracks at
1.16 s. The last frame has three at 31.96 s. Mean processing time is 16.5 ms.
IDs do not measure the number of unique vehicles.

The offline sample matches tracked boxes to unused same-class validation labels
in descending confidence order at IoU ≥ 0.50. Expect 3,949 matched, 1,760 extra,
513 missed, precision 69.2%, recall 88.5%, F1 77.7% and mean matched IoU 90.3%.
Missing files break the reference curve and suppress aggregate scores.
An empty label file counts as zero. Other thresholds have no saved results.

With Vite on port 5173 and Python Playwright installed:

1. Run `python tests/layout_smoke.py` (optionally set BROWSER_CHANNEL=msedge).
   Check 1536 × 1024, 1280 × 720 and 390 × 844. Verify keyboard navigation,
   independent layers and table scrolling. The test intercepts the library
   request in memory to exercise expansion and filtering with real thumbnails.
2. Run `python tests/player_smoke.py` with Playwright Chromium. Check that
   seeking back restores the overlay and fullscreen keeps it aligned.
3. Select the replay twice rapidly, stop and verify Tracking remains visible.
   Replay through frame 800 and open Evaluation. Check the summary and class
   totals. Automatic scrolling on completion is pending playback integration.
   Repeat with distinct playable sources when multiple exports are available.

## Tests

Run `npm test` with Node 22.15 or equivalent support for the experimental TypeScript stripping flag. These tests run without the dataset. Run `npm run build` for the type and production build checks.

For an optional browser check, start Vite on port 5173 with the validation demos prepared. Run `python tests/player_smoke.py` from `frontend` using Python with Playwright and Chromium installed. This checks stepping, seeking, overlay alignment, missing images and retry.

## Integration

- `src/data/runs.ts` declares the run client and filters events using the run ID, source ID and 1-based frame index. `src/data/demoRun.ts` supplies the local client. A future server adapter should report a lost connection as a failed terminal event. The React hook accepts a client so the same UI can use either implementation.
- `src/hooks/useRun.ts` owns the processing lifecycle. `src/hooks/usePlayback.ts` owns the display cursor and source timing. `src/player/Player.tsx` combines the decoded image with the shared tracking overlay.

- `src/data/contracts.ts` defines the shared TypeScript types. Frame and source numbers are distinct. A missing track ID is null.
- `src/App.tsx` owns section navigation, selection and layer preferences. Navigation is rendered by `Header({ activeSection, onNavigate })`.
- `src/preview/SnapshotView.tsx` and `src/App.module.css` provide temporary visuals. The library, layout, charts, player overlay and evaluation use shared modules. The snapshot JSON is private to this preview. Use the shared contracts for the demo and server.
- For the first check, select MVI_20062. Expect eight tracks at 1.16 seconds. Toggle boxes, labels and trails independently. With the archived catalog, switch to MVI_20064 and verify playback restarts with a clean history.
