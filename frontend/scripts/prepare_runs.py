import json
import shutil
from pathlib import Path

from snapshots import FRONTEND, ROOT, read_csv

DEMO = FRONTEND / "public/demo"
LABELS = ("car", "bus", "van", "others")


def prepare(row):
    seq = row["sequence"]
    src = ROOT / "outputs/tracking" / row["v0_run"]
    if not src.is_dir():
        return
    meta = json.loads((src / "run_metadata.json").read_text(encoding="utf-8"))
    if meta["status"] != "completed" or meta["source"]["source_id"] != seq:
        raise ValueError(f"Invalid export for {seq}")
    target = DEMO / seq
    if target.exists() and not (target / ".local-v0").exists():
        print("Keeping existing demo", seq)
        return
    run = {
        k: meta["source"][k]
        for k in ("source_id", "width", "height", "fps", "total_frames")
    }
    run.update(model_name="YOLO11n", tracker_name="ByteTrack", mode="replay")
    frames = []
    images = []
    for f in read_csv(src / "frames.csv"):
        i = int(f["frame_index"])
        original = int(f["source_frame_index"])
        image = ROOT / f"ai/dataset/images/val/{seq}_img{original:05d}.jpg"
        if not image.is_file():
            print("Skipping missing images for", seq)
            return
        images.append(image)
        frames.append(
            dict(
                source_id=seq,
                frame_index=i,
                source_frame_index=original,
                timestamp_s=float(f["timestamp_s"]),
                tracked_count=int(f["tracked_count"]),
                image_url=f"/demo/{seq}/{image.name}",
                observations=[],
            )
        )
    for r in read_csv(src / "tracks.csv"):
        frame = frames[int(r["frame_index"]) - 1]
        cls = int(r["class_id"])
        frame["observations"].append(
            dict(
                track_id=int(r["track_id"]),
                class_id=cls,
                class_name=LABELS[cls],
                confidence=float(r["confidence"]),
                bbox_xyxy=[float(r[k]) for k in ("x1", "y1", "x2", "y2")],
            )
        )
    if len(frames) != run["total_frames"] or any(
        f["frame_index"] != i or len(f["observations"]) != f["tracked_count"]
        for i, f in enumerate(frames, 1)
    ):
        raise ValueError(f"Inconsistent frame export for {seq}")
    target.mkdir(parents=True, exist_ok=True)
    (target / ".local-v0").touch()
    for image in images:
        shutil.copyfile(image, target / image.name)
    for name, data in (("run", run), ("frames", frames)):
        (target / f"{name}.json").write_text(
            json.dumps(data, allow_nan=False), encoding="utf-8"
        )
    print(seq, len(frames), "frames")


if __name__ == "__main__":
    for entry in read_csv(ROOT / "documentation/samu_v0_v1_results.csv"):
        prepare(entry)
