import json
from copy import deepcopy
from datetime import datetime

import numpy as np
import pytest

from tracker.evaluation import summarize_tracking_run
from tracker.tracking_utils import (
    append_frame_outputs,
    build_run_metadata,
    close_output_bundle,
    create_run_directory,
    finalize_run_metadata,
    open_output_bundle,
    validate_settings,
    write_run_metadata,
)


@pytest.fixture
def metadata(tmp_path):
    weights = tmp_path / "test.pt"
    weights.write_bytes(b"test weights")
    settings = validate_settings({"weights_path": weights, "output_dir": tmp_path})
    source = dict(
        source_id="demo",
        kind="image_sequence",
        path="demo_img00001.jpg",
        width=320,
        height=240,
        fps=25,
        total_frames=2,
    )
    return build_run_metadata(create_run_directory(tmp_path, "demo"), source, settings)


@pytest.mark.parametrize(
    "status,count,error",
    [
        ("completed", 2, None),
        ("stopped", 1, None),
        ("failed", 0, "Model load failed"),
    ],
)
def test_finalize_export(metadata, tmp_path, status, count, error):
    original = deepcopy(metadata)
    run_dir = tmp_path / metadata["run_id"]
    path = write_run_metadata(run_dir, metadata)
    bundle = open_output_bundle(run_dir, metadata["source"])
    try:
        for i in range(count):
            packet = dict(
                source_id="demo",
                frame_index=i + 1,
                timestamp_s=i / 25,
                observations=[],
                tracked_count=0,
            )
            append_frame_outputs(
                bundle, packet, np.zeros((240, 320, 3), dtype=np.uint8)
            )
    finally:
        close_output_bundle(bundle)

    args = dict(
        status=status,
        processed_frames=bundle["frames_written"],
        elapsed_seconds=1.25,
        error=error,
    )
    assert finalize_run_metadata(metadata, **args) is metadata
    assert metadata["error"] == error
    execution = metadata["execution"]
    assert execution["started_at"] == original["execution"]["started_at"]
    assert datetime.fromisoformat(execution["finished_at"]).utcoffset() is not None
    assert execution["elapsed_seconds"] == 1.25
    assert execution["processed_frames"] == count
    for key in ("model", "tracker", "source", "settings", "options", "environment"):
        assert original[key] == metadata[key]

    write_run_metadata(run_dir, metadata)
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert saved == metadata
    summary = summarize_tracking_run(run_dir)
    assert summary["status"] == status
    assert summary["partial"] is (status != "completed")
    assert summary["processed_frames"] == count
    with pytest.raises(RuntimeError):
        finalize_run_metadata(metadata, **args)
    assert metadata == saved


@pytest.mark.parametrize(
    "changes",
    [
        {"status": "running"},
        {"status": "unknown"},
        {"processed_frames": -1},
        {"processed_frames": True},
        {"processed_frames": 1.5},
        {"processed_frames": 3},
        {"status": "completed", "processed_frames": 1},
        {"elapsed_seconds": -1},
        {"elapsed_seconds": float("nan")},
        {"elapsed_seconds": float("inf")},
        {"elapsed_seconds": False},
        {"elapsed_seconds": "1"},
        {"status": "failed"},
        {"status": "failed", "error": "  "},
        {"status": "failed", "error": 3},
        {"error": "unexpected"},
        {"status": "completed", "error": "unexpected"},
    ],
)
def test_invalid_finalization_keeps_snapshot(metadata, changes):
    original = deepcopy(metadata)
    args = dict(status="stopped", processed_frames=2, elapsed_seconds=1)
    with pytest.raises(ValueError):
        finalize_run_metadata(metadata, **(args | changes))
    assert metadata == original


def test_unknown_video_length(metadata):
    metadata["source"].update(kind="video", total_frames=0)
    with pytest.raises(ValueError):
        finalize_run_metadata(
            metadata, status="completed", processed_frames=0, elapsed_seconds=0
        )
    finalize_run_metadata(
        metadata, status="completed", processed_frames=5, elapsed_seconds=2
    )
    assert metadata["partial"] is False
