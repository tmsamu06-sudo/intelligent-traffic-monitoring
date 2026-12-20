"""Compare Samu's five V0/V1 validation pairs and screen the step 7B cases."""

import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path

from .evaluation import validate_tracking_outputs

SEQUENCES = ("MVI_20062", "MVI_20064", "MVI_39801", "MVI_39861", "MVI_40141")


def read_run(root, sequence):
    runs = sorted(root.glob(sequence + "_*"))
    if len(runs) != 1:
        raise ValueError(f"{root}: expected one run for {sequence}, found {len(runs)}")
    run = runs[0]
    report = validate_tracking_outputs(run)
    meta = json.loads((run / "run_metadata.json").read_text(encoding="utf-8"))
    summary = json.loads((run / "summary.json").read_text(encoding="utf-8"))
    if (
        report["source_id"] != sequence
        or meta["status"] != "completed"
        or meta["run_id"] != run.name
    ):
        raise ValueError(f"Wrong or incomplete run: {run}")
    frames = {}
    with (run / "frames.csv").open(newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            frames[int(row["frame_index"])] = row["source_frame_index"]
    tracks = defaultdict(dict)
    with (run / "tracks.csv").open(newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            tracks[int(row["frame_index"])][int(row["track_id"])] = tuple(
                float(row[k]) for k in ("x1", "y1", "x2", "y2")
            )
    return meta, summary, frames, tracks


def check_pair(a, b):
    for key in ("source", "environment"):
        if a[key] != b[key]:
            raise ValueError(f"Different {key}")
    if a["model"]["sha256"] != b["model"]["sha256"]:
        raise ValueError("Different model weights")
    for key, ignore in (("settings", "output_dir"), ("options", "show")):
        if {**a[key], ignore: None} != {**b[key], ignore: None}:
            raise ValueError(f"Different {key}")
    v0, v1 = (m["tracker"]["parameters"] for m in (a, b))
    if (
        v0["tracker_type"] != "bytetrack"
        or v0["track_buffer"] != 30
        or v1 != {**v0, "track_buffer": 60}
    ):
        raise ValueError("Expected only a ByteTrack buffer change from 30 to 60")


def iou(a, b):
    overlap = max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(
        0, min(a[3], b[3]) - max(a[1], b[1])
    )
    area = sum((box[2] - box[0]) * (box[3] - box[1]) for box in (a, b))
    return overlap / (area - overlap)


def match(box, tracks):
    hits = [tid for tid, other in tracks.items() if iou(box, other) >= 0.5]
    if len(hits) == 1:
        return hits[0]
    return "ambiguous" if hits else "missing"


def screen(case, old, new):
    i, j = int(case["last_frame"]), int(case["first_frame"])
    left = match(old[i][int(case["old_id"])], new[i])
    right = match(old[j][int(case["new_id"])], new[j])
    result, gap, resume = "unresolved", "", ""
    if isinstance(left, int) and isinstance(right, int):
        result = "same_id" if left == right else "different_ids"
        if left == right:
            resume = next(t for t in range(i + 1, j + 1) if left in new[t])
            gap = resume - i - 1
    return dict(
        case_id=case["case_id"],
        v0_run=case["run_id"],
        v0_old=case["old_id"],
        v0_new=case["new_id"],
        frame_a=i,
        frame_b=j,
        v0_missing_frames=j - i - 1,
        v1_id_a=left,
        v1_id_b=right,
        endpoint_result=result,
        v1_next_frame=resume,
        v1_initial_gap=gap,
    )


def write_csv(path, rows):
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--v0", type=Path, default=Path("outputs/tracking"))
    parser.add_argument("--v1", type=Path, default=Path("outputs/tracking_v1"))
    parser.add_argument("--docs", type=Path, default=Path("documentation"))
    args = parser.parse_args()
    with (args.docs / "bytetrack_v0_candidates.csv").open(
        newline="", encoding="utf-8"
    ) as f:
        cases = list(csv.DictReader(f))
    rows, checks = [], []
    for seq in SEQUENCES:
        a, x, fa, old = read_run(args.v0, seq)
        b, y, fb, new = read_run(args.v1, seq)
        check_pair(a, b)
        if fa != fb:
            raise ValueError(f"{seq}: source frames differ")
        row = dict(sequence=seq, frames=len(fa), v0_run=a["run_id"], v1_run=b["run_id"])
        for label, key in (
            ("ids", "distinct_track_ids"),
            ("observations", "tracked_observations"),
            ("empty", "frames_without_tracks"),
        ):
            row["v0_" + label] = x[key]
            row["v1_" + label] = y[key]
            row["delta_" + label] = y[key] - x[key]
        for version, m, s in (("v0", a, x), ("v1", b, y)):
            row[version + "_preview"] = m["options"]["show"]
            row[version + "_avg_ms"] = round(s["average_processing_ms"], 3)
            row[version + "_elapsed_s"] = round(m["execution"]["elapsed_seconds"], 3)
        if a["options"]["show"] != b["options"]["show"]:
            print(seq, "preview differs, avoid speed comparisons")
        rows.append(row)
        for case in cases:
            if case["run_id"] == a["run_id"]:
                checks.append({**screen(case, old, new), "v1_run": b["run_id"]})
    if not checks or len(checks) != len(cases):
        raise ValueError("Missing or unmatched V0 cases")
    write_csv(args.docs / "samu_v0_v1_results.csv", rows)
    write_csv(args.docs / "samu_v0_v1_cases.csv", checks)
    for key in ("ids", "observations", "empty"):
        print(
            key,
            *(sum(row[v + "_" + key] for row in rows) for v in ("v0", "v1", "delta")),
        )


if __name__ == "__main__":
    main()
