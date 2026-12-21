import asyncio
import logging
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
    status: str = "running"
    stop_event: Event = field(default_factory=Event)
    messages: list = field(default_factory=list)
    changed: asyncio.Event = field(default_factory=asyncio.Event)
    task: asyncio.Task | None = None
    end: dict | None = None

    @property
    def source_id(self):
        return self.source["source_id"]

    @property
    def split(self):
        return self.source["split"]

    def info(self):
        fields = ("source_id", "width", "height", "fps", "total_frames")
        return dict(run_id=self.run_id, mode=self.mode, model_name="YOLO11n",
                    tracker_name="ByteTrack", **{k: self.source[k] for k in fields})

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

    async def start(self, source, demo_run, device, worker):
        async with self.lock:
            if self.active is not None:
                return None
            run = await asyncio.to_thread(allocate, source, demo_run, device)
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
        run.end = dict(type="end", run_id=run.run_id, status=status,
                       partial=status != "completed", error=error)
        run.publish(run.end)
        self.active = None
