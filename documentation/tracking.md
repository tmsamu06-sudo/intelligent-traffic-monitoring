# Vehicle tracking guide

Run one traffic sequence, verify its export, or consume tracked frames directly from Python. All commands start in the repository root. The command-line runner works without a window by default.

[Setup](#setup) · [First run](#first-run) · [Inputs](#inputs) · [CLI reference](#cli-reference) · [Pipeline](#pipeline) · [Export reference](#export-reference) · [Verification](#verification) · [Python integration](#python-integration) · [Experiments](#experiments) · [Troubleshooting](#troubleshooting)

## Setup

### Python environment

Use Python 3.10 or later. The team ran the module with Python 3.10 on NVIDIA hardware under WSL2 and Python 3.13 on macOS. The commands below describe a fresh environment. If the project environment already works, skip to the device check.

```sh
python -m venv .venv
```

Activate it with `source .venv/bin/activate` in Bash or Zsh, or `.\.venv\Scripts\Activate.ps1` in Windows PowerShell. Install a matching pair of PyTorch and torchvision builds for the target device. For a CPU setup, start with the following commands.

```sh
python -m pip install torch torchvision
python -m pip install ultralytics==8.4.137 opencv-python numpy Pillow matplotlib PyYAML lap pytest
```

For NVIDIA, use a CUDA-enabled PyTorch and torchvision pair compatible with the machine. The [verified NVIDIA environment](tracking_independent_review.md#2-test-environment) used PyTorch 2.6.0+cu118 and Ultralytics 8.4.215. Use the same dependencies for both profiles within an experiment. These examples do not pin every transitive dependency.

Check the interpreter and hardware before choosing a device.

```sh
python -c "import sys, cv2, torch, ultralytics, lap; print(sys.executable, cv2.__version__, torch.__version__, ultralytics.__version__); print('CUDA', torch.cuda.is_available(), 'MPS', torch.backends.mps.is_available())"
python -m ai.tracker.tracker --help
```

Use `--device cpu` if neither accelerator is available. A requested device in metadata alone does not prove hardware acceleration. The [real-model test](../ai/tests/TRACKING_TESTS.md) checks the predictor device on every frame.

### Local files

Git excludes the dataset, trained checkpoint and generated exports. Obtain the team's trusted checkpoint and the required input files separately. For the examples, arrange them as follows.

```text
ai/
├── model/runs/detect/yolo11_detector/weights/best.pt
├── dataset/images/
│   ├── val/MVI_20062_img00001.jpg
│   ├── val/MVI_20062_img00002.jpg
│   └── test/…
└── tracker/
    ├── bytetrack.yaml
    └── bytetrack_tuned.yaml
```

The YAML profiles are versioned. The default checkpoint is the trained YOLO11n model. The base `yolo11n.pt` used in [training](../ai/model/train.py) has a different role. A custom path is accepted through `--weights`. Check the model label order before interpreting exports.

| Class ID | Label  |
| -------: | ------ |
|        0 | car    |
|        1 | bus    |
|        2 | van    |
|        3 | others |

Inference needs images or a video. Reference annotations are needed separately for accuracy evaluation.

## First run

**Short CPU check.** With the full validation sequence installed, process twelve frames.

```sh
python -m ai.tracker.tracker --source ai/dataset/images/val/MVI_20062_img00001.jpg --fps 25 --device cpu --max-frames 12
```

Copy the path printed after `Output:`. For a sequence longer than 12 frames, expect `Status: stopped`, 12 exported frames and `partial=true`. This is an intentional early stop. Source inspection still reads the entire image sequence before inference.

**Complete run.** Remove the limit. The project's full MVI_20062 validation sequence has 800 frames. On a computer with CUDA, replace `cpu` with `cuda`. Add `--show` only when a graphical display is available.

```sh
python -m ai.tracker.tracker --source ai/dataset/images/val/MVI_20062_img00001.jpg --fps 25 --device cpu
```

Expect `completed`, `partial=false` and 800 frames. For a faster complete check, the [integration test](../ai/tests/TRACKING_TESTS.md) isolates exactly 12 source images in a temporary directory and runs to the end.

**Video file.** Replace the example path with an existing file.

```sh
python -m ai.tracker.tracker --source "ai/videos/input/traffic.mp4" --device cpu
```

## Inputs

| Input                | How the reader handles it                                                                                                                                                                                                                         |
| -------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| JPEG or PNG sequence | Pass one existing `<source_id>_img<number>` file. The reader gathers matching files in that directory with the same suffix, sorts numerically and rejects gaps, duplicates, unreadable images and inconsistent dimensions. Supply a positive FPS. |
| MP4, AVI, MOV or MKV | The filename stem becomes the source ID. OpenCV reads the FPS, frame count and first frame. An explicit `--fps` checks the reported rate within 0.01 FPS. It does not resample the video.                                                         |

**Selecting a JPEG selects its whole sequence.** Passing image 120 in a directory containing images 1–800 starts at image 1. To process a clip starting at 120, copy only the desired contiguous range into a separate directory and preserve the filenames.

Use positive, even dimensions for MP4 export. The runner assumes constant FPS and processes every frame in order. It derives timestamps from the frame number. It does not preserve variable presentation timestamps or audio. For video with an unknown frame count, reaching the end of decoding cannot establish that every original frame was readable.

## CLI reference

Run `python -m ai.tracker.tracker` with the options below. The source path is relative to the working directory. Relative weights, tracker and output paths resolve from the project root. Quote paths containing spaces.

| Option         | Default                                                | Meaning                                                                     |
| -------------- | ------------------------------------------------------ | --------------------------------------------------------------------------- |
| `--source`     | Required                                               | One image file in a sequence, or one video file                             |
| `--weights`    | `ai/model/runs/detect/yolo11_detector/weights/best.pt` | Trained detector checkpoint                                                 |
| `--tracker`    | `ai/tracker/bytetrack.yaml`                            | ByteTrack configuration                                                     |
| `--fps`        | Read from video                                        | Required for image sequences, optional consistency check for video          |
| `--device`     | `0`                                                    | GPU index, `cuda` for GPU 0, `cpu` or `mps`                                 |
| `--imgsz`      | 640                                                    | Positive inference image size. Export coordinates use source pixels         |
| `--conf`       | 0.10                                                   | Detector confidence cutoff in [0, 1]                                        |
| `--iou`        | 0.70                                                   | Detector non-maximum suppression IoU threshold in [0, 1]                    |
| `--output`     | `outputs/tracking`                                     | Parent directory for unique run folders                                     |
| `--show`       | Off                                                    | Display an OpenCV preview. Press Q or Esc to stop                           |
| `--max-frames` | Unlimited                                              | Positive frame limit. Reaching the known source length counts as completion |
| `-h`, `--help` | —                                                      | Show available options and exit                                             |

## Pipeline

```mermaid
flowchart LR
    A[Inspect source] --> B[Create session]
    B --> C[Read one frame]
    C --> D[YOLO11n and ByteTrack]
    D --> E[Normalize observations]
    E --> F[Update history and yield packet]
    F --> G[Draw and export]
    G -->|More frames| C
    G -->|End or stop| H[Close resources]
    H --> I[Finalize metadata and summarize]
```

Ultralytics provides YOLO detection and ByteTrack association. The team implemented sequence inspection, session management, the packet format, bounded history, rendering, export, validation and the comparison workflow.

| Module                                                     | Responsibility                                                                         |
| ---------------------------------------------------------- | -------------------------------------------------------------------------------------- |
| [tracker.py](../ai/tracker/tracker.py)                     | CLI, session lifecycle, model invocation, packet generator and run control             |
| [tracking_utils.py](../ai/tracker/tracking_utils.py)       | Input ordering, settings, normalization, trajectory history, metadata and output files |
| [visualization.py](../ai/tracker/visualization.py)         | Boxes, ID labels, confidence, trails and frame statistics                              |
| [evaluation.py](../ai/tracker/evaluation.py)               | CSV consistency, summary generation and read-only export checks                        |
| [compare_profiles.py](../ai/tracker/compare_profiles.py)   | Paired validation runs and candidate matching                                          |
| [render_comparison.py](../ai/tracker/render_comparison.py) | Reproduction of the two selected validation case studies                               |

### Detection, association and display

One session owns one model and its history for one source. Each frame makes one `model.track(..., persist=True)` call. ByteTrack first associates confident detections and can use weaker detections to maintain existing tracks. A longer retention window gives lost tracks more time to reconnect and can also associate different vehicles incorrectly.

### Selecting a detector version in the web app

Before starting a live run, choose `YOLO11n V0` or `YOLO11n V1` in the Tracking details panel. The selection is sent as `model_id` in `POST /api/runs` and is fixed for the whole run. The selector locks as soon as the run starts, including while playback is paused. `GET /api/models` reports each version and whether its checkpoint is available. V0 uses `ai/model/runs/detect/yolo11_detector/weights/best.pt`. V1 defaults to `ai/model/runs/detect/yolo11_detector_v1/weights/best.pt`; set `YOLO_V1_WEIGHTS` before starting the API to use another checkpoint path. The backend rejects a run if the selected checkpoint is missing.

Both V0 and V1 checkpoints are present in the current checkout. The V1 SHA-256 digest matches `documentation/detector_v1/model.sha256`. Saved demo replays display recorded frames and do not rerun predictions.

| Tracker option      |   V0 |   V1 | Role                                                         |
| ------------------- | ---: | ---: | ------------------------------------------------------------ |
| `track_high_thresh` | 0.25 | 0.25 | First association stage                                      |
| `track_low_thresh`  | 0.10 | 0.10 | Lower cutoff for weaker detections                           |
| `new_track_thresh`  | 0.25 | 0.25 | Threshold for starting tracks                                |
| `track_buffer`      |   30 |   60 | Lost-track retention in frames for the tested implementation |
| `match_thresh`      | 0.80 | 0.80 | Association cost threshold, distinct from detector NMS IoU   |
| `fuse_score`        | true | true | Incorporate confidence into matching cost                    |

The displayed trail uses a separate history of `(frame_index, center_x, center_y)` points. By default it keeps 30 points per ID and expires entries after 60 frames without an update. Changing the trail length has no effect on ByteTrack association. The renderer draws on a copy and rounds coordinates for display. The CSV preserves floating-point coordinates.

## Export reference

A run is stored at `<output>/<source_id>_YYYYMMDD_HHMMSS/`. Concurrent name collisions receive a numeric suffix. The folder name is the `run_id`. Always open the directory printed by your run.

| File                | Contents                                                               |
| ------------------- | ---------------------------------------------------------------------- |
| `annotated.mp4`     | OpenCV `mp4v` video at source resolution and FPS, with overlays        |
| `frames.csv`        | One row per exported frame, including frames with no tracks            |
| `tracks.csv`        | One row per observation with an assigned ID                            |
| `run_metadata.json` | Initial configuration, source and environment, updated at finalization |
| `summary.json`      | Diagnostic totals derived from the CSVs and metadata                   |

### Frame numbering and time

The local index starts at 1. The source index is the original filename number for an image sequence and is empty in video CSVs. Clip time is `(frame_index - 1) / fps` in seconds. It describes playback time, independent of processing speed.

| Local frame | Source image number | Clip time at 25 FPS |
| ----------: | ------------------: | ------------------: |
|           1 |                 120 |              0.00 s |
|           2 |                 121 |              0.04 s |
|           3 |                 122 |              0.08 s |

### CSV fields

Both CSVs begin with `source_id,frame_index,source_frame_index,timestamp_s`. Within one run join them on `source_id` and `frame_index`. Keep the run ID in the key when combining runs. A track ID can recur in different runs.

| File         | Additional columns       | Interpretation                                                                |
| ------------ | ------------------------ | ----------------------------------------------------------------------------- |
| `frames.csv` | `tracked_count`          | Number of observations with an ID, equal to the number of matching track rows |
|              | `processing_ms`          | Time to fetch, track and annotate the frame, excluding export and preview     |
| `tracks.csv` | `track_id`               | Positive integer unique within that frame                                     |
|              | `class_id`, `confidence` | Class index and score in [0, 1]                                               |
|              | `x1`, `y1`, `x2`, `y2`   | Top-left and bottom-right coordinates in original image pixels                |

The origin is the top-left corner. X increases rightward and Y downward. Empty frames have a frame row with zero tracked objects. To reconstruct playback, iterate over `frames.csv` and attach matching track rows. Reading only `tracks.csv` drops empty frames.

### JSON fields

In `run_metadata.json`, `source` records ID, kind, path, resolution, FPS and total frames. `model` and `tracker` record file paths and SHA-256 hashes. The tracker also stores the parsed parameters. `settings` and `options` capture detector, device, output, preview and limit choices. `environment` records runtime versions and available devices. `execution` records start, finish, elapsed seconds, processed frames and timing scope. Check `run_id`, `status`, `partial` and `error` before using a run.

| Summary fields                                                                 | Interpretation                                    |
| ------------------------------------------------------------------------------ | ------------------------------------------------- |
| `source_id`, `status`, `partial`                                               | Source and final state                            |
| `processed_frames`, `tracked_observations`                                     | Frame and track row counts                        |
| `distinct_track_ids`, `track_ids`                                              | Number and sorted list of IDs within this run     |
| `frames_without_tracks`, `frames_without_tracks_ratio`                         | Count and fraction of frames without assigned IDs |
| `max_simultaneous_tracks`, `average_tracks_per_frame`                          | Peak and mean assigned tracks per frame           |
| `timed_frames`, `average_processing_ms`, `total_processing_ms`, `timing_scope` | Per-frame measurements and their scope            |

A missing average or ratio can be `null`. The CLI elapsed time starts after input inspection and includes model setup, export and cleanup. It excludes final summary generation. Frame measurements include inference and drawing but exclude model loading, file writes and preview. Neither measure is the source FPS.

## Verification

A normal full run should have all five files, `status=completed`, `partial=false`, no error and matching counts across metadata, CSV, summary and decoded video. Replace the quoted path with the actual output folder.

```sh
python -c "import sys; from ai.tracker.evaluation import validate_tracking_outputs; print(validate_tracking_outputs(sys.argv[1]))" "outputs/tracking/REPLACE_WITH_RUN_ID"
```

The validator checks required files and fields, frame order, timestamps, source indices, classes, confidence, box bounds, duplicate IDs, per-frame counts and derived summary values. It decodes the MP4 to check resolution, FPS and frame count. It does not rewrite the summary. On success it returns `valid`, `source_id`, `frames_checked`, `tracks_checked` and `video_frames`. A structurally valid partial export can also pass. Check the status separately.

For a visual check, compare the first, middle and final frame with the original images and CSV boxes. MP4 compression and rendering can alter pixel values. For test commands see [Tracking tests](../ai/tests/TRACKING_TESTS.md).

### Run states and exit codes

| Outcome                                         | Status         | CLI exit | What to expect                                  |
| ----------------------------------------------- | -------------- | -------: | ----------------------------------------------- |
| Initialized                                     | `running`      |        — | Metadata exists while processing continues      |
| Normal end                                      | `completed`    |        0 | Full result, including frames with zero tracks  |
| Preview quit or early frame limit               | `stopped`      |        0 | Partial result                                  |
| Ctrl+C during processing                        | `stopped`      |      130 | Cleanup and finalization attempted              |
| Processing or cleanup exception                 | `failed`       |        1 | Error details and any successfully saved frames |
| Invalid CLI syntax                              | No run         |        2 | Argument parser prints usage                    |
| Invalid input or settings before initialization | Usually no run |        1 | Read the error on standard error                |

A model load failure can leave metadata without video or CSV files. A zero-frame run may have no playable video. A summary failure can return 1 after final metadata has already been written. Inspect both the exit code and files. An interrupted process that could not finalize may leave `running` metadata.

## Python integration

Use the public session functions when another application owns the processing loop. This example prints small JSON messages and releases resources even if the consumer stops early. It runs inference without creating export files.

```python
import json
from contextlib import closing
from threading import Event

from ai.tracker.tracker import (
    close_tracking_session,
    create_tracking_session,
    iter_tracking_frames,
)
from ai.tracker.tracking_utils import inspect_source

source = inspect_source("ai/dataset/images/val/MVI_20062_img00001.jpg", expected_fps=25)
stop = Event()
session = create_tracking_session({"device": "cpu"})
try:
    packets = iter_tracking_frames(session, source, stop_requested=stop.is_set)
    with closing(packets):
        for packet in packets:
            event = {key: packet[key] for key in (
                "source_id", "frame_index", "source_frame_index",
                "timestamp_s", "tracked_count", "observations",
            )}
            print(json.dumps(event, allow_nan=False))
            if packet["frame_index"] == 3:
                break
finally:
    close_tracking_session(session)
```

A packet is a Python dictionary. In addition to the fields above it contains `frame_bgr`, a NumPy uint8 array shaped `(height, width, 3)` in BGR order. Each observation contains `track_id`, `class_id`, `class_name`, `confidence` and `bbox_xyxy`. The box is a list of four floats in the same order as the CSV coordinates. An unassigned ID becomes JSON `null`. Such detections may appear in live packets and the annotated image but are omitted from the tracks CSV. The CLI adds `processing_ms` after annotation.

### Backend handoff

The following is the planned service contract. The tracking package itself does not provide an HTTP server or a WebSocket endpoint.

1. Resolve a catalog ID to an approved source. Run the synchronous tracker in a worker. Allocate a fresh session, run directory and stop event for each live selection. Use the directory name as the run ID.
2. Start timing before retrieving a packet. Render and persist it with the existing visualization and output helpers. Stop the frame timer after drawing, before writing or sending. Keep raw image arrays out of message queues.
3. Add `type=frame`, `run_id` and `image_url` to the JSON fields in the example. The browser requests the raw JPEG separately using the local 1-based frame index, then draws boxes scaled from source pixels. Scale for any display padding as well.
4. On a switch, set the event. The generator checks it between frames and simply ends. A running inference may finish first. Wait for cleanup before releasing the active run. Distinguish normal completion, early stop and failure using the frame count, stop reason and exception.
5. Close the generator, output bundle and session even on errors. Finalize metadata and generate the summary before publishing a successful end event. Use a new API ID for replay and leave the original export unchanged.

For example, a clip starting at source image 120 could produce this empty second-frame event.

```json
{
  "type": "frame",
  "run_id": "demo_1",
  "source_id": "MVI_20062",
  "frame_index": 2,
  "source_frame_index": 121,
  "timestamp_s": 0.04,
  "image_url": "/api/videos/MVI_20062/frames/2",
  "tracked_count": 0,
  "observations": []
}
```

### Acceptance check before connecting a client

Use a short validation clip and a second clip from another sequence. In one process, inspect the first, middle and last packet of the first clip. Match each source image and observation to its exported rows and annotated frame. Switch to the second clip and verify its history starts empty. Supply a corrupt file, then process another valid clip without restarting. An input error before session creation must leave the previous exports untouched.

Request cancellation after four frames of a twelve-frame clip. Expect a partial run with four rows in the frame table if the worker has not started the next frame. Repeat after the last frame. The service should report completion when the known frame count has already been written. Check that the client receives exactly one final event per accepted run.

## Experiments

[V0](../ai/tracker/bytetrack.yaml) is the baseline. [V1](../ai/tracker/bytetrack_tuned.yaml) is the 60-frame candidate. To run V1 on the same source as the complete CPU example, use a different output root.

```sh
python -m ai.tracker.tracker --source ai/dataset/images/val/MVI_20062_img00001.jpg --fps 25 --device cpu --tracker ai/tracker/bytetrack_tuned.yaml --output outputs/tracking_v1
```

Match the source range, weights, detector settings, device, environment and preview mode across runs. Keep the profiles fixed for final testing. Distinct IDs and observation counts describe tracker behavior. Measuring IDF1, HOTA or identity switches requires reference identities aligned to the same frames.

The [combined report](validation_report.md) covers ten validation sequences, including [S41](validation_media/S41.png) and [S01](validation_media/S01.png). Its reproduction commands use specific local exports and the saved candidate table. The comparison tool expects exactly one matching run per sequence in each input root. Isolate extra trials in separate output directories. The [independent review](tracking_independent_review.md) includes the CUDA check and examples of possible incorrect reassociation.

## Troubleshooting

| Symptom                                       | Check                                                                                                                          |
| --------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------ |
| Import or relative import error               | Run the module with `python -m ai.tracker.tracker` from the repository root. Verify the active interpreter.                    |
| Missing or empty weights                      | Place the trained file at the default path or specify `--weights`. A fresh clone excludes it.                                  |
| Missing, duplicate or malformed image numbers | Inspect the entire matching sequence. Isolate a contiguous range and preserve the source numbering.                            |
| Long delay before the first frame             | The reader checks all matching images before starting the model, even with a short limit.                                      |
| Cannot open video or FPS mismatch             | Check decoding, reported FPS and file integrity. Omit `--fps` for video unless checking a known rate.                          |
| Cannot open video writer                      | Check even dimensions, output permissions and OpenCV support for `mp4v`. Case-study rendering separately needs H.264 encoding. |
| GPU unavailable or display error              | Check the device probe. Try `--device cpu` and omit `--show` on a headless machine.                                            |
| Fresh IDs on nearly every frame               | Reuse one session for the entire clip and process frames in order. Create a fresh session at the next source.                  |
| Empty tracks CSV                              | A header-only file is valid if each exported frame has zero assigned IDs. Check frames, detector confidence and class mapping. |
| Missing summary or partial run                | Read the CLI error and metadata first. Validate only a finalized bundle with a readable video.                                 |
