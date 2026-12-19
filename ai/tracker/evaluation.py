import csv
import json
import math
from pathlib import Path

from .tracking_utils import FRAMES_HEADER, TRACKS_HEADER


def summarize_tracking_run(output_dir):

    output_dir = Path(output_dir)

    frames_path = output_dir / "frames.csv"
    tracks_path = output_dir / "tracks.csv"
    metadata_path = output_dir / "run_metadata.json"
    summary_path = output_dir / "summary.json"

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
            frame_count += 1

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
            track_id = int(row["track_id"])
            frame_index = int(row["frame_index"])

            if track_id <= 0:
                raise ValueError("Invalid track ID")

            if row["source_id"] != source_id:
                raise ValueError("Track source ID mismatch")

            if not 1 <= frame_index <= frame_count:
                raise ValueError("Track frame index out of range")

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
    if metadata_path.is_file():
        with metadata_path.open(encoding="utf-8") as file:
            metadata = json.load(file)

        status = metadata.get("status", "unknown")
        partial = metadata.get("partial")

        metadata_id = metadata.get("source", {}).get("source_id", metadata.get("source_id"))
        if source_id is None:
            source_id = metadata_id
        elif metadata_id is not None and metadata_id != source_id:
            raise ValueError("Metadata source ID mismatch")

        execution = metadata.get("execution", {})
        timing_scope = execution.get("timing_scope")
        if status == "completed":
            if partial is True or execution.get("processed_frames", frame_count) != frame_count:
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

    with summary_path.open("w", encoding="utf-8") as file:
        json.dump(
            summary,
            file,
            indent=4,
            ensure_ascii=False,
            allow_nan=False,
        )

    return summary
