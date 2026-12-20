import csv
import json
import math
from pathlib import Path

import cv2

from .tracking_utils import FRAMES_HEADER, TRACKS_HEADER, get_output_paths


def _read_json(path):
    with path.open(encoding="utf-8") as file:
        data = json.load(file)
    if not isinstance(data, dict):
        raise TypeError(f"{path.name} must contain a JSON object")
    return data


def _validate_required_keys(data, keys, name):
    if not isinstance(data, dict):
        raise TypeError(f"{name} must be a dictionary")
    missing = keys - data.keys()
    if missing:
        raise ValueError(f"Missing fields in {name}: {sorted(missing)}")


def _validate_row(row, name, line):
    if None in row or None in row.values():
        raise ValueError(f"{name} line {line}: incorrect number of columns")


def _compute_summary(paths, metadata, *, require_source_indices=False):
    frames_path = paths["frames_path"]
    tracks_path = paths["tracks_path"]
    source = metadata.get("source", {})
    fps = source.get("fps")
    frame_info = []
    previous_track_frame = 0
    for path in (frames_path, tracks_path):
        if not path.is_file():
            raise FileNotFoundError(f"Missing export file: {path}")

    frame_count = 0
    empty_frames = 0
    expected_counts = []
    max_tracked = 0
    processing_times = []
    source_id = None

    with frames_path.open(encoding="utf-8", newline="") as file:
        reader = csv.DictReader(file)

        if reader.fieldnames != FRAMES_HEADER:
            raise ValueError("Invalid frames.csv header")

        for row in reader:
            _validate_row(row, frames_path.name, reader.line_num)
            frame_count += 1
            timestamp = float(row["timestamp_s"])
            if (
                not math.isfinite(timestamp)
                or timestamp < 0
                or (
                    fps is not None
                    and not math.isclose(
                        timestamp, (frame_count - 1) / fps, abs_tol=1e-6
                    )
                )
            ):
                raise ValueError(
                    f"frames.csv: invalid timestamp at frame {frame_count}"
                )

            original = row["source_frame_index"]
            if source.get("kind") == "image_sequence" and (
                require_source_indices or original or (frame_info and frame_info[-1][0])
            ):
                if (
                    not original
                    or int(original) < 1
                    or (
                        frame_info
                        and (
                            not frame_info[-1][0]
                            or int(original) != int(frame_info[-1][0]) + 1
                        )
                    )
                ):
                    raise ValueError(
                        f"frames.csv: invalid source index at frame {frame_count}"
                    )
            elif source.get("kind") == "video" and original:
                raise ValueError(
                    f"frames.csv: unexpected video source index at frame {frame_count}"
                )
            frame_info.append((original, timestamp))

            if source_id is None:
                source_id = row["source_id"]

            if row["source_id"] != source_id:
                raise ValueError("Inconsistent source ID")

            if int(row["frame_index"]) != frame_count:
                raise ValueError("Invalid frame sequence")

            tracked_count = int(row["tracked_count"])

            if tracked_count < 0:
                raise ValueError("Negative tracked count")

            expected_counts.append(tracked_count)
            max_tracked = max(max_tracked, tracked_count)

            if tracked_count == 0:
                empty_frames += 1

            if row["processing_ms"]:
                processing_ms = float(row["processing_ms"])

                if not math.isfinite(processing_ms) or processing_ms < 0:
                    raise ValueError("Invalid processing time")

                processing_times.append(processing_ms)

    track_count = 0
    track_ids = set()
    frame_ids = {}

    with tracks_path.open(encoding="utf-8", newline="") as file:
        reader = csv.DictReader(file)

        if reader.fieldnames != TRACKS_HEADER:
            raise ValueError("Invalid tracks.csv header")

        for row in reader:
            _validate_row(row, tracks_path.name, reader.line_num)
            track_id = int(row["track_id"])
            frame_index = int(row["frame_index"])

            if track_id <= 0:
                raise ValueError("Invalid track ID")

            if row["source_id"] != source_id:
                raise ValueError("Track source ID mismatch")

            if not 1 <= frame_index <= frame_count:
                raise ValueError("Track frame index out of range")

            where = f"tracks.csv frame {frame_index}, ID {track_id}"
            if frame_index < previous_track_frame:
                raise ValueError(f"{where}: frames out of order")
            previous_track_frame = frame_index

            original, timestamp = frame_info[frame_index - 1]
            if original != row["source_frame_index"] or not math.isclose(
                float(row["timestamp_s"]), timestamp, abs_tol=1e-6
            ):
                raise ValueError(f"{where}: frame reference mismatch")
            # UA-DETRAC: car, bus, van, others.
            if int(row["class_id"]) not in range(4):
                raise ValueError(f"{where}: invalid class_id")
            if not 0 <= float(row["confidence"]) <= 1:
                raise ValueError(f"{where}: invalid confidence")

            coords = [float(row[k]) for k in ("x1", "y1", "x2", "y2")]
            x1, y1, x2, y2 = coords
            if not all(map(math.isfinite, coords)) or not (
                0 <= x1 < x2 <= source.get("width", math.inf)
                and 0 <= y1 < y2 <= source.get("height", math.inf)
            ):
                raise ValueError(f"{where}: invalid bounding box")

            ids = frame_ids.setdefault(frame_index, set())
            if track_id in ids:
                raise ValueError(f"Duplicate track ID in frame {frame_index}")
            ids.add(track_id)
            track_ids.add(track_id)
            track_count += 1

    for index, expected in enumerate(expected_counts, start=1):
        if len(frame_ids.get(index, ())) != expected:
            raise ValueError(f"Track observation count mismatch in frame {index}")

    if frame_count:
        empty_ratio = empty_frames / frame_count
        average_tracked = track_count / frame_count
    else:
        empty_ratio = None
        average_tracked = None

    if processing_times:
        average_ms = sum(processing_times) / len(processing_times)
        total_ms = sum(processing_times)
    else:
        average_ms = None
        total_ms = None

    status = "unknown"
    partial = None

    timing_scope = None
    if metadata:
        status = metadata.get("status", "unknown")
        partial = metadata.get("partial")

        metadata_id = metadata.get("source", {}).get(
            "source_id", metadata.get("source_id")
        )
        if source_id is None:
            source_id = metadata_id
        elif metadata_id is not None and metadata_id != source_id:
            raise ValueError("Metadata source ID mismatch")

        execution = metadata.get("execution", {})
        timing_scope = execution.get("timing_scope")
        if status == "completed":
            if (
                partial is True
                or execution.get("processed_frames", frame_count) != frame_count
            ):
                raise ValueError("Completed run does not match the export")

    summary = {
        "source_id": source_id,
        "status": status,
        "partial": partial,
        "processed_frames": frame_count,
        "tracked_observations": track_count,
        "distinct_track_ids": len(track_ids),
        "track_ids": sorted(track_ids),
        "frames_without_tracks": empty_frames,
        "frames_without_tracks_ratio": empty_ratio,
        "max_simultaneous_tracks": max_tracked,
        "average_tracks_per_frame": average_tracked,
        "timed_frames": len(processing_times),
        "average_processing_ms": average_ms,
        "total_processing_ms": total_ms,
        "timing_scope": timing_scope,
    }

    return summary


def summarize_tracking_run(output_dir):
    paths = get_output_paths(output_dir)
    path = paths["metadata_path"]
    metadata = _read_json(path) if path.is_file() else {}
    summary = _compute_summary(paths, metadata)

    with paths["summary_path"].open("w", encoding="utf-8") as file:
        json.dump(summary, file, indent=4, ensure_ascii=False, allow_nan=False)

    return summary


def _validate_metadata(metadata):
    _validate_required_keys(
        metadata, {"source", "execution", "status", "partial"}, "run_metadata.json"
    )

    source = metadata["source"]
    execution = metadata["execution"]

    _validate_required_keys(
        source,
        {"source_id", "kind", "width", "height", "fps", "total_frames"},
        "metadata.source",
    )
    _validate_required_keys(execution, {"processed_frames"}, "metadata.execution")

    if not isinstance(source["source_id"], str) or not source["source_id"].strip():
        raise ValueError("Invalid source ID")
    if source["kind"] not in ("video", "image_sequence"):
        raise ValueError("Invalid source kind")

    fps = source["fps"]
    if type(fps) not in (float, int) or not math.isfinite(fps) or fps <= 0:
        raise ValueError("Invalid source FPS")

    for key in ("width", "height"):
        if type(source[key]) is not int or source[key] <= 0:
            raise ValueError(f"Invalid {key}")

    status = metadata["status"]
    if status not in ("completed", "stopped", "failed"):
        raise ValueError("Expected a finalized run")

    if metadata["partial"] is not (status != "completed"):
        raise ValueError("Invalid partial flag for run status")

    count = execution["processed_frames"]
    total = source["total_frames"]
    if type(count) is not int or count < 0 or type(total) is not int:
        raise ValueError("Invalid frame count")
    if source["kind"] == "image_sequence" and count > total:
        raise ValueError("More frames exported than available")
    if status == "completed" and (not count or (total > 0 and count != total)):
        raise ValueError("Completed run has an inconsistent frame count")


def _validate_video(path, source, expected_count):
    capture = cv2.VideoCapture(str(path))
    try:
        if not capture.isOpened():
            raise ValueError(f"Cannot open video: {path}")
        if not math.isclose(capture.get(cv2.CAP_PROP_FPS), source["fps"], abs_tol=0.01):
            raise ValueError("Video FPS mismatch")

        count = 0

        while True:
            success, frame = capture.read()

            if not success:
                break

            count += 1

            if frame is None or frame.shape[:2] != (source["height"], source["width"]):
                raise ValueError(f"Video resolution mismatch at frame {count}")

        if count != expected_count:
            raise ValueError(f"Expected {expected_count} video frames, decoded {count}")

        return count
    finally:
        capture.release()


def validate_tracking_outputs(output_dir):
    output_dir = Path(output_dir)

    if not output_dir.exists():
        raise FileNotFoundError(output_dir)
    if not output_dir.is_dir():
        raise NotADirectoryError(output_dir)

    paths = get_output_paths(output_dir)
    for path in paths.values():
        if not path.is_file():
            raise FileNotFoundError(f"Missing export file: {path}")
        if path.stat().st_size == 0:
            raise ValueError(f"Empty export file: {path}")

    metadata = _read_json(paths["metadata_path"])
    summary = _read_json(paths["summary_path"])

    _validate_metadata(metadata)

    expected = _compute_summary(paths, metadata, require_source_indices=True)
    count = expected["processed_frames"]
    if count != metadata["execution"]["processed_frames"]:
        raise ValueError("Metadata and CSV frame counts differ")

    _validate_required_keys(summary, expected.keys(), "summary.json")

    for key, value in expected.items():
        actual = summary[key]
        if (
            type(actual) is not type(value)
            or actual != value
            or (key == "track_ids" and any(type(item) is not int for item in actual))
        ):
            raise ValueError(f"summary.json mismatch: {key}")

    video_count = _validate_video(paths["video_path"], metadata["source"], count)

    return {
        "valid": True,
        "source_id": expected["source_id"],
        "frames_checked": count,
        "tracks_checked": expected["tracked_observations"],
        "video_frames": video_count,
    }
