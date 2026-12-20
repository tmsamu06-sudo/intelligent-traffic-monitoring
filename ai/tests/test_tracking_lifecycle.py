import json
from unittest.mock import Mock

import cv2
import numpy as np
import pytest
import torch
from ultralytics.engine.results import Results

from tracker import tracker
from tracker.evaluation import validate_tracking_outputs


@pytest.fixture
def image_sequence(tmp_path):
    frame = np.zeros((240, 320, 3), dtype=np.uint8)
    for index in range(120, 123):
        path = tmp_path / f"MVI_99999_img{index:05d}.jpg"
        assert cv2.imwrite(str(path), frame)
    return tmp_path / "MVI_99999_img00120.jpg"


@pytest.fixture
def tracking_settings(tmp_path):
    weights = tmp_path / "mock.pt"
    weights.write_bytes(b"mock")
    return {
        "weights_path": weights,
        "output_dir": tmp_path / "out",
        "device": "cpu",
    }


@pytest.fixture
def predictions():
    return [(20, 0.95), (30, 0.94), (40, 0.96)]


@pytest.fixture
def mock_yolo(monkeypatch, predictions):
    def create_model(weights):
        model = Mock()
        model.names = {0: "car", 1: "bus", 2: "van", 3: "others"}
        responses = iter(predictions)

        def track(*, source, **kwargs):
            response = next(responses)
            if isinstance(response, BaseException):
                raise response
            if response is None:
                return [
                    Results(
                        source,
                        path="frame.jpg",
                        names=model.names,
                        boxes=torch.empty((0, 7)),
                    )
                ]
            x, confidence = response
            boxes = torch.tensor(
                [[x, 50, x + 60, 100, 7, confidence, 0]], dtype=torch.float32
            )
            return [Results(source, path="frame.jpg", names=model.names, boxes=boxes)]

        model.track.side_effect = track
        return model

    factory = Mock(side_effect=create_model)
    monkeypatch.setattr(tracker, "YOLO", factory)
    return factory


def test_multiple_frames(image_sequence, tracking_settings, mock_yolo):
    source = tracker.inspect_source(image_sequence, expected_fps=25)
    assert source["source_id"] == "MVI_99999"
    assert source["total_frames"] == 3
    session = tracker.create_tracking_session(tracking_settings)
    try:
        mock_yolo.assert_called_once_with(tracking_settings["weights_path"])
        frames = list(tracker.iter_source_frames(source))
        assert [original for _, original, _ in frames] == [120, 121, 122]
        for (_, _, frame), x, confidence in zip(
            frames, (20, 30, 40), (0.95, 0.94, 0.96), strict=True
        ):
            assert frame.shape == (240, 320, 3)
            result = tracker.track_frame(session, frame)
            assert result.boxes.id.tolist() == [7]
            assert result.boxes.cls.tolist() == [0]
            assert result.boxes.xyxy.tolist() == [[x, 50, x + 60, 100]]
            assert result.boxes.conf.item() == pytest.approx(confidence)
    finally:
        tracker.close_tracking_session(session)


def test_tracking_session_multiple_frames(
    image_sequence,
    tracking_settings,
    mock_yolo,
):
    source = tracker.inspect_source(image_sequence, expected_fps=25)
    session = tracker.create_tracking_session(tracking_settings)
    model = session["model"]
    packets = tracker.iter_tracking_frames(session, source)
    expected_history = [(1, 50, 75), (2, 60, 75), (3, 70, 75)]
    try:
        assert not session["closed"] and session["history"] == {}
        model.track.assert_not_called()
        for i, timestamp in enumerate((0.0, 0.04, 0.08), start=1):
            packet = next(packets)
            assert packet["source_id"] == "MVI_99999"
            assert packet["frame_index"] == i
            assert packet["source_frame_index"] == 119 + i
            assert packet["timestamp_s"] == pytest.approx(timestamp)
            assert packet["frame_bgr"].shape == (240, 320, 3)
            assert packet["tracked_count"] == 1
            (obs,) = packet["observations"]
            assert (obs["track_id"], obs["class_id"], obs["class_name"]) == (
                7,
                0,
                "car",
            )
            assert session["history"] == {7: expected_history[:i]}
            assert session["model"] is model and not session["closed"]
            assert model.track.call_count == i
            assert model.track.call_args.kwargs["persist"] is True
        with pytest.raises(StopIteration):
            next(packets)
        mock_yolo.assert_called_once()
    finally:
        packets.close()
        tracker.close_tracking_session(session)
    assert session["closed"] and session["history"] == {} and session["model"] is None
    with pytest.raises(RuntimeError, match="Session is closed"):
        tracker.track_frame(session, packet["frame_bgr"])


def run_export(source, settings, expected_code=0):
    output = settings["output_dir"]
    args = [
        "--source",
        str(source),
        "--fps",
        "25",
        "--device",
        settings["device"],
        "--weights",
        str(settings["weights_path"]),
        "--output",
        str(output),
    ]
    before = set(output.iterdir()) if output.exists() else set()
    assert tracker.main(args) == expected_code
    (run,) = set(output.iterdir()) - before
    report = validate_tracking_outputs(run)
    summary = json.loads((run / "summary.json").read_text(encoding="utf-8"))
    metadata = json.loads((run / "run_metadata.json").read_text(encoding="utf-8"))
    return report, summary, metadata


def test_two_videos(tracking_settings, mock_yolo, tmp_path, monkeypatch):
    sessions = []
    create = tracker.create_tracking_session

    def record_session(settings):
        session = create(settings)
        assert not session["history"]
        sessions.append((session, session["model"]))
        return session

    monkeypatch.setattr(tracker, "create_tracking_session", record_session)
    for name, count in [("first", 3), ("second", 2)]:
        path = tmp_path / f"{name}.mp4"
        writer = cv2.VideoWriter(
            str(path), cv2.VideoWriter_fourcc(*"mp4v"), 25, (320, 240)
        )
        try:
            assert writer.isOpened()
            for _ in range(count):
                writer.write(np.zeros((240, 320, 3), dtype=np.uint8))
        finally:
            writer.release()
        report, summary, metadata = run_export(path, tracking_settings)
        assert metadata["source"]["kind"] == "video"
        assert summary["status"] == "completed"
        assert report["source_id"] == name
        assert report["frames_checked"] == report["tracks_checked"] == count
        session, model = sessions[-1]
        assert session["closed"] and not session["history"]
        assert model.track.call_count == count
    assert mock_yolo.call_count == 2
    assert sessions[0][0] is not sessions[1][0]
    assert sessions[0][1] is not sessions[1][1]


def test_empty_sequence(image_sequence, tracking_settings, mock_yolo, predictions):
    predictions[:] = [None] * 3
    report, summary, _ = run_export(image_sequence, tracking_settings)
    assert summary["status"] == "completed"
    assert report["video_frames"] == summary["frames_without_tracks"] == 3
    assert report["tracks_checked"] == 0
    assert summary["track_ids"] == []


@pytest.mark.parametrize(
    "exception,code,status",
    [
        (KeyboardInterrupt(), 130, "stopped"),
        (RuntimeError("frame failure"), 1, "failed"),
    ],
)
def test_partial_export(
    image_sequence,
    tracking_settings,
    mock_yolo,
    predictions,
    monkeypatch,
    exception,
    code,
    status,
):
    predictions[1] = exception
    close_session = Mock(wraps=tracker.close_tracking_session)
    close_bundle = Mock(wraps=tracker.close_output_bundle)
    monkeypatch.setattr(tracker, "close_tracking_session", close_session)
    monkeypatch.setattr(tracker, "close_output_bundle", close_bundle)
    report, summary, metadata = run_export(image_sequence, tracking_settings, code)
    assert summary["status"] == status and summary["partial"] is True
    assert (
        report["frames_checked"]
        == report["tracks_checked"]
        == report["video_frames"]
        == 1
    )
    if status == "failed":
        assert "frame failure" in metadata["error"]
    else:
        assert metadata["error"] is None
    for close in (close_session, close_bundle):
        close.assert_called_once()
        assert close.call_args.args[0]["closed"] is True


def test_complete_export(image_sequence, tracking_settings, mock_yolo):
    report, summary, metadata = run_export(image_sequence, tracking_settings)
    assert metadata["status"] == "completed" and metadata["partial"] is False
    assert (
        report["frames_checked"]
        == report["tracks_checked"]
        == report["video_frames"]
        == 3
    )
    assert summary["track_ids"] == [7]
    assert summary["timed_frames"] == 3
    assert summary["frames_without_tracks"] == 0
