import asyncio
import json
import logging
import time
from contextlib import ExitStack
from copy import deepcopy
from dataclasses import dataclass, field
from pathlib import Path
from threading import Event
from uuid import uuid4

log = logging.getLogger("uvicorn.error")
ROOT = Path(__file__).resolve().parents[1]


@dataclass
class Run:
    run_id: str
    source: dict
    run_dir: Path
    mode: str
    device: str
    model_id: str | None = "v0"
    model_name: str = "YOLO11n V0"
    weights_path: Path | None = None
    status: str = "running"
    stop_event: Event = field(default_factory=Event)
    messages: list = field(default_factory=list)
    changed: asyncio.Event = field(default_factory=asyncio.Event)
    task: asyncio.Task | None = None
    end: dict | None = None
    evaluations: dict[float, asyncio.Task] = field(default_factory=dict)

    @property
    def source_id(self):
        return self.source["source_id"]

    @property
    def split(self):
        return self.source["split"]

    def info(self):
        fields = ("source_id", "width", "height", "fps", "total_frames")
        return dict(
            run_id=self.run_id,
            mode=self.mode,
            model_id=self.model_id,
            model_name=self.model_name,
            tracker_name="ByteTrack",
            **{k: self.source[k] for k in fields},
        )

    def publish(self, message):
        self.messages.append(message)
        self.changed.set()


def allocate(source, demo_run, device):
    if demo_run is not None:
        return Run(f"replay-{uuid4()}", source, demo_run, "replay", device)
    from ai.tracker.tracking_utils import create_run_directory

    folder = create_run_directory(ROOT / "outputs/tracking", source["source_id"])
    return Run(folder.name, source, folder, "live", device)


class Registry:
    """The event loop owns all state except the thread-safe stop flag."""

    def __init__(self):
        self.lock = asyncio.Lock()
        self.active = None
        self.runs = {}

    async def start(self, source, demo_run, device, worker, model=None):
        async with self.lock:
            if self.active is not None:
                return None
            run = await asyncio.to_thread(allocate, source, demo_run, device)
            model = model or {
                "id": "v0",
                "name": "YOLO11n V0",
                "weights_path": ROOT / "ai/model/runs/detect/yolo11_detector/weights/best.pt",
            }
            run.model_id = model["id"]
            run.model_name = model["name"]
            run.weights_path = model["weights_path"]
            if demo_run:
                metadata = json.loads((demo_run / "run_metadata.json").read_text())
                saved = metadata.get("model_selection", {})
                run.model_id = saved.get("id")
                run.model_name = saved.get("name") or "Recorded detector"
            info = run.info()
            run.task = asyncio.create_task(self._execute(run, worker))
            self.runs[run.run_id] = self.active = run
            return info

    async def _execute(self, run, worker):
        loop = asyncio.get_running_loop()

        def emit(message):
            loop.call_soon_threadsafe(run.publish, message)

        try:
            status = await asyncio.to_thread(worker, run, emit, run.stop_event)
            if status not in ("completed", "stopped"):
                raise RuntimeError("Invalid worker status")
            error = None
        except Exception:
            log.exception("Run %s failed", run.run_id)
            status, error = "failed", "Tracking failed. Check the server log."

        run.status = status
        run.end = dict(
            type="end",
            run_id=run.run_id,
            status=status,
            partial=status != "completed",
            error=error,
        )
        run.publish(run.end)
        self.active = None


def _completion(count, total, stop_event):
    if count == total:
        return "completed"
    if stop_event.is_set() and count < total:
        return "stopped"
    raise ValueError(f"Expected {total} frames, got {count}")


def run_tracking(run, emit, stop_event):
    """Run in a worker thread. Only the shared wire representation leaves it."""
    from . import videos

    convert = getattr(videos, "to_frame_event", None)
    if convert is None:
        from .schemas import to_frame_event as convert

    sent = 0

    def publish(packet):
        nonlocal sent
        event = convert(run.run_id, packet)
        if hasattr(event, "model_dump"):
            event = event.model_dump(mode="json")
        if (
            event["type"] != "frame"
            or event["run_id"] != run.run_id
            or event["source_id"] != run.source_id
            or event["frame_index"] != sent + 1
            or sent >= run.source["total_frames"]
            or "frame_bgr" in event
        ):
            raise ValueError("Invalid or out-of-order frame event")
        original, _ = run.source["frame_files"][sent]
        if original != event["source_frame_index"]:
            raise ValueError("Frame does not match the source image")
        json.dumps(event, allow_nan=False)
        emit(event)
        sent += 1

    if run.mode == "replay":
        count = 0
        with ExitStack() as resources:
            packets = iter(videos.iter_saved_frames(run.run_dir))
            if hasattr(packets, "close"):
                resources.callback(packets.close)
            while not stop_event.is_set():
                packet = next(packets, None)
                if packet is None:
                    break
                publish(packet)
                count += 1
        return _completion(count, run.source["total_frames"], stop_event)

    from ai.tracker import tracker, tracking_utils as utils
    from ai.tracker.evaluation import summarize_tracking_run
    from ai.tracker.visualization import (
        draw_frame_status,
        draw_observations,
        draw_track_history,
    )

    settings = utils.validate_settings(
        {
            "device": tracker.parse_device(run.device),
            "weights_path": str(run.weights_path),
        }
    )
    source = utils.inspect_source(run.source["first_image"], expected_fps=25)
    for key in ("source_id", "total_frames", "width", "height", "fps"):
        if run.source[key] != source[key]:
            raise ValueError(f"Catalog changed: {key}")

    started = time.perf_counter()
    metadata = utils.build_run_metadata(run.run_dir, source, settings)
    metadata["model_selection"] = {
        "id": run.model_id,
        "name": run.model_name,
        "weights_path": str(run.weights_path),
    }
    metadata["execution"][
        "timing_scope"
    ] = "Frame reading, tracking and visualization, excluding export and delivery."
    utils.write_run_metadata(run.run_dir, metadata)
    bundle = None

    def finalize(status, error=None):
        final = deepcopy(metadata)
        utils.finalize_run_metadata(
            final,
            status=status,
            error=error,
            processed_frames=bundle["frames_written"] if bundle else 0,
            elapsed_seconds=time.perf_counter() - started,
        )
        utils.write_run_metadata(run.run_dir, final)

    try:
        if stop_event.is_set():
            finalize("stopped")
            return "stopped"
        with ExitStack() as resources:
            session = tracker.create_tracking_session(settings)
            resources.callback(tracker.close_tracking_session, session)
            bundle = utils.open_output_bundle(run.run_dir, source)
            resources.callback(utils.close_output_bundle, bundle)
            packets = tracker.iter_tracking_frames(
                session, source, stop_requested=stop_event.is_set
            )
            resources.callback(packets.close)
            stats = {"source_fps": source["fps"]}
            elapsed = 0.0
            while True:
                start = time.perf_counter()
                packet = next(packets, None)
                if packet is None:
                    break
                # Publish before rendering and exporting.
                publish(packet)
                observations = packet["observations"]
                annotated = draw_observations(packet["frame_bgr"], observations)
                draw_track_history(annotated, session["history"], observations)
                draw_frame_status(annotated, packet, stats)
                seconds = time.perf_counter() - start
                packet["processing_ms"] = seconds * 1000
                elapsed += seconds
                utils.append_frame_outputs(bundle, packet, annotated)
                if elapsed > 0:
                    stats["processing_fps"] = bundle["frames_written"] / elapsed

        status = _completion(
            bundle["frames_written"], source["total_frames"], stop_event
        )
        finalize(status)
        if status == "completed":
            summarize_tracking_run(run.run_dir)
        return status
    except Exception as exc:
        finalize("failed", f"{type(exc).__name__}: {exc}")
        raise


def _iou(a, b):
    width = max(0, min(a[2], b[2]) - max(a[0], b[0]))
    height = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    intersection = width * height
    area = sum(max(0, x2 - x1) * max(0, y2 - y1) for x1, y1, x2, y2 in (a, b))
    union = area - intersection
    return intersection / union if union > 0 else 0.0


def match_frame(predictions, labels, iou):
    """Match pixel-space class_id/bbox_xyxy records. Return counts keyed by class ID.

    Predictions additionally carry confidence and optionally track_id. A missing
    field denotes a prefiltered CSV row, an explicit null denotes an untracked box.
    """
    if not 0 < iou <= 1:
        raise ValueError("Expected IoU in (0, 1]")
    remaining = {i: [] for i in range(4)}
    counts = {i: dict(tp=0, fp=0, fn=0, iou_sum=0.0) for i in remaining}
    for label in labels:
        remaining[label["class_id"]].append(label["bbox_xyxy"])

    for prediction in sorted(predictions, key=lambda p: -p["confidence"]):
        if prediction.get("track_id", 0) is None:
            continue
        cls = prediction["class_id"]
        boxes = remaining[cls]
        scores = [_iou(prediction["bbox_xyxy"], box) for box in boxes]
        best = max(scores, default=0.0)
        if best >= iou:
            boxes.pop(scores.index(best))
            counts[cls]["tp"] += 1
            counts[cls]["iou_sum"] += best
        else:
            counts[cls]["fp"] += 1
    for cls, boxes in remaining.items():
        counts[cls]["fn"] = len(boxes)
    return counts
