import logging
import os
import sys
from importlib import import_module
from pathlib import Path

from fastapi import FastAPI

ROOT = Path(__file__).resolve().parents[1]
_demo = os.getenv("DEMO_RUN", "").strip()
DEMO_RUN = (ROOT / _demo).resolve() if _demo else None
DEVICE = os.getenv("TRACKING_DEVICE", "mps" if sys.platform == "darwin" else "0")
API = "/api"
log = logging.getLogger("uvicorn.error")


def optional_module(name):
    # Allow the run controller to start while the shared modules are developed.
    try:
        return import_module(f"backend.{name}")
    except ModuleNotFoundError as exc:
        if exc.name != f"backend.{name}":
            raise
        log.warning("backend.%s is not installed", name)
        return None


app = FastAPI(title="Traffic Monitor")
app.state.demo_run = DEMO_RUN
app.state.device = DEVICE
videos = optional_module("videos")
if videos is not None:
    app.include_router(videos.router, prefix=API)
