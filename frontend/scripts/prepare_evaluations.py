"""Generate box-matching fixtures only for our marked validation replays."""

import json
from pathlib import Path

from snapshots import FRONTEND, ROOT, read_csv


def overlap(a, b):
    w = max(0, min(a[2], b[2]) - max(a[0], b[0]))
    h = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    area = sum((r[2] - r[0]) * (r[3] - r[1]) for r in (a, b))
    return w * h / (area - w * h) if area > w * h else 0


def metrics(tp, fp, fn, total_iou):
    def ratio(a, b):
        return a / b if b else None

    return dict(
        tp=tp,
        fp=fp,
        fn=fn,
        precision=ratio(tp, tp + fp),
        recall=ratio(tp, tp + fn),
        f1=ratio(2 * tp, 2 * tp + fp + fn),
        mean_iou=ratio(total_iou, tp),
    )


def evaluate(run, frames, summary, threshold):
    source = run["source_id"]
    counts = [[0, 0, 0, 0.0] for _ in range(4)]
    series = []
    missing = False
    for frame in frames:
        index = frame["source_frame_index"]
        path = ROOT / f"ai/dataset/labels/val/{source}_img{index:05d}.txt"
        boxes = [[] for _ in counts]
        if path.is_file():
            for line in path.read_text().splitlines():
                if not line.strip():
                    continue
                label, x, y, w, h = map(float, line.split())
                boxes[int(label)].append(
                    (
                        (x - w / 2) * run["width"],
                        (y - h / 2) * run["height"],
                        (x + w / 2) * run["width"],
                        (y + h / 2) * run["height"],
                    )
                )
            gt = sum(map(len, boxes))
        else:
            missing = True
            gt = None
        series.append(
            dict(
                frame_index=frame["frame_index"],
                timestamp_s=frame["timestamp_s"],
                tracked_count=frame["tracked_count"],
                gt_count=gt,
            )
        )
        for obs in sorted(frame["observations"], key=lambda o: -o["confidence"]):
            if obs["track_id"] is None:
                continue
            cls = obs["class_id"]
            scores = [overlap(obs["bbox_xyxy"], box) for box in boxes[cls]]
            best = max(scores, default=0)
            if best >= threshold:
                boxes[cls].pop(scores.index(best))
                counts[cls][0] += 1
                counts[cls][3] += best
            else:
                counts[cls][1] += 1
        for row, remaining in zip(counts, boxes):
            row[2] += len(remaining)
    return dict(
        source_id=source,
        iou=threshold,
        summary=summary,
        series=series,
        state="unavailable" if missing else "ready",
        reason="Incomplete reference labels." if missing else None,
        overall=None if missing else metrics(*map(sum, zip(*counts))),
        by_class=(
            []
            if missing
            else [dict(class_id=i, **metrics(*row)) for i, row in enumerate(counts)]
        ),
    )


def prepare(entry):
    folder = FRONTEND / "public/demo" / entry["sequence"]
    if not (folder / ".local-v0").is_file():
        return
    run_path = folder / "run.json"
    run = json.loads(run_path.read_text())
    frames = json.loads((folder / "frames.json").read_text())
    source = ROOT / "outputs/tracking" / entry["v0_run"]
    summary = json.loads((source / "summary.json").read_text())
    if summary["source_id"] != run["source_id"] or summary["processed_frames"] != len(
        frames
    ):
        raise ValueError(f"Summary mismatch in {folder}")
    run["evaluation_ious"] = [0.5, 0.75]
    for threshold in run["evaluation_ious"]:
        result = evaluate(run, frames, summary, threshold)
        path = folder / f"evaluation-{threshold:.2f}.json"
        path.write_text(json.dumps(result, allow_nan=False))
        print(path.parent.name, threshold, result["overall"])
    run_path.write_text(json.dumps(run, allow_nan=False))


if __name__ == "__main__":
    for row in read_csv(ROOT / "documentation/samu_v0_v1_results.csv"):
        prepare(row)
