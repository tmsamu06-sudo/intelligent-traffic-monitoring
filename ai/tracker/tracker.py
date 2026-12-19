import argparse
import sys
import time
from contextlib import ExitStack

from ultralytics import YOLO
import cv2

from .tracking_utils import (
    inspect_source,
    create_run_directory,
    build_run_metadata,
    write_run_metadata,
    finalize_run_metadata,
    open_output_bundle,
    append_frame_outputs,
    close_output_bundle,
    validate_settings,
    iter_source_frames,
    normalize_result,
    update_track_history,
    DEFAULT_SETTINGS,
)

from .visualization import draw_observations, draw_track_history, draw_frame_status

from .evaluation import summarize_tracking_run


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


def _process_frames(packets, session, source, bundle, args):
    stats = {"source_fps": source["fps"]}
    processing_seconds = 0.0
    total = source["total_frames"]

    while True:
        start = time.perf_counter()
        packet = next(packets, None)
        if packet is None:
            count = bundle["frames_written"]
            if not count or (total > 0 and count != total):
                raise ValueError(f"Expected {total} frames, exported {count}")
            return "completed"

        observations = packet["observations"]
        frame = draw_observations(packet["frame_bgr"], observations)
        draw_track_history(frame, session["history"], observations)
        draw_frame_status(frame, packet, stats)

        seconds = time.perf_counter() - start
        packet["processing_ms"] = seconds * 1000
        processing_seconds += seconds
        append_frame_outputs(bundle, packet, frame)
        count = bundle["frames_written"]
        if processing_seconds > 0:
            stats["processing_fps"] = count / processing_seconds

        if args.show:
            cv2.imshow("Traffic Monitoring", frame)
            if cv2.waitKey(1) & 0xFF in (ord("q"), ord("Q"), 27):
                return "stopped"

        if args.max_frames is not None and count >= args.max_frames:
            return "completed" if count == total else "stopped"


def main(argv=None):
    args = parse_args(argv)
    settings_input = {
        key: value for key, value in vars(args).items() if key in DEFAULT_SETTINGS
    }
    try:
        settings = validate_settings(settings_input)
        source = inspect_source(args.source, args.fps)
        run_dir = create_run_directory(settings["output_dir"], source["source_id"])
        start_time = time.perf_counter()
        metadata = build_run_metadata(
            run_dir, source, settings, show=args.show, max_frames=args.max_frames
        )
        metadata["execution"][
            "timing_scope"
        ] = "Frame reading, tracking and visualization, excluding export and preview."
        write_run_metadata(run_dir, metadata)
    except (OSError, ValueError, TypeError) as exc:
        print(f"Cannot start tracking: {exc}", file=sys.stderr)
        return 1

    print(f"Output: {run_dir}", flush=True)
    bundle = None
    error = None
    exit_code = 0
    resources = ExitStack()
    try:
        session = create_tracking_session(settings)
        resources.callback(close_tracking_session, session)
        bundle = open_output_bundle(run_dir, source)
        resources.callback(close_output_bundle, bundle)
        if args.show:
            resources.callback(cv2.destroyAllWindows)
        packets = iter_tracking_frames(session, source)
        resources.callback(packets.close)
        status = _process_frames(packets, session, source, bundle, args)
    except KeyboardInterrupt:
        status = "stopped"
        exit_code = 130
    except Exception as exc:
        status = "failed"
        error = f"{type(exc).__name__}: {exc}"
        exit_code = 1
    finally:
        try:
            resources.close()
        except Exception as exc:
            cleanup_error = f"Cleanup failed: {type(exc).__name__}: {exc}"
            error = f"{error}; {cleanup_error}" if error else cleanup_error
            status = "failed"
            exit_code = 1

    elapsed = time.perf_counter() - start_time
    count = bundle["frames_written"] if bundle is not None else 0
    if error:
        print(error, file=sys.stderr)
    finalize_run_metadata(
        metadata,
        status=status,
        processed_frames=count,
        elapsed_seconds=elapsed,
        error=error,
    )
    write_run_metadata(run_dir, metadata)
    print(f"Status: {status} | Frames: {count} | Elapsed: {elapsed:.2f} s")
    if bundle is not None:
        try:
            summary = summarize_tracking_run(run_dir)
        except Exception as exc:
            print(f"Cannot summarize export: {exc}", file=sys.stderr)
            return 1
        print(
            f"Tracked observations: {summary['tracked_observations']} | "
            f"Distinct track IDs: {summary['distinct_track_ids']}"
        )
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
