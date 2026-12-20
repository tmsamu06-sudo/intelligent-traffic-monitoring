import csv
import json

import numpy as np
import pytest

from tracker.evaluation import summarize_tracking_run, validate_tracking_outputs
from tracker.tracking_utils import (
    append_frame_outputs,
    close_output_bundle,
    open_output_bundle,
    write_run_metadata,
)


@pytest.fixture
def export(tmp_path):
    source = dict(
        source_id="demo",
        kind="image_sequence",
        width=320,
        height=240,
        fps=25.0,
        total_frames=2,
    )
    bundle = open_output_bundle(tmp_path, source)
    try:
        frame = np.zeros((240, 320, 3), dtype=np.uint8)
        observation = dict(
            track_id=1, class_id=0, bbox_xyxy=[1, 2, 20, 30], confidence=0.9
        )
        for i in (1, 2):
            observations = [observation] if i == 1 else []
            packet = dict(
                source_id="demo",
                frame_index=i,
                source_frame_index=119 + i,
                timestamp_s=(i - 1) / 25,
                observations=observations,
                tracked_count=len(observations),
                processing_ms=10.0,
            )
            append_frame_outputs(bundle, packet, frame)
    finally:
        close_output_bundle(bundle)
    write_run_metadata(
        tmp_path,
        dict(
            status="completed",
            partial=False,
            source=source,
            execution={"processed_frames": 2},
        ),
    )
    summarize_tracking_run(tmp_path)
    return tmp_path


def test_validation_is_read_only(export):
    before = {p: p.read_bytes() for p in export.iterdir()}
    assert validate_tracking_outputs(export) == dict(
        valid=True, source_id="demo", frames_checked=2, tracks_checked=1, video_frames=2
    )
    assert before == {p: p.read_bytes() for p in export.iterdir()}


@pytest.mark.parametrize(
    "filename,key,value",
    [
        ("run_metadata.json", "source.fps", 0),
        ("run_metadata.json", "source.fps", True),
        ("run_metadata.json", "source.width", 640),
        ("run_metadata.json", "execution.processed_frames", None),
        ("run_metadata.json", "partial", 0),
        ("summary.json", "track_ids", [True]),
        ("summary.json", "tracked_observations", None),
        ("summary.json", "average_processing_ms", 11.0),
    ],
)
def test_invalid_json_fields(export, filename, key, value):
    path = export / filename
    data = json.loads(path.read_text())
    target = data
    *parents, field = key.split(".")
    for parent in parents:
        target = target[parent]
    if value is None:
        del target[field]
    else:
        target[field] = value
    path.write_text(json.dumps(data))
    before = path.read_bytes()
    with pytest.raises(ValueError):
        validate_tracking_outputs(export)
    assert path.read_bytes() == before


@pytest.mark.parametrize(
    "filename,key,value",
    [
        ("frames.csv", "frame_index", "2"),
        ("frames.csv", "timestamp_s", "0.04"),
        ("frames.csv", "source_frame_index", ""),
        ("frames.csv", "source_frame_index", "118"),
        ("frames.csv", "tracked_count", "2"),
        ("tracks.csv", "source_frame_index", "121"),
        ("tracks.csv", "class_id", "4"),
        ("tracks.csv", "x2", "321"),
        ("tracks.csv", "x2", "1"),
        ("tracks.csv", "y2", "2"),
        ("tracks.csv", "confidence", "nan"),
    ],
)
def test_invalid_csv_fields(export, filename, key, value):
    path = export / filename
    with path.open(newline="") as file:
        rows = list(csv.reader(file))
    rows[1][rows[0].index(key)] = value
    with path.open("w", newline="") as file:
        csv.writer(file).writerows(rows)
    with pytest.raises(ValueError):
        validate_tracking_outputs(export)


def test_unreadable_video(export):
    (export / "annotated.mp4").write_bytes(b"broken")
    with pytest.raises(ValueError, match="Cannot open video"):
        validate_tracking_outputs(export)


def test_duplicate_track_in_one_frame(export):
    path = export / "tracks.csv"
    with path.open(newline="") as file:
        rows = list(csv.reader(file))
    with path.open("a", newline="") as file:
        csv.writer(file).writerow(rows[1])
    with pytest.raises(ValueError, match="Duplicate track ID"):
        validate_tracking_outputs(export)
