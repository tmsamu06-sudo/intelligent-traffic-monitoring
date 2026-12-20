import csv
import hashlib
import json
import math
import platform
import warnings
from contextlib import ExitStack, suppress
from datetime import datetime
from pathlib import Path
from tempfile import NamedTemporaryFile

import cv2
import torch
import ultralytics
import yaml


def inspect_source(source_path, expected_fps=None):
    source_path = Path(source_path)

    if not source_path.exists():
        raise FileNotFoundError(f"Source does not exist: {source_path}")

    if not source_path.is_file():
        raise ValueError("Source must be a file")

    suffix = source_path.suffix.lower()

    if suffix in [".mp4", ".avi", ".mov", ".mkv"]:
        return inspect_video(source_path, expected_fps)

    elif suffix in [".jpg", ".jpeg", ".png"]:
        return inspect_image_sequence(source_path, expected_fps)

    else:
        raise ValueError(f"Unsupported format: {suffix}")


def inspect_image_sequence(source_path, expected_fps):
    if expected_fps is None or not math.isfinite(expected_fps) or expected_fps <= 0:
        raise ValueError("Image sequences require a valid source FPS")

    source_id = source_path.stem.split("_img")[0]

    files = list(source_path.parent.glob(f"{source_id}_img*{source_path.suffix}"))

    if not files:
        raise ValueError("No sequence frames found")

    frame_files = []

    for file in files:
        frame_number = int(file.stem.split("_img")[1])
        frame_files.append((frame_number, file))

    frame_files.sort(key=lambda item: item[0])

    frame_numbers = [number for number, file in frame_files]

    if any(b != a + 1 for a, b in zip(frame_numbers, frame_numbers[1:])):
        raise ValueError(f"Missing or duplicate frames in {source_id}")

    first_image = cv2.imread(str(frame_files[0][1]))

    if first_image is None:
        raise ValueError("Cannot read first frame")

    height, width = first_image.shape[:2]

    for frame_number, file in frame_files[1:]:
        image = cv2.imread(str(file))

        if image is None:
            raise ValueError(f"Cannot read frame: {file}")

        if image.shape[:2] != (height, width):
            raise ValueError(f"Inconsistent frame resolution: {file}")

    return {
        "source_id": source_id,
        "path": str(source_path),
        "kind": "image_sequence",
        "width": width,
        "height": height,
        "fps": float(expected_fps),
        "total_frames": len(frame_files),
        "frame_files": frame_files,
    }


def inspect_video(source_path, expected_fps=None):
    capture = cv2.VideoCapture(str(source_path))

    try:
        if not capture.isOpened():
            raise ValueError("Cannot open video")

        fps = capture.get(cv2.CAP_PROP_FPS)

        total_frames = int(capture.get(cv2.CAP_PROP_FRAME_COUNT))

        success, frame = capture.read()

        if not success or frame is None:
            raise ValueError("Cannot read first video frame")

        height, width = frame.shape[:2]

        if width <= 0 or height <= 0:
            raise ValueError("Invalid video resolution")

        if not math.isfinite(fps) or fps <= 0:
            raise ValueError("Invalid video FPS")

        if expected_fps is not None:
            if not math.isclose(fps, expected_fps, abs_tol=0.01):
                raise ValueError(f"Expected {expected_fps} FPS, got {fps}")

        return {
            "source_id": source_path.stem,
            "path": str(source_path),
            "kind": "video",
            "width": width,
            "height": height,
            "fps": fps,
            "total_frames": total_frames,
        }

    finally:
        capture.release()


def iter_source_frames(source):
    if source["kind"] == "image_sequence":
        for frame_index, item in enumerate(source["frame_files"], start=1):
            source_frame_index, file = item

            frame = cv2.imread(str(file))

            if frame is None:
                raise ValueError(f"Cannot read frame: {file}")

            if frame.shape[:2] != (source["height"], source["width"]):
                raise ValueError(f"Invalid frame resolution: {file}")

            yield frame_index, source_frame_index, frame

    elif source["kind"] == "video":
        capture = cv2.VideoCapture(source["path"])

        try:
            if not capture.isOpened():
                raise ValueError("Cannot open video")

            frame_index = 0

            while True:
                success, frame = capture.read()

                if not success:
                    break

                if frame is None or frame.shape[:2] != (
                    source["height"],
                    source["width"],
                ):
                    raise ValueError("Invalid video frame")

                frame_index += 1

                yield frame_index, None, frame

            if frame_index == 0:
                raise ValueError("No readable video frames")

            if source["total_frames"] > 0 and frame_index != source["total_frames"]:
                warnings.warn(
                    f"Video metadata reports {source['total_frames']} frames, "
                    f"but {frame_index} frames were decoded."
                )

        finally:
            capture.release()

    else:
        raise ValueError("Unknown source kind")


def normalize_result(result, class_names, frame_shape):
    observations = []

    boxes = result.boxes

    if boxes is None or len(boxes) == 0:
        return observations

    if tuple(result.orig_shape) != tuple(frame_shape[:2]):
        raise ValueError("Result and frame dimensions differ")

    coordinates = boxes.xyxy.cpu().tolist()
    class_ids = boxes.cls.cpu().tolist()
    confidences = boxes.conf.cpu().tolist()

    if boxes.id is None:
        track_ids = [None] * len(boxes)
    else:
        track_ids = boxes.id.cpu().tolist()

    if not (
        len(coordinates)
        == len(class_ids)
        == len(confidences)
        == len(track_ids)
        == len(boxes)
    ):
        raise ValueError("Inconsistent detection data")

    seen_ids = set()

    for i in range(len(boxes)):
        bbox = coordinates[i]
        class_id = class_ids[i]
        confidence = confidences[i]
        track_id = track_ids[i]

        if len(bbox) != 4:
            raise ValueError("Invalid bounding box format")

        if not all(math.isfinite(value) for value in bbox):
            raise ValueError("Invalid bounding box coordinates")

        x1, y1, x2, y2 = bbox

        if x2 <= x1 or y2 <= y1:
            raise ValueError("Invalid bounding box dimensions")

        if not math.isfinite(class_id) or class_id % 1 != 0:
            raise ValueError("Invalid class ID")

        class_id = int(class_id)

        if class_id < 0 or class_id >= len(class_names):
            raise ValueError(f"Unknown class ID: {class_id}")

        if not math.isfinite(confidence):
            raise ValueError("Invalid confidence")

        if not 0 <= confidence <= 1:
            raise ValueError("Confidence outside valid range")

        if track_id is not None:
            if not math.isfinite(track_id) or track_id % 1 != 0 or track_id <= 0:
                raise ValueError("Invalid track ID")

            track_id = int(track_id)

            if track_id in seen_ids:
                raise ValueError(f"Duplicate track ID: {track_id}")

            seen_ids.add(track_id)

        observation = {
            "bbox_xyxy": bbox,
            "class_id": class_id,
            "class_name": class_names[class_id],
            "confidence": confidence,
            "track_id": track_id,
        }

        observations.append(observation)

    return observations


def update_track_history(
    history, observations, frame_index, max_points=30, max_age_frames=60
):
    if max_points <= 0 or max_age_frames <= 0:
        raise ValueError("Invalid history limits")

    for track_id in list(history):
        last_frame = history[track_id][-1][0]

        if frame_index - last_frame >= max_age_frames:
            del history[track_id]

    for observation in observations:
        track_id = observation["track_id"]

        if track_id is None:
            continue

        x1, y1, x2, y2 = observation["bbox_xyxy"]

        center_x = (x1 + x2) / 2
        center_y = (y1 + y2) / 2

        if track_id not in history:
            history[track_id] = []

        history[track_id].append((frame_index, center_x, center_y))

        history[track_id] = history[track_id][-max_points:]

    return history


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SETTINGS = {
    "weights_path": "ai/model/runs/detect/yolo11_detector/weights/best.pt",
    "tracker_config_path": "ai/tracker/bytetrack.yaml",
    "output_dir": "outputs/tracking",
    "device": 0,
    "imgsz": 640,
    "detector_conf": 0.10,
    "nms_iou": 0.70,
    "max_history_points": 30,
    "history_max_age_frames": 60,
}


def resolve_project_paths(project_root, settings):
    root = Path(project_root).expanduser().resolve()
    resolved = settings.copy()
    for key in ("weights_path", "tracker_config_path", "output_dir"):
        value = settings.get(key)
        if not isinstance(value, (str, Path)) or not str(value).strip():
            raise ValueError(f"{key} must be a non-empty path")
        resolved[key] = (root / Path(value).expanduser()).resolve()
    return resolved


def _check_threshold(name, value):
    if type(value) not in (int, float) or not 0 <= value <= 1:
        raise ValueError(f"{name} must be a number between 0 and 1")


def validate_settings(settings, project_root=PROJECT_ROOT):
    unknown = settings.keys() - DEFAULT_SETTINGS.keys()
    if unknown:
        raise ValueError(f"Unknown tracking settings: {sorted(unknown)}")
    config = resolve_project_paths(project_root, DEFAULT_SETTINGS | settings)
    for key in ("weights_path", "tracker_config_path"):
        path = config[key]
        if not path.is_file():
            raise FileNotFoundError(f"{key} not found: {path}")
        if path.stat().st_size == 0:
            raise ValueError(f"{key} is empty: {path}")

    output = config["output_dir"]
    if output.exists() and not output.is_dir():
        raise NotADirectoryError(output)

    for key in ("imgsz", "max_history_points", "history_max_age_frames"):
        if type(config[key]) is not int or config[key] <= 0:
            raise ValueError(f"{key} must be a positive integer")
    device = config["device"]
    if not (
        (type(device) is int and device >= 0)
        or (isinstance(device, str) and device.strip())
    ):
        raise ValueError("device must be a GPU index or a non-empty device name")
    for key in ("detector_conf", "nms_iou"):
        _check_threshold(key, config[key])

    path = config["tracker_config_path"]
    try:
        tracker = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as error:
        raise ValueError(f"Invalid tracker YAML: {path}") from error
    if not isinstance(tracker, dict) or tracker.get("tracker_type") != "bytetrack":
        raise ValueError(f"Expected a ByteTrack configuration in {path}")
    for key in (
        "track_low_thresh",
        "track_high_thresh",
        "new_track_thresh",
        "match_thresh",
    ):
        _check_threshold(key, tracker.get(key))
    if tracker["track_low_thresh"] >= tracker["track_high_thresh"]:
        raise ValueError("track_low_thresh must be lower than track_high_thresh")
    if type(tracker.get("track_buffer")) is not int or tracker["track_buffer"] < 0:
        raise ValueError("track_buffer must be a non-negative integer")
    if type(tracker.get("fuse_score")) is not bool:
        raise ValueError("fuse_score must be a boolean")
    return config


def create_run_directory(output_dir, source_id):
    output_dir = Path(output_dir)

    if not isinstance(source_id, str) or not source_id.strip():
        raise ValueError("source_id must be a non-empty string")
    if source_id.strip() in (".", "..") or "/" in source_id or "\\" in source_id:
        raise ValueError("source_id must be a single filename component")

    now = datetime.now()
    ts = now.strftime("%Y%m%d_%H%M%S")

    dir_name = f"{source_id}_{ts}"

    counter = 0
    while True:
        current_name = dir_name
        if counter > 0:
            current_name += f"_{counter}"

        run_dir = output_dir / current_name

        try:
            run_dir.mkdir(parents=True, exist_ok=False)
            return run_dir
        except FileExistsError:
            counter += 1


def get_output_paths(run_dir):
    run_dir = Path(run_dir)
    return {
        "frames_path": run_dir / "frames.csv",
        "tracks_path": run_dir / "tracks.csv",
        "metadata_path": run_dir / "run_metadata.json",
        "summary_path": run_dir / "summary.json",
        "video_path": run_dir / "annotated.mp4",
    }


def calculate_file_hash(path):
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(path)
    if path.is_dir():
        raise IsADirectoryError(path)
    if not path.is_file():
        raise ValueError(f"Expected a regular file: {path}")

    digest = hashlib.sha256()

    with open(path, "rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)

    return digest.hexdigest()


def get_environment_info():
    cuda_available = torch.cuda.is_available()
    gpu_count = torch.cuda.device_count() if cuda_available else 0

    return {
        "python": platform.python_version(),
        "os": platform.system(),
        "architecture": platform.machine(),
        "torch": str(torch.__version__),
        "ultralytics": ultralytics.__version__,
        "opencv": cv2.__version__,
        "cuda_available": cuda_available,
        "cuda_version": torch.version.cuda,
        "gpu_count": gpu_count,
        "gpu_names": [torch.cuda.get_device_name(i) for i in range(gpu_count)],
        "mps_available": torch.backends.mps.is_available(),
    }


def build_run_metadata(run_dir, source, settings, *, show=False, max_frames=None):
    started_at = datetime.now().astimezone().isoformat()
    source_keys = ("source_id", "kind", "width", "height", "fps", "total_frames")
    source_info = {key: source[key] for key in source_keys}
    source_info["path"] = str(source["path"])

    config = settings.copy()
    weights = Path(config.pop("weights_path"))
    tracker = Path(config.pop("tracker_config_path"))
    config["output_dir"] = str(config["output_dir"])

    return {
        "run_id": Path(run_dir).name,
        "status": "running",
        "partial": True,
        "source": source_info,
        "model": {
            "weights_path": str(weights),
            "sha256": calculate_file_hash(weights),
        },
        "tracker": {
            "name": "ByteTrack",
            "config_path": str(tracker),
            "sha256": calculate_file_hash(tracker),
            "parameters": yaml.safe_load(tracker.read_text(encoding="utf-8")),
        },
        "settings": config,
        "options": {"show": show, "max_frames": max_frames},
        "environment": get_environment_info(),
        "execution": {
            "started_at": started_at,
            "finished_at": None,
            "elapsed_seconds": None,
            "processed_frames": 0,
        },
        "error": None,
    }


def finalize_run_metadata(
    metadata, *, status, processed_frames, elapsed_seconds, error=None
):
    if not isinstance(metadata, dict):
        raise TypeError("metadata must be a dictionary")
    if status not in ("completed", "stopped", "failed"):
        raise ValueError("Invalid final run status")
    if metadata.get("status") != "running":
        raise RuntimeError("Run must be in the running state to finalize")

    source = metadata.get("source")
    execution = metadata.get("execution")
    if not isinstance(source, dict) or source.get("kind") not in (
        "image_sequence",
        "video",
    ):
        raise ValueError("Invalid source metadata")
    if not isinstance(execution, dict) or not execution.get("started_at"):
        raise ValueError("Invalid execution metadata")

    if type(processed_frames) is not int or processed_frames < 0:
        raise ValueError("processed_frames must be a non-negative integer")
    if source["kind"] == "image_sequence":
        total = source.get("total_frames")
        if type(total) is not int or total < 0 or processed_frames > total:
            raise ValueError("Invalid image sequence frame count")
        if status == "completed" and processed_frames != total:
            raise ValueError("Cannot complete a partial image sequence")
    if status == "completed" and processed_frames == 0:
        raise ValueError("Cannot complete an empty run")

    if (
        type(elapsed_seconds) not in (int, float)
        or not math.isfinite(elapsed_seconds)
        or elapsed_seconds < 0
    ):
        raise ValueError("elapsed_seconds must be a finite non-negative number")
    if status == "failed":
        if not isinstance(error, str) or not error.strip():
            raise ValueError("A failed run requires an error message")
    elif error is not None:
        raise ValueError("Only failed runs may have an error message")

    execution.update(
        finished_at=datetime.now().astimezone().isoformat(),
        elapsed_seconds=float(elapsed_seconds),
        processed_frames=processed_frames,
    )
    metadata.update(status=status, partial=status != "completed", error=error)
    return metadata


def write_run_metadata(run_dir, metadata):
    run_dir = Path(run_dir)
    if not run_dir.is_dir():
        raise NotADirectoryError(run_dir)
    if not isinstance(metadata, dict):
        raise TypeError("metadata must be a dictionary")

    metadata_path = get_output_paths(run_dir)["metadata_path"]
    temp_path = None
    try:
        with NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=run_dir,
            prefix=".run_metadata_",
            suffix=".tmp",
            delete=False,
        ) as file:
            temp_path = Path(file.name)
            json.dump(metadata, file, indent=4, ensure_ascii=False, allow_nan=False)
            file.write("\n")

        temp_path.replace(metadata_path)
    except BaseException:
        if temp_path is not None:
            with suppress(OSError):
                temp_path.unlink()
        raise

    return metadata_path


TRACKS_HEADER = [
    "source_id",
    "frame_index",
    "source_frame_index",
    "timestamp_s",
    "track_id",
    "class_id",
    "confidence",
    "x1",
    "y1",
    "x2",
    "y2",
]

FRAMES_HEADER = [
    "source_id",
    "frame_index",
    "source_frame_index",
    "timestamp_s",
    "tracked_count",
    "processing_ms",
]


def open_output_bundle(run_dir, source):
    run_dir = Path(run_dir)
    if not run_dir.is_dir():
        raise NotADirectoryError(run_dir)

    source_id = source["source_id"]
    width = source["width"]
    height = source["height"]
    fps = source["fps"]

    if not source_id or Path(source_id).name != source_id:
        raise ValueError("Invalid source ID")

    if source_id in (".", ".."):
        raise ValueError("Invalid source ID")

    if width <= 0 or height <= 0:
        raise ValueError("Invalid source resolution")

    if width % 2 or height % 2:
        raise ValueError("MP4 export requires even dimensions")

    if not math.isfinite(fps) or fps <= 0:
        raise ValueError("Invalid source FPS")

    paths = get_output_paths(run_dir)
    video_path = paths["video_path"]
    tracks_path = paths["tracks_path"]
    frames_path = paths["frames_path"]

    for path in (video_path, tracks_path, frames_path):
        if path.exists() or path.is_symlink():
            raise FileExistsError(path)

    with ExitStack() as resources:
        video_writer = cv2.VideoWriter(
            str(video_path),
            cv2.VideoWriter_fourcc(*"mp4v"),
            fps,
            (width, height),
        )

        resources.callback(video_writer.release)

        if not video_writer.isOpened():
            raise RuntimeError(f"Cannot open video writer: {video_path}")

        tracks_file = resources.enter_context(
            tracks_path.open("w", newline="", encoding="utf-8")
        )

        frames_file = resources.enter_context(
            frames_path.open("w", newline="", encoding="utf-8")
        )

        tracks_writer = csv.writer(tracks_file)
        frames_writer = csv.writer(frames_file)

        tracks_writer.writerow(TRACKS_HEADER)
        frames_writer.writerow(FRAMES_HEADER)

        tracks_file.flush()
        frames_file.flush()

        return {
            "run_id": run_dir.name,
            "run_dir": run_dir,
            "source_id": source_id,
            "width": width,
            "height": height,
            "fps": fps,
            "video_path": video_path,
            "tracks_path": tracks_path,
            "frames_path": frames_path,
            "video_writer": video_writer,
            "tracks_file": tracks_file,
            "frames_file": frames_file,
            "tracks_writer": tracks_writer,
            "frames_writer": frames_writer,
            "frames_written": 0,
            "tracks_written": 0,
            "closed": False,
            "resources": resources.pop_all(),
        }


def append_frame_outputs(bundle, packet, annotated_frame):

    if bundle["closed"]:
        raise RuntimeError("Output bundle is closed")

    if packet["source_id"] != bundle["source_id"]:
        raise ValueError("Source ID mismatch")

    frame_index = packet["frame_index"]

    if frame_index != bundle["frames_written"] + 1:
        raise ValueError("Unexpected frame index")

    expected_shape = (
        bundle["height"],
        bundle["width"],
        3,
    )

    if annotated_frame.shape != expected_shape:
        raise ValueError("Annotated frame resolution mismatch")

    if annotated_frame.dtype.name != "uint8":
        raise ValueError("Annotated frame must use uint8")

    source_frame_index = packet.get("source_frame_index")
    timestamp_s = packet["timestamp_s"]
    processing_ms = packet.get("processing_ms")

    if processing_ms is not None:
        if not math.isfinite(processing_ms) or processing_ms < 0:
            raise ValueError("Invalid processing time")

    track_rows = []
    seen_ids = set()

    for observation in packet["observations"]:
        track_id = observation["track_id"]

        if track_id is None:
            continue

        if type(track_id) is not int or track_id <= 0:
            raise ValueError("Invalid track ID")

        if track_id in seen_ids:
            raise ValueError("Duplicate track ID in frame")

        seen_ids.add(track_id)

        x1, y1, x2, y2 = observation["bbox_xyxy"]

        track_rows.append(
            [
                packet["source_id"],
                frame_index,
                source_frame_index,
                timestamp_s,
                track_id,
                observation["class_id"],
                observation["confidence"],
                x1,
                y1,
                x2,
                y2,
            ]
        )

    if len(track_rows) != packet["tracked_count"]:
        raise ValueError("Tracked count mismatch")

    bundle["video_writer"].write(annotated_frame)

    bundle["tracks_writer"].writerows(track_rows)

    bundle["frames_writer"].writerow(
        [
            packet["source_id"],
            frame_index,
            source_frame_index,
            timestamp_s,
            packet["tracked_count"],
            processing_ms,
        ]
    )

    bundle["tracks_file"].flush()
    bundle["frames_file"].flush()

    bundle["frames_written"] += 1
    bundle["tracks_written"] += len(track_rows)


def close_output_bundle(bundle):
    if bundle["closed"]:
        return

    try:
        bundle["resources"].close()
    finally:
        bundle["closed"] = True
