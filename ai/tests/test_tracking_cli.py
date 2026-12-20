import json
from unittest.mock import Mock

import cv2
import numpy as np
import pytest

from tracker import tracker


@pytest.fixture
def cli(tmp_path, monkeypatch):
    weights = tmp_path / "test.pt"
    weights.write_bytes(b"mock")
    for i in (2, 1):
        path = tmp_path / f"MVI_12345_img{i:05d}.jpg"
        assert cv2.imwrite(str(path), np.zeros((240, 320, 3), dtype=np.uint8))
    model = Mock()
    model.track.return_value = [Mock(boxes=None)]
    monkeypatch.setattr(tracker, "YOLO", Mock(return_value=model))
    args = [
        "--source",
        str(path),
        "--weights",
        str(weights),
        "--fps",
        "25",
        "--device",
        "cpu",
        "--output",
        str(tmp_path / "out"),
    ]
    return args, model


@pytest.mark.parametrize(
    "mode,code,status,count",
    [
        ("normal", 0, "completed", 2),
        ("limit", 0, "stopped", 1),
        ("exact", 0, "completed", 2),
        ("preview", 0, "stopped", 1),
        ("interrupt", 130, "stopped", 0),
        ("inference", 1, "failed", 0),
        ("load", 1, "failed", 0),
    ],
)
def test_tracking_cli(cli, tmp_path, monkeypatch, mode, code, status, count):
    args, model = cli
    if mode in ("limit", "exact"):
        args.extend(["--max-frames", str(count)])
    if mode == "preview":
        args.append("--show")
        monkeypatch.setattr(cv2, "imshow", Mock())
        monkeypatch.setattr(cv2, "waitKey", Mock(return_value=ord("q")))
        monkeypatch.setattr(cv2, "destroyAllWindows", Mock())
    if mode == "interrupt":
        model.track.side_effect = KeyboardInterrupt
    if mode == "inference":
        model.track.side_effect = RuntimeError("inference failed")
    if mode == "load":
        tracker.YOLO.side_effect = RuntimeError("load failed")

    assert tracker.main(args) == code
    (run,) = (tmp_path / "out").iterdir()
    metadata = json.loads((run / "run_metadata.json").read_text())
    assert metadata["status"] == status
    assert metadata["partial"] == (status != "completed")
    assert metadata["execution"]["processed_frames"] == count
    if status == "failed":
        assert mode in metadata["error"]
    if mode == "preview":
        cv2.destroyAllWindows.assert_called_once()
    if mode != "load":
        summary = json.loads((run / "summary.json").read_text())
        assert summary["processed_frames"] == summary["timed_frames"] == count
        assert summary["status"] == status
    if code == 0:
        assert model.track.call_count == count
