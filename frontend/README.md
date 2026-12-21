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

Select a preview and press **Start replay**. The client loads recorded frame metadata, then emits events in order at approximately the source rate. **Pause** holds the displayed frame while the received count grows. **Resume** continues from that position. **Stop** ends delivery and **Replay** creates another run ID. **Retry** restarts after a loading error. Selecting a different clip releases the previous subscription. The evaluation panel shows archived counts for the full original run even if a replay is stopped. Live inference, seeking and ground-truth evaluation are separate work.

## Tests

Run `npm test` with Node 22.15 or equivalent support for the experimental TypeScript stripping flag. These tests run without the dataset. Run `npm run build` for the type and production build checks.

## Integration

- `src/data/runs.ts` declares the run client and filters events using the run ID, source ID and 1-based frame index. `src/data/demoRun.ts` supplies the local client. A future server adapter should report a lost connection as a failed terminal event. The React hook accepts a client so the same UI can use either implementation.
- `src/hooks/useRun.ts` owns the processing lifecycle. `src/preview/usePreview.ts` owns the temporary playback cursor independently. The next player implementation can replace the latter.

- `src/data/contracts.ts` defines the shared TypeScript types. Frame and source numbers are distinct. A missing track ID is null.
- `src/App.tsx` owns section navigation, selection and layer preferences. The inline navigation can move into `Header({ activeSection, onNavigate })`.
- `src/preview/SnapshotView.tsx` and `src/App.module.css` provide temporary visuals. Keep the planned catalog, header, charts, overlay and shared styles in their own modules. The snapshot JSON is private to this preview. Use the shared contracts for the demo and server.
- For the first check, select MVI_20062. Expect eight tracks at 1.16 seconds. Toggle boxes, labels and trails independently. Switch to MVI_20064 and verify twelve tracks and updated summary data.
