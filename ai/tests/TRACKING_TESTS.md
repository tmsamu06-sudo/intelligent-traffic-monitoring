# Tracking tests

Run these commands from the repository root in the [tracking environment](../../documentation/tracking.md#setup). Install pytest with `python -m pip install pytest` if needed. The explicit `-o pythonpath=ai` makes the test imports work without a local pytest.ini.

## Quick checks

```sh
python -m pytest -o pythonpath=ai -q ai/tests
```

The real-model test skips unless `TRACKING_DEVICE` is set. The other tests use temporary fixtures, the checked-in configurations and published validation tables. They do not need the training dataset or checkpoint.

| Test file                                                  | Coverage                                                          |
| ---------------------------------------------------------- | ----------------------------------------------------------------- |
| [test_tracking_io.py](test_tracking_io.py)                 | Source reading, history and exports                               |
| [test_tracking_cli.py](test_tracking_cli.py)               | CLI completion, limits, preview stop, interruption and failures   |
| [test_run_metadata.py](test_run_metadata.py)               | Status transitions, partial results and finalization              |
| [test_tracking_validation.py](test_tracking_validation.py) | Read-only validation and deliberately corrupted exports           |
| [test_tracking_lifecycle.py](test_tracking_lifecycle.py)   | Persistent state, fresh sessions, empty frames and partial output |
| [test_compare_profiles.py](test_compare_profiles.py)       | Comparable configuration pairs and box matching                   |
| [test_validation_report.py](test_validation_report.py)     | Published totals and case classification                          |
| [test_tracking_real.py](test_tracking_real.py)             | End-to-end inference and decoded MP4 verification                 |

## Real YOLO11n and ByteTrack

Provide the trained file at `ai/model/runs/detect/yolo11_detector/weights/best.pt` and images `MVI_20062_img00001.jpg` through `MVI_20062_img00012.jpg` under `ai/dataset/images/val/`. The test copies these twelve images into a temporary folder, processes the whole clip, then validates the export. It checks the predictor device, completion status, both frame counts and at least one repeated ID on adjacent frames. Observation counts can vary by environment.

**CPU, Bash or Zsh**

```sh
TRACKING_DEVICE=cpu python -m pytest -o pythonpath=ai -q -s ai/tests/test_tracking_real.py
```

**NVIDIA, Bash or Zsh**

```sh
TRACKING_DEVICE=cuda python -m pytest -o pythonpath=ai -q -s ai/tests/test_tracking_real.py
```

**NVIDIA, Windows PowerShell**

```powershell
$previous = $env:TRACKING_DEVICE
try {
    $env:TRACKING_DEVICE = "cuda"
    python -m pytest -o pythonpath=ai -q -s ai/tests/test_tracking_real.py
} finally {
    $env:TRACKING_DEVICE = $previous
}
```

Use `cpu` in the same block for a Windows CPU run. The real test accepts only `cpu` and `cuda`. It fails if CUDA was requested but is unavailable. A skipped test provides no evidence of GPU execution.

## Handoff checklist

- Record the Git commit, Python environment, requested and observed devices, test counts and output of the real run.
- Compare the first, middle and last source images against the packet, CSV and decoded video. A clip starting at image 120 makes index errors visible.
- Run two sources, an invalid file and another valid source in one process. Verify that each new run starts without previous history and that earlier exports remain intact.
- Check an early stop and an exception after some frames have been written. Confirm that partial results cannot be mistaken for complete runs.
- Keep raw-media checks separate from the [published validation results](../../documentation/validation_report.md). For a recorded example, see the [independent review](../../documentation/tracking_independent_review.md).
