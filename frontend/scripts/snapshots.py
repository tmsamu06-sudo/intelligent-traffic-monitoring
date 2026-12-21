import csv
import json
import shutil
from pathlib import Path

FRONTEND = Path(__file__).resolve().parents[1]
ROOT = FRONTEND.parent
OUT = FRONTEND / "public/snapshots"


def read_csv(path):
    with path.open(newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))


def snapshot(row):
    run = ROOT / "outputs/tracking" / row["v0_run"]
    if not run.is_dir():
        return None
    seq = row["sequence"]
    meta = json.loads((run / "run_metadata.json").read_text(encoding="utf-8"))
    source = meta["source"]
    frames = read_csv(run / "frames.csv")
    frame = frames[29]
    assert source["source_id"] == seq and frame["frame_index"] == "30"
    index = int(frame["source_frame_index"])
    image = ROOT / f"ai/dataset/images/val/{seq}_img{index:05d}.jpg"
    if not image.is_file():
        return None
    tracks = []
    for r in read_csv(run / "tracks.csv"):
        i = int(r["frame_index"])
        if i > 30:
            break
        box = [float(r[k]) for k in ("x1", "y1", "x2", "y2")]
        tracks.append(
            dict(
                frame=i,
                id=int(r["track_id"]),
                box=box,
                label=("car", "bus", "van", "others")[int(r["class_id"])],
                score=float(r["confidence"]),
            )
        )
    assert sum(t["frame"] == 30 for t in tracks) == int(frame["tracked_count"])
    shutil.copyfile(image, OUT / image.name)
    return dict(
        id=seq,
        image="/snapshots/" + image.name,
        fps=source["fps"],
        width=source["width"],
        height=source["height"],
        tracks=tracks,
        counts=[int(r["tracked_count"]) for r in frames],
        summary=json.loads((run / "summary.json").read_text(encoding="utf-8")),
    )


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    runs = read_csv(ROOT / "documentation/samu_v0_v1_results.csv")
    data = [item for row in runs if (item := snapshot(row))]
    (OUT / "index.json").write_text(json.dumps(data, allow_nan=False), encoding="utf-8")
    print(f"Prepared {len(data)} validation snapshots in {OUT}")
