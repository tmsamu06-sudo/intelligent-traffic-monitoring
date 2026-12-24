# Intelligent Traffic Monitoring

Track cars, buses, vans and other vehicles in UA-DETRAC image sequences or video files. The Python module combines a custom YOLO11n detector with ByteTrack. It produces an annotated MP4, per-frame and per-track CSV files, run metadata and a diagnostic summary.

The web app lets you select detector V0 or V1 before a run. The selected checkpoint is fixed once processing starts. V1 is shown as unavailable until its checkpoint is installed; see the [tracking guide](documentation/tracking.md#selecting-a-detector-version-in-the-web-app).

**[Start with the tracking guide](documentation/tracking.md)** for installation, local model placement, command-line options and the Python interface. A fresh clone requires the trained weights and input media.

From the repository root, after setup, try a short CPU run.

```sh
python -m ai.tracker.tracker --source ai/dataset/images/val/MVI_20062_img00001.jpg --fps 25 --device cpu --max-frames 12
```

On the full sequence this creates a partial export under `outputs/tracking/`. Remove `--max-frames 12` to process every frame.

| Task                                 | Guide                                                                                                                              |
| ------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------------- |
| Understand the five output files     | [Export reference](documentation/tracking.md#export-reference)                                                                     |
| Consume tracked frames in Python     | [Python integration](documentation/tracking.md#python-integration)                                                                 |
| Review the tracking handoff          | [Acceptance record and integration contract](documentation/tracking_handoff.md)                                                    |
| Run automated tests on CPU or CUDA   | [Tracking tests](ai/tests/TRACKING_TESTS.md)                                                                                       |
| Compare the 30- and 60-frame buffers | [Validation report](documentation/validation_report.md) · [Independent verification](documentation/tracking_independent_review.md) |

## Example from the validation set

The white car at the left edge disappears from the tracking output for over 40 frames. The longer buffer reuses the previous ID when the box returns. Both profiles miss observations during the gap.

![V0 assigns a new ID and V1 recovers the previous ID in case S41](documentation/validation_media/S41.png)

[Watch both case studies](documentation/validation_media/comparison.mp4) · [Inspect the frame-level data](documentation/validation_media/frame_evidence.csv)

## Submission build

The local delivery includes both UA-DETRAC checkpoints, selected images and labels, and a production frontend. From its source directory, activate Python 3.10, install PyTorch 2.6.0 and torchvision 0.21.0 for your device, then install `backend/requirements.txt`. Set `TRACKING_DEVICE=cpu` or `0` and run `python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --workers 1`. Open http://127.0.0.1:8000/. When using the Git source, first run `npm ci && npm run build` in frontend and supply the dataset and detector V0 weight.

From the repository root, `python -m ai.model.test` compares the two trained checkpoints on the fixed image manifest. Each execution creates its own directory under `outputs/model_comparison/`. See [the audit record](documentation/final_audit_status.md) and [the paired measurements](documentation/final_evidence/summary.csv).
