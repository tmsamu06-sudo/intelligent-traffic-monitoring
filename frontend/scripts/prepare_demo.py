"""Build the MVI_20062 replay and a separate test inventory. Requires PyYAML."""

import argparse
import csv
import json
import math
import shutil
from collections import defaultdict
from pathlib import Path

import yaml
from demo_evaluation import evaluate

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "ai/dataset"
OUT = ROOT / "frontend/public/demo"
SEQ = "MVI_20062"


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".json.tmp")
    temp.write_text(
        json.dumps(data, allow_nan=False, ensure_ascii=False), encoding="utf-8"
    )
    temp.replace(path)


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def rows(path):
    with path.open(encoding="utf-8", newline="") as f:
        yield from csv.DictReader(f)


def inventory(fps):
    groups = defaultdict(list)
    for path in (DATA / "images/test").glob("MVI_*_img*.jpg"):
        name, number = path.stem.rsplit("_img", 1)
        groups[name].append((int(number), path))
    if not groups:
        raise ValueError("No test images found")
    folder = OUT / "thumbnails"
    folder.mkdir(parents=True, exist_ok=True)
    items = []
    for name, files in sorted(groups.items()):
        files.sort()
        gaps = [b[0] - a[0] for a, b in zip(files, files[1:])]
        missing = sum(max(0, gap - 1) for gap in gaps)
        duplicates = gaps.count(0)
        reason = None
        if missing or duplicates:
            reason = f"Missing frames: {missing}, duplicate indices: {duplicates}"
        thumb = files[0][1]
        shutil.copyfile(thumb, folder / thumb.name)
        items.append(
            dict(
                source_id=name,
                thumbnail_url=f"/demo/thumbnails/{thumb.name}",
                total_frames=len(files),
                fps=fps,
                available=reason is None,
                reason=reason,
            )
        )
        if reason:
            print(name, reason)

    save(OUT / "test_catalog.json", items)
    print(
        "Test sequences:", len(items), "continuous:", sum(i["available"] for i in items)
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "export", type=Path, help="Completed MVI_20062 tracking directory"
    )
    parser.add_argument("--test-fps", type=float, default=25.0)
    args = parser.parse_args()
    if not math.isfinite(args.test_fps) or args.test_fps <= 0:
        parser.error("Invalid test FPS")
    folder = args.export
    meta = read(folder / "run_metadata.json")
    summary = read(folder / "summary.json")
    src = meta["source"]
    if (
        src["source_id"] != SEQ
        or summary["source_id"] != SEQ
        or meta["status"] != "completed"
        or meta["partial"] is not False
    ):
        raise ValueError("Expected a complete MVI_20062 export")
    fps = src["fps"]
    names = yaml.safe_load((DATA / "data.yaml").read_text(encoding="utf-8"))["names"]
    frames, images = [], []
    for row in rows(folder / "frames.csv"):
        i = int(row["frame_index"])
        original = int(row["source_frame_index"])
        t = float(row["timestamp_s"])
        if (
            row["source_id"] != SEQ
            or i != len(frames) + 1
            or not math.isclose(t, (i - 1) / fps, abs_tol=1e-6)
        ):
            raise ValueError(f"Invalid frame {i}")
        image = DATA / "images/val" / f"{SEQ}_img{original:05d}.jpg"
        if not image.is_file():
            raise FileNotFoundError(image)
        images.append(image)
        frames.append(
            dict(
                source_id=SEQ,
                frame_index=i,
                source_frame_index=original,
                timestamp_s=t,
                image_url=f"/demo/{SEQ}/{image.name}",
                tracked_count=int(row["tracked_count"]),
                observations=[],
            )
        )
    if len(frames) != src["total_frames"] or len(frames) < 30:
        raise ValueError("Incomplete frame list")
    seen = set()
    for row in rows(folder / "tracks.csv"):
        i, tid, cls = (int(row[k]) for k in ("frame_index", "track_id", "class_id"))
        if (
            row["source_id"] != SEQ
            or not 1 <= i <= len(frames)
            or tid <= 0
            or (i, tid) in seen
            or cls not in range(4)
            or int(row["source_frame_index"]) != frames[i - 1]["source_frame_index"]
        ):
            raise ValueError(f"Invalid track {tid} at frame {i}")
        seen.add((i, tid))
        frames[i - 1]["observations"].append(
            dict(
                track_id=tid,
                class_id=cls,
                class_name=names[cls],
                confidence=float(row["confidence"]),
                bbox_xyxy=[float(row[k]) for k in ("x1", "y1", "x2", "y2")],
            )
        )
    if (
        any(len(f["observations"]) != f["tracked_count"] for f in frames)
        or len(seen) != summary["tracked_observations"]
        or len({tid for _, tid in seen}) != summary["distinct_track_ids"]
        or max(f["tracked_count"] for f in frames) != summary["max_simultaneous_tracks"]
        or len(frames) != summary["processed_frames"]
    ):
        raise ValueError("CSV counts disagree with summary")
    target = OUT / SEQ
    target.mkdir(parents=True, exist_ok=True)
    for image in images:
        shutil.copyfile(image, target / image.name)
    run = {k: src[k] for k in ("source_id", "width", "height", "fps", "total_frames")}
    run.update(
        run_id=meta["run_id"],
        model_name="YOLO11",
        tracker_name=meta["tracker"]["name"],
        mode="replay",
        evaluation_ious=[0.5, 0.75],
    )
    save(target / "run.json", run)
    save(target / "frames.json", frames)
    save(target / "summary.json", summary)
    for threshold in run["evaluation_ious"]:
        save(
            target / f"evaluation-{threshold:.2f}.json",
            evaluate(run, frames, summary, DATA / "labels/val", threshold),
        )
    sample = frames[29]
    tracks = [
        dict(
            frame=f["frame_index"],
            id=o["track_id"],
            box=o["bbox_xyxy"],
            label=o["class_name"],
            score=o["confidence"],
        )
        for f in frames[:30]
        for o in f["observations"]
    ]
    snapshot = dict(
        id=SEQ,
        image=sample["image_url"],
        fps=fps,
        width=src["width"],
        height=src["height"],
        counts=[f["tracked_count"] for f in frames],
        tracks=tracks,
        summary=summary,
    )
    save(
        OUT / "catalog.json",
        [
            dict(
                source_id=SEQ,
                thumbnail_url=sample["image_url"],
                fps=fps,
                total_frames=len(frames),
                available=True,
                reason=None,
                snapshot=snapshot,
            )
        ],
    )

    save(
        OUT / "fixtures.json",
        dict(
            first_two=frames[:2],
            synthetic_empty_test_only={
                **frames[2],
                "tracked_count": 0,
                "observations": [],
            },
        ),
    )
    print("Replay:", SEQ, len(frames), "frames,", len(seen), "observations")
    print("Frame 30:", sample["timestamp_s"], "s,", sample["tracked_count"], "tracks")
    inventory(args.test_fps)


if __name__ == "__main__":
    main()
