import argparse

from ultralytics import YOLO

from .tracking_utils import (
    validate_settings,
    iter_source_frames,
    normalize_result,
    update_track_history,
    DEFAULT_SETTINGS,
)


def parse_device(device):
    device = device.strip().lower()
    if device in ("cpu", "mps"):
        return device
    if device == "cuda":
        return 0
    if device.isdecimal():
        return int(device)
    raise argparse.ArgumentTypeError(
        "Expected cpu, mps, cuda or a non-negative GPU index"
    )


def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        description="Intelligent Traffic Monitoring - YOLO11 and ByteTrack object tracking",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
        allow_abbrev=False,
    )
    parser.add_argument(
        "--source",
        required=True,
        help="Path to a video or a frame in an image sequence",
    )
    parser.add_argument(
        "--weights",
        dest="weights_path",
        default=DEFAULT_SETTINGS["weights_path"],
        help="YOLO model weights",
    )
    parser.add_argument(
        "--tracker",
        dest="tracker_config_path",
        default=DEFAULT_SETTINGS["tracker_config_path"],
        help="ByteTrack YAML configuration",
    )
    parser.add_argument(
        "--fps", type=float, help="Expected source FPS, required for image sequences"
    )
    parser.add_argument(
        "--device",
        type=parse_device,
        default=DEFAULT_SETTINGS["device"],
        help="Inference device: cpu, mps, cuda (GPU 0) or a GPU index",
    )
    parser.add_argument(
        "--imgsz",
        type=int,
        default=DEFAULT_SETTINGS["imgsz"],
        help="Inference image size",
    )
    parser.add_argument(
        "--conf",
        dest="detector_conf",
        type=float,
        default=DEFAULT_SETTINGS["detector_conf"],
        help="Minimum detection confidence",
    )
    parser.add_argument(
        "--iou",
        dest="nms_iou",
        type=float,
        default=DEFAULT_SETTINGS["nms_iou"],
        help="IoU threshold for non-maximum suppression",
    )
    parser.add_argument(
        "--output",
        dest="output_dir",
        default=DEFAULT_SETTINGS["output_dir"],
        help="Root directory for tracking results",
    )
    parser.add_argument("--show", action="store_true", help="Display tracking preview")
    parser.add_argument(
        "--max-frames", type=int, help="Limit the number of frames processed"
    )

    args = parser.parse_args(argv)
    if args.max_frames is not None and args.max_frames <= 0:
        parser.error("--max-frames must be a positive integer")
    return args


def create_tracking_session(settings):
    config = validate_settings(settings)
    model = YOLO(config["weights_path"])
    labels = model.names
    session = {
        "model": model,
        "settings": config,
        "history": {},
        "class_names": labels,
        "closed": False,
    }

    return session


def track_frame(session, frame_bgr):
    if session["closed"]:
        raise RuntimeError("Session is closed")

    model = session["model"]
    settings = session["settings"]

    results = model.track(
        source=frame_bgr,
        persist=True,
        device=settings["device"],
        imgsz=settings["imgsz"],
        verbose=False,
        tracker=str(settings["tracker_config_path"]),
        conf=settings["detector_conf"],
        iou=settings["nms_iou"],
    )

    return results[0]


def iter_tracking_frames(session, source, stop_requested=None):
    settings = session["settings"]

    source_results = iter_source_frames(source)

    try:
        for frame_index, source_frame_index, frame_bgr in source_results:
            if stop_requested is not None and stop_requested():
                return

            result = track_frame(session, frame_bgr)
            observations = normalize_result(
                result, session["class_names"], frame_bgr.shape
            )

            update_track_history(
                session["history"],
                observations,
                frame_index,
                settings["max_history_points"],
                settings["history_max_age_frames"],
            )

            timestamp_s = (frame_index - 1) / source["fps"]
            tracked_count = sum(
                observation["track_id"] is not None for observation in observations
            )

            frame_packet = {
                "source_id": source["source_id"],
                "frame_index": frame_index,
                "source_frame_index": source_frame_index,
                "timestamp_s": timestamp_s,
                "frame_bgr": frame_bgr,
                "observations": observations,
                "tracked_count": tracked_count,
            }

            yield frame_packet
    finally:
        source_results.close()


def close_tracking_session(session):
    if session["closed"]:
        return

    session["closed"] = True
    session["history"].clear()
    session["model"] = None
