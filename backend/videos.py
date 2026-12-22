import csv
import json
import math
import os
import re
from collections import defaultdict
from functools import lru_cache
from io import BytesIO
from pathlib import Path

import yaml
from fastapi import APIRouter, HTTPException, Response
from fastapi.responses import FileResponse
from PIL import Image

from .schemas import CLASSES, FrameEvent, Observation, VideoItem

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "ai/dataset"
IMAGE = re.compile(r"(MVI_\d+)_img(\d+)\.jpg")
router = APIRouter(prefix="/videos", tags=["videos"])


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def saved_source(folder):
    meta = read_json(folder / "run_metadata.json")
    src = meta["source"]
    if (
        meta["status"] != "completed"
        or meta["partial"] is not False
        or meta["execution"]["processed_frames"] != src["total_frames"]
        or not re.fullmatch(r"MVI_\d+", src["source_id"])
        or src["total_frames"] <= 0
    ):
        raise ValueError("Expected a complete image sequence")
    parts = src["path"].replace("\\", "/").split("/")
    split = parts[-2] if len(parts) >= 2 else ""
    if split not in ("test", "val"):
        raise ValueError("Unknown image split")
    return src, split


def preview(files):
    for _, path in files:
        try:
            with Image.open(path) as image:
                size = image.size
                image.thumbnail((320, 180))
                with BytesIO() as buffer:
                    image.convert("RGB").save(buffer, "JPEG", quality=82)
                    return size[0], size[1], buffer.getvalue()
        except OSError:
            continue
    return 0, 0, None


@lru_cache(maxsize=2)
def catalog(folder=None):
    saved, split = saved_source(folder) if folder else (None, "test")
    directory = DATA / "images" / split
    groups = defaultdict(list)
    for path in directory.iterdir():
        match = IMAGE.fullmatch(path.name)
        if match and (not saved or match[1] == saved["source_id"]):
            groups[match[1]].append((int(match[2]), path))
    sources = {}
    for name, files in sorted(groups.items()):
        files.sort()
        width, height, thumbnail = preview(files)
        reason = None
        if any(b[0] != a[0] + 1 for a, b in zip(files, files[1:])):
            reason = "Missing frames"
        elif not thumbnail or not width:
            reason = "Unreadable images"
        elif saved and (width, height, len(files)) != (
            saved["width"],
            saved["height"],
            saved["total_frames"],
        ):
            reason = "Replay does not match local images"
        sources[name] = dict(
            source_id=name,
            first_image=files[0][1],
            frame_files=tuple(files),
            width=width,
            height=height,
            fps=saved["fps"] if saved else 25,
            total_frames=len(files),
            split=split,
            thumbnail=thumbnail,
            available=reason is None,
            reason=reason,
        )
    if saved and not sources:
        raise ValueError("Missing local replay images")
    return sources


def current_catalog():
    demo = os.getenv("DEMO_RUN", "").strip()
    return catalog((ROOT / demo).resolve() if demo else None)


def resolve_source(source_id):
    source = current_catalog()[source_id]
    if not source["available"]:
        raise HTTPException(409, source["reason"])
    return {key: value for key, value in source.items() if key != "thumbnail"}


@router.get("", response_model=list[VideoItem])
def list_videos(split: str = "test"):
    if split != "test":
        raise HTTPException(422, "Only the test video split is supported")
    sources = current_catalog()
    if sources and any(source["split"] != "test" for source in sources.values()):
        raise HTTPException(409, "The test split is unavailable")
    return [
        VideoItem(
            source_id=name,
            thumbnail_url=f"/api/videos/{name}/thumbnail",
            fps=s["fps"],
            total_frames=s["total_frames"],
            available=s["available"],
            reason=s["reason"],
        )
        for name, s in sources.items()
    ]


@router.get("/{source_id}/thumbnail")
def thumbnail(source_id: str):
    source = current_catalog().get(source_id)
    if not source or not source["thumbnail"]:
        raise HTTPException(404, "Thumbnail not found")
    return Response(source["thumbnail"], media_type="image/jpeg")


@router.get("/{source_id}/frames/{index}")
def frame(source_id: str, index: int):
    try:
        source = resolve_source(source_id)
    except KeyError:
        raise HTTPException(404, "Unknown video") from None
    if not 1 <= index <= source["total_frames"]:
        raise HTTPException(404, "Frame not found")
    _, path = source["frame_files"][index - 1]
    if not path.is_file():
        raise HTTPException(404, "Frame not found")
    return FileResponse(path, media_type="image/jpeg")


def to_frame_event(run_id, packet):
    source, index = packet["source_id"], packet["frame_index"]
    observations = [Observation.model_validate(o) for o in packet["observations"]]
    return FrameEvent(
        run_id=run_id,
        source_id=source,
        frame_index=index,
        source_frame_index=packet["source_frame_index"],
        timestamp_s=packet["timestamp_s"],
        observations=observations,
        tracked_count=sum(o.track_id is not None for o in observations),
        image_url=f"/api/videos/{source}/frames/{index}",
    )


def rows(path):
    with path.open(encoding="utf-8", newline="") as stream:
        yield from csv.DictReader(stream)


def iter_saved_frames(run_dir, source=None):
    folder = Path(run_dir).resolve()
    src, split = saved_source(folder)
    name = src["source_id"]
    if source is None:
        source = catalog(folder)[name]
    keys = ("source_id", "width", "height", "total_frames", "fps")
    if (
        not source["available"]
        or source["split"] != split
        or any(src[k] != source[k] for k in keys)
    ):
        raise ValueError("Replay source mismatch")
    names = yaml.safe_load((DATA / "data.yaml").read_text(encoding="utf-8"))["names"]
    if tuple(names[i] for i in range(4)) != CLASSES:
        raise ValueError("Unexpected dataset class order")
    tracks = defaultdict(list)
    files = source["frame_files"]
    for row in rows(folder / "tracks.csv"):
        i = int(row["frame_index"])
        cls = int(row["class_id"])
        if (
            row["source_id"] != name
            or not 1 <= i <= len(files)
            or cls not in range(4)
            or int(row["source_frame_index"]) != files[i - 1][0]
        ):
            raise ValueError("Track does not match an image")
        obs = Observation(
            track_id=int(row["track_id"]),
            class_id=cls,
            class_name=names[cls],
            confidence=float(row["confidence"]),
            bbox_xyxy=[float(row[k]) for k in ("x1", "y1", "x2", "y2")],
        )
        tracks[i].append(obs.model_dump(mode="json"))
    for i, (row, (original, _)) in enumerate(
        zip(rows(folder / "frames.csv"), files, strict=True), 1
    ):
        observations = tracks.pop(i, [])
        count = int(row["tracked_count"])
        timestamp = float(row["timestamp_s"])
        if (
            row["source_id"] != name
            or int(row["frame_index"]) != i
            or int(row["source_frame_index"]) != original
            or not math.isclose(timestamp, (i - 1) / src["fps"], abs_tol=1e-6)
            or len(observations) != count
            or len({o["track_id"] for o in observations}) != count
        ):
            raise ValueError(f"Inconsistent replay frame {i}")
        yield dict(
            source_id=name,
            frame_index=i,
            source_frame_index=original,
            timestamp_s=timestamp,
            tracked_count=count,
            observations=observations,
        )
