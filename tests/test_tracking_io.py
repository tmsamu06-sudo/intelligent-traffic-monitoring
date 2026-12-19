import csv
import json

import cv2
import numpy as np
import pytest

from ai.tracker.tracking_utils import (
    inspect_source,
    iter_source_frames,
    update_track_history,
    open_output_bundle,
    append_frame_outputs,
    close_output_bundle,
    TRACKS_HEADER,
    FRAMES_HEADER,
)

from ai.tracker.evaluation import summarize_tracking_run


def create_image(folder, index, width=320, height=240):
    """Create a synthetic image sequence frame."""

    path = folder / f"MVI_12345_img{index:05d}.jpg"

    image = np.zeros(
        (height, width, 3),
        dtype=np.uint8
    )

    assert cv2.imwrite(str(path), image)

    return path


def create_packet(index, observations=None):
    """Create a synthetic tracking packet."""

    if observations is None:
        observations = []

    return {
        "source_id": "MVI_12345",
        "frame_index": index,
        "source_frame_index": index,
        "timestamp_s": (index - 1) / 25,
        "observations": observations,
        "tracked_count": sum(
            obs["track_id"] is not None
            for obs in observations
        ),
        "processing_ms": 10.0,
    }


@pytest.fixture
def source():
    return {
        "source_id": "MVI_12345",
        "width": 320,
        "height": 240,
        "fps": 25.0,
    }


@pytest.fixture
def frame():
    return np.zeros((240, 320, 3), dtype=np.uint8)

def test_missing_source(tmp_path):
    with pytest.raises(FileNotFoundError):
        inspect_source(tmp_path / "missing.mp4")


def test_empty_directory(tmp_path):
    with pytest.raises(ValueError):
        inspect_source(tmp_path)


def test_unsupported_format(tmp_path):
    path = tmp_path / "invalid.txt"
    path.write_text("invalid source")

    with pytest.raises(ValueError):
        inspect_source(path)


@pytest.mark.parametrize("fps", [None, 0, -25])
def test_invalid_image_fps(tmp_path, fps):
    first = create_image(tmp_path, 1)

    with pytest.raises(ValueError):
        inspect_source(first, expected_fps=fps)


def test_frame_order(tmp_path):
    for index in [3, 1, 5, 2, 4]:
        create_image(tmp_path, index)

    first = tmp_path / "MVI_12345_img00001.jpg"

    source = inspect_source(first, expected_fps=25)

    indices = [
        index for index, path in source["frame_files"]
    ]

    assert indices == [1, 2, 3, 4, 5]
    assert source["total_frames"] == 5


def test_missing_frame(tmp_path):
    first = create_image(tmp_path, 1)
    create_image(tmp_path, 3)

    with pytest.raises(ValueError):
        inspect_source(first, expected_fps=25)


def test_resolution_change(tmp_path):
    first = create_image(tmp_path, 1)
    create_image(tmp_path, 2, width=640, height=480)

    with pytest.raises(ValueError):
        source = inspect_source(first, expected_fps=25)
        list(iter_source_frames(source))


def test_valid_image_sequence(tmp_path):
    for index in range(1, 6):
        create_image(tmp_path, index)

    first = tmp_path / "MVI_12345_img00001.jpg"

    source = inspect_source(first, expected_fps=25)
    frames = list(iter_source_frames(source))

    assert len(frames) == 5
    assert source["width"] == 320
    assert source["height"] == 240
    assert source["fps"] == 25

    for index, original_index, image in frames:
        assert index == original_index
        assert image.shape == (240, 320, 3)

def test_history_ignores_missing_id():
    history = {}

    observations = [
        {
            "track_id": None,
            "bbox_xyxy": [10, 20, 50, 60],
        }
    ]

    update_track_history(history, observations, 1)

    assert history == {}


def test_history_limit():
    history = {}

    observations = [
        {
            "track_id": 1,
            "bbox_xyxy": [10, 20, 50, 60],
        }
    ]

    for index in range(1, 101):
        update_track_history(history, observations, index)

    assert len(history[1]) == 30
    assert history[1][0][0] == 71
    assert history[1][-1][0] == 100


def test_history_expiration():
    history = {}

    observations = [
        {
            "track_id": 1,
            "bbox_xyxy": [10, 20, 50, 60],
        }
    ]

    update_track_history(history, observations, 1)

    assert 1 in history

    for index in range(2, 62):
        update_track_history(history, [], index)

    assert 1 not in history

def test_empty_tracking_export(tmp_path, source, frame):
    bundle = open_output_bundle(tmp_path, source)

    try:
        for index in range(1, 41):
            packet = create_packet(index)
            append_frame_outputs(bundle, packet, frame)
    finally:
        close_output_bundle(bundle)

    with bundle["tracks_path"].open() as file:
        tracks = list(csv.reader(file))

    with bundle["frames_path"].open() as file:
        frames = list(csv.reader(file))

    assert tracks == [TRACKS_HEADER]
    assert frames[0] == FRAMES_HEADER
    assert len(frames) == 41

    summary = summarize_tracking_run(bundle["run_dir"])

    assert summary["processed_frames"] == 40
    assert summary["tracked_observations"] == 0
    assert summary["distinct_track_ids"] == 0
    assert summary["frames_without_tracks"] == 40
    assert summary["frames_without_tracks_ratio"] == 1.0


def test_untracked_observation_export(tmp_path, source, frame):
    bundle = open_output_bundle(tmp_path, source)

    observations = [
        {
            "track_id": None,
            "class_id": 0,
            "confidence": 0.75,
            "bbox_xyxy": [10, 20, 50, 60],
        }
    ]

    try:
        packet = create_packet(1, observations)
        append_frame_outputs(bundle, packet, frame)
    finally:
        close_output_bundle(bundle)

    assert bundle["frames_written"] == 1
    assert bundle["tracks_written"] == 0


def test_repeated_close(tmp_path, source):
    bundle = open_output_bundle(tmp_path, source)

    close_output_bundle(bundle)
    close_output_bundle(bundle)

    assert bundle["closed"]
    assert bundle["tracks_file"].closed
    assert bundle["frames_file"].closed
    assert not bundle["video_writer"].isOpened()


def test_unique_output_directories(tmp_path, source):
    first = open_output_bundle(tmp_path, source)
    close_output_bundle(first)

    second = open_output_bundle(tmp_path, source)
    close_output_bundle(second)

    assert first["run_dir"] != second["run_dir"]


def test_summary_reproducibility(tmp_path, source, frame):
    bundle = open_output_bundle(tmp_path, source)

    observations = [
        {
            "track_id": 1,
            "class_id": 0,
            "confidence": 0.85,
            "bbox_xyxy": [10, 20, 50, 60],
        }
    ]

    try:
        for index in range(1, 11):
            packet = create_packet(index, observations)
            append_frame_outputs(bundle, packet, frame)
    finally:
        close_output_bundle(bundle)

    first = summarize_tracking_run(bundle["run_dir"])
    second = summarize_tracking_run(bundle["run_dir"])

    assert first == second
    assert first["processed_frames"] == 10
    assert first["tracked_observations"] == 10
    assert first["distinct_track_ids"] == 1
    assert first["average_processing_ms"] == 10.0

    summary_path = bundle["run_dir"] / "summary.json"

    with summary_path.open() as file:
        saved = json.load(file)

    assert saved == first


def test_missing_export_files(tmp_path):
    with pytest.raises(FileNotFoundError):
        summarize_tracking_run(tmp_path)