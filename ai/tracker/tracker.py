from ultralytics import YOLO
from .tracking_utils import (
    validate_settings,
    iter_source_frames,
    normalize_result,
    update_track_history,
)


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
