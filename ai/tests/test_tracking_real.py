import csv
import json
import os
import shutil

import pytest
import torch

from tracker import tracker
from tracker.evaluation import validate_tracking_outputs
from tracker.tracking_utils import PROJECT_ROOT


def test_real_tracking(tmp_path, monkeypatch):
    device = os.environ.get("TRACKING_DEVICE")
    if not device:
        pytest.skip("Set TRACKING_DEVICE=cpu or cuda to run real YOLO and ByteTrack")
    assert device in ("cuda", "cpu")
    if device == "cuda":
        assert torch.cuda.is_available() and torch.version.cuda, "NVIDIA CUDA required"

    dataset = PROJECT_ROOT / "ai/dataset/images/val"
    for i in range(1, 13):
        name = f"MVI_20062_img{i:05d}.jpg"
        shutil.copyfile(dataset / name, tmp_path / name)

    actual_devices = []
    track_frame = tracker.track_frame

    def observe_device(session, frame):
        result = track_frame(session, frame)
        actual_devices.append(session["model"].predictor.device.type)
        return result

    monkeypatch.setattr(tracker, "track_frame", observe_device)
    output = tmp_path / "out"
    args = [
        "--source",
        str(tmp_path / "MVI_20062_img00001.jpg"),
        "--fps",
        "25",
        "--device",
        device,
        "--output",
        str(output),
    ]
    assert tracker.main(args) == 0
    assert actual_devices == [device] * 12
    (run,) = output.iterdir()
    report = validate_tracking_outputs(run)
    assert report["frames_checked"] == report["video_frames"] == 12
    assert report["source_id"] == "MVI_20062"
    summary = json.loads((run / "summary.json").read_text(encoding="utf-8"))
    assert summary["status"] == "completed"
    with (run / "tracks.csv").open(newline="", encoding="utf-8") as file:
        observations = {
            (int(row["frame_index"]), int(row["track_id"]))
            for row in csv.DictReader(file)
        }
    assert any(
        (i + 1, tid) in observations for i, tid in observations
    ), "No ID persisted across adjacent frames"
    print(device, report)
