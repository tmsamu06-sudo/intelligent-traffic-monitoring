from pathlib import Path
import math
import cv2
import warnings

def inspect_source(source_path, expected_fps=None):
    source_path = Path(source_path)

    if not source_path.exists():
        raise FileNotFoundError(
            f"Source does not exist: {source_path}"
        )

    if not source_path.is_file():
        raise ValueError("Source must be a file")

    suffix = source_path.suffix.lower()

    if suffix in [".mp4", ".avi", ".mov", ".mkv"]:
        return inspect_video(source_path, expected_fps)

    elif suffix in [".jpg", ".jpeg", ".png"]:
        return inspect_image_sequence(
            source_path, expected_fps
        )

    else:
        raise ValueError(f"Unsupported format: {suffix}")


def inspect_image_sequence(source_path, expected_fps):
    if (
        expected_fps is None
        or not math.isfinite(expected_fps)
        or expected_fps <= 0
    ):
        raise ValueError(
            "Image sequences require a valid source FPS"
        )

    source_id = source_path.stem.split("_img")[0]

    files = list(
        source_path.parent.glob(
            f"{source_id}_img*{source_path.suffix}"
        )
    )

    if not files:
        raise ValueError("No sequence frames found")

    frame_files = []

    for file in files:
        frame_number = int(file.stem.split("_img")[1])
        frame_files.append((frame_number, file))

    frame_files.sort(key=lambda item: item[0])

    frame_numbers = [
        number for number, file in frame_files
    ]

    expected_numbers = list(
        range(frame_numbers[0], frame_numbers[-1] + 1)
    )

    if frame_numbers != expected_numbers:
        raise ValueError(
            f"Missing or duplicate frames in {source_id}"
        )

    first_image = cv2.imread(str(frame_files[0][1]))

    if first_image is None:
        raise ValueError("Cannot read first frame")

    height, width = first_image.shape[:2]

    for frame_number, file in frame_files[1:]:
        image = cv2.imread(str(file))

        if image is None:
            raise ValueError(f"Cannot read frame: {file}")

        if image.shape[:2] != (height, width):
            raise ValueError(
                f"Inconsistent frame resolution: {file}"
            )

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

        total_frames = int(
            capture.get(cv2.CAP_PROP_FRAME_COUNT)
        )

        success, frame = capture.read()

        if not success or frame is None:
            raise ValueError("Cannot read first video frame")

        height, width = frame.shape[:2]

        if width <= 0 or height <= 0:
            raise ValueError("Invalid video resolution")

        if not math.isfinite(fps) or fps <= 0:
            raise ValueError("Invalid video FPS")

        if expected_fps is not None:
            if not math.isclose(
                fps, expected_fps, abs_tol=0.01
            ):
                raise ValueError(
                    f"Expected {expected_fps} FPS, got {fps}"
                )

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

        for frame_index, item in enumerate(
            source["frame_files"], start=1
        ):
            source_frame_index, file = item

            frame = cv2.imread(str(file))

            if frame is None:
                raise ValueError(
                    f"Cannot read frame: {file}"
                )

            if frame.shape[:2] != (
                source["height"], source["width"]
            ):
                raise ValueError(
                    f"Invalid frame resolution: {file}"
                )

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
                    source["height"], source["width"]
                ):
                    raise ValueError("Invalid video frame")

                frame_index += 1

                yield frame_index, None, frame

            if frame_index == 0:
                raise ValueError("No readable video frames")

            if (
                source["total_frames"] > 0
                and frame_index != source["total_frames"]
            ):
                warnings.warn(
                    f"Video metadata reports {source['total_frames']} frames, "
                    f"but {frame_index} frames were decoded."
                )

        finally:
            capture.release()

    else:
        raise ValueError("Unknown source kind")