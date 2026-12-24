# Catalog and evaluation integration

Run from the repository root in the tracker environment (Python 3.10+).
The data adapters use Pillow, PyYAML and Pydantic 2. The API uses one worker.

```sh
python -m pip install -r backend/requirements.txt Pillow PyYAML 'pydantic>=2'
DEMO_RUN=outputs/frontend_demo/MVI_20062_20261221_213624 python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --workers 1
```

In another terminal, start the existing Vite proxy and the API client.

```sh
cd frontend
npm ci
VITE_RUN_MODE=api npm run dev
```

Set VITE_RUN_MODE=demo to use the local static demo. The API does not need frontend/public/demo.
For live tracking start the same server without DEMO_RUN. Set TRACKING_DEVICE=0
for the first CUDA device. Restart after changing the dataset or mode because
the catalog and thumbnails are cached. A saved export must include completed
metadata, frames.csv, tracks.csv and summary.json. Its original image path
identifies the split. Images and labels come from the local ai/dataset tree.

## Verification

```sh
python -m pip install httpx
python -B -m unittest backend.test_data -v
```

- Visit /docs on port 8000. GET /api/videos lists one replay or the test inventory.
  For the current test set check 40 cards and 37 playable clips. MVI_39051,
  MVI_39211 and MVI_39271 are missing frames. POST /api/runs with one of those
  IDs should return 409. Unknown IDs return 404.
- In replay mode select MVI_20062. Pause and hide boxes while keeping labels.
  Frame 30 is at 1.16 s with eight tracks. Resume through frame 800. Verify one
  scroll, 55 distinct track IDs, 5,709 tracked boxes, peak 12 and matching CSV
  run IDs for both thresholds. This export has 3,949/1,760/513 TP/FP/FN at
  0.50 and 3,766/1,943/696 at 0.75. Other exports may differ.
- In live mode start MVI_39031 and select another available clip. Check for a
  stop response before the next start, a fresh run ID and cleared overlay.
  A stopped run must not cause automatic navigation.
- The client polls on 202. An empty label file counts as zero. Missing, invalid
  or unreadable labels suppress aggregate metrics and preserve the series and
  summary. Ratios use unrounded counts, with null for undefined denominators.
