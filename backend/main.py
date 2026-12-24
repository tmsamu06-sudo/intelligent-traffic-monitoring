"""Traffic Monitor, one process per tracking device.

From the repository root in the tracker environment:
    python -m pip install -r backend/requirements.txt
    python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --workers 1

Use TRACKING_DEVICE=0 for CUDA, mps on Apple Silicon or cpu for CPU inference.
Set DEMO_RUN to a completed export directory before starting for read-only replay.
The Vite player selects the API for /api/ thumbnails or VITE_RUN_MODE=api.
"""

import asyncio
import logging
import os
import sys
from contextlib import asynccontextmanager
from importlib import import_module
from pathlib import Path

from fastapi import Body, FastAPI, HTTPException, Response
from fastapi.encoders import jsonable_encoder
from fastapi.staticfiles import StaticFiles

from . import streaming, tracking

ROOT = Path(__file__).resolve().parents[1]
_demo = os.getenv("DEMO_RUN", "").strip()
DEMO_RUN = (ROOT / _demo).resolve() if _demo else None
DEVICE = os.getenv("TRACKING_DEVICE", "mps" if sys.platform == "darwin" else "0")
API = "/api"
log = logging.getLogger("uvicorn.error")
MODEL_PATHS = {
    "v0": ROOT / "ai/model/runs/detect/yolo11_detector/weights/best.pt",
    "v1": Path(
        os.getenv(
            "YOLO_V1_WEIGHTS",
            str(ROOT / "ai/model/runs/detect/yolo11_detector_v1/weights/best.pt"),
        )
    ),
}
MODELS = {
    "v0": {"id": "v0", "name": "YOLO11n V0", "weights_path": MODEL_PATHS["v0"]},
    "v1": {"id": "v1", "name": "YOLO11n V1", "weights_path": MODEL_PATHS["v1"]},
}


def optional_module(name):
    try:
        return import_module(f"backend.{name}")
    except ModuleNotFoundError as exc:
        if exc.name != f"backend.{name}":
            raise
        log.warning("backend.%s is not installed", name)
        return None


registry = tracking.Registry()


@asynccontextmanager
async def lifespan(app):
    if videos is not None and DEMO_RUN is None:
        await asyncio.to_thread(import_module, "ai.tracker.tracking_utils")
    try:
        yield
    finally:
        active = registry.active
        if active:
            active.stop_event.set()
            await asyncio.shield(active.task)
        jobs = [
            task for run in registry.runs.values() for task in run.evaluations.values()
        ]
        if jobs:
            await asyncio.gather(*jobs, return_exceptions=True)


app = FastAPI(title="Traffic Monitor", lifespan=lifespan)
app.state.demo_run = DEMO_RUN
app.state.device = DEVICE
app.state.registry = registry
app.include_router(streaming.router, prefix=API)
schemas = optional_module("schemas")
videos = optional_module("videos")
evaluation = optional_module("evaluation")
THRESHOLDS = (0.50, 0.75)
if videos is not None:
    app.include_router(videos.router, prefix=API)

mode = "Saved replay" if DEMO_RUN else f"Live tracking (test split, device {DEVICE})"
app.description = f"""**{mode}**

Start a run, then subscribe to **WS** `{API}/runs/{{run_id}}/events` on this host.
The Vite proxy forwards HTTP and WebSocket requests to `http://127.0.0.1:8000`.
Each subscriber receives the frames from index 1 and one terminal event.
Wait for the stop response before switching. Pausing only affects playback.

Evaluation uses IoU 0.50 or 0.75. Poll again on HTTP 202.
"""
missing = [
    name
    for name, module in (
        ("videos", videos),
        ("schemas", schemas),
        ("evaluation", evaluation),
    )
    if module is None
]
if missing:
    app.description += "\n**Missing shared modules:** " + ", ".join(missing)


def lookup(run_id):
    run = registry.runs.get(run_id)
    if run is None:
        raise HTTPException(404, "Unknown run")
    return run


@app.get(API + "/models")
async def list_models():
    if DEMO_RUN:
        return []
    return [
        {
            "id": model["id"],
            "name": model["name"],
            "available": model["weights_path"].is_file(),
        }
        for model in MODELS.values()
    ]


@app.post(
    API + "/runs",
    status_code=201,
    responses={
        404: {"description": "Unknown video"},
        409: {"description": "Missing frames or another run is active"},
        503: {"description": "Shared video integration is unavailable"},
    },
)
async def start_run(
    source_id: str = Body(embed=True, min_length=1),
    model_id: str = Body(default="v0", embed=True),
):
    model = MODELS.get(model_id)
    if model is None:
        raise HTTPException(422, "Unknown model")
    if DEMO_RUN is None and not model["weights_path"].is_file():
        raise HTTPException(503, f"Model weights are unavailable: {model['name']}")
    if videos is None:
        raise HTTPException(503, "Video catalog is not installed")
    try:
        source = await asyncio.to_thread(videos.resolve_source, source_id)
    except KeyError:
        raise HTTPException(404, "Unknown video") from None
    except ValueError:
        raise HTTPException(409, "Incomplete video") from None
    if source is None:
        raise HTTPException(404, "Unknown video")
    if not isinstance(source, dict):
        fields = (
            "source_id",
            "split",
            "first_image",
            "frame_files",
            "width",
            "height",
            "fps",
            "total_frames",
            "available",
            "reason",
        )
        source = {k: getattr(source, k) for k in fields if hasattr(source, k)}
    if source["source_id"] != source_id:
        raise HTTPException(404, "Unknown video")
    if not source.get("available", True) or not source["total_frames"]:
        raise HTTPException(409, source.get("reason") or "Missing frames")
    if DEMO_RUN is None and source["split"] != "test":
        raise HTTPException(404, "Unknown test video")
    if not hasattr(videos, "to_frame_event") and not hasattr(schemas, "to_frame_event"):
        raise HTTPException(503, "Frame adapter is not installed")
    if DEMO_RUN and not hasattr(videos, "iter_saved_frames"):
        raise HTTPException(503, "Replay reader is not installed")
    try:
        info = await registry.start(
            source, DEMO_RUN, DEVICE, tracking.run_tracking, model
        )
    except Exception:
        log.exception("Could not start tracking")
        raise HTTPException(500, "Could not start tracking") from None
    if info is None:
        raise HTTPException(409, "Another run is active")
    return {**info, "evaluation_ious": THRESHOLDS}


@app.post(
    API + "/runs/{run_id}/stop", response_model=getattr(schemas, "EndEvent", None)
)
async def stop_run(run_id: str):
    run = lookup(run_id)
    if not run.end:
        run.stop_event.set()
        await asyncio.shield(run.task)
    return run.end


async def compute_evaluation(run, iou):
    try:
        result = await asyncio.to_thread(
            evaluation.build_evaluation, run, iou, tracking.match_frame
        )
        data = jsonable_encoder(result)
        if data["state"] not in ("ready", "unavailable"):
            raise ValueError("Expected a terminal evaluation")
        if (
            data.get("source_id", run.source_id) != run.source_id
            or data.get("iou", iou) != iou
        ):
            raise ValueError("Evaluation does not match this request")
        return dict(data, run_id=run.run_id, source_id=run.source_id, iou=iou)
    except Exception:
        log.exception("Evaluation failed for %s at IoU %s", run.run_id, iou)
        return None


@app.get(
    API + "/runs/{run_id}/evaluation",
    response_model=getattr(schemas, "EvaluationResponse", None),
    responses={
        202: {"description": "Pending"},
        503: {"description": "Shared evaluation builder is unavailable"},
    },
)
async def get_evaluation(run_id: str, response: Response, iou: float = 0.50):
    if iou not in THRESHOLDS:
        raise HTTPException(422, "Supported IoU thresholds: 0.50 and 0.75")
    run = lookup(run_id)
    response.headers["Cache-Control"] = "no-store"
    base = dict(
        run_id=run_id,
        source_id=run.source_id,
        iou=iou,
        summary=None,
        overall=None,
        by_class=[],
        series=[],
    )
    if run.status in ("stopped", "failed"):
        return dict(base, state="unavailable", reason="Incomplete tracking run")

    if run.status == "completed":
        if evaluation is None:
            raise HTTPException(503, "Evaluation builder is not installed")
        if iou not in run.evaluations:
            run.evaluations[iou] = asyncio.create_task(compute_evaluation(run, iou))
        task = run.evaluations[iou]
        if task.done():
            result = task.result()
            if result is None:
                raise HTTPException(500, "Evaluation failed")
            return result
    response.status_code = 202
    return dict(base, state="pending", reason=None)


# Serve the packaged production UI after registering API and WebSocket routes.
frontend_build = ROOT / "frontend/dist"
if (frontend_build / "index.html").is_file():
    app.mount("/", StaticFiles(directory=frontend_build, html=True), name="frontend")
