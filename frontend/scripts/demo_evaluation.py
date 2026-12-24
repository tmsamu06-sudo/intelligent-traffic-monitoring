"""Offline box matching for the validation replay only."""


def references(path, width, height):
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeError):
        return None
    boxes = []
    for line in lines:
        if not line.strip():
            continue
        try:
            label, x, y, w, h = map(float, line.split())
        except ValueError:
            return None
        if (
            label in range(4)
            and 0 <= x <= 1
            and 0 <= y <= 1
            and 0 < w <= 1
            and 0 < h <= 1
        ):
            boxes.append(
                (
                    int(label),
                    [
                        (x - w / 2) * width,
                        (y - h / 2) * height,
                        (x + w / 2) * width,
                        (y + h / 2) * height,
                    ],
                )
            )
        else:
            return None
    return boxes


def overlap(a, b):
    def area(box):
        return (box[2] - box[0]) * (box[3] - box[1])

    intersection = 1
    for i in (0, 1):
        intersection *= max(0, min(a[i + 2], b[i + 2]) - max(a[i], b[i]))
    return intersection / (area(a) + area(b) - intersection)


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


def evaluate(run, frames, summary, labels, threshold=0.5):
    counts = [[0, 0, 0, 0.0] for _ in range(4)]
    series = []
    for frame in frames:
        path = labels / f"{run['source_id']}_img{frame['source_frame_index']:05d}.txt"
        free = references(path, run["width"], run["height"])
        point = {
            key: frame[key] for key in ("frame_index", "timestamp_s", "tracked_count")
        }
        series.append(dict(point, gt_count=None if free is None else len(free)))
        if free is None:
            continue
        for obs in sorted(frame["observations"], key=lambda o: -o["confidence"]):
            cls = obs["class_id"]
            candidates = (
                (overlap(obs["bbox_xyxy"], box), i)
                for i, (label, box) in enumerate(free)
                if label == cls
            )
            score, index = max(candidates, default=(0, None))
            if score >= threshold:
                free.pop(index)
                counts[cls][0] += 1
                counts[cls][3] += score
            else:
                counts[cls][1] += 1
        for cls, _ in free:
            counts[cls][2] += 1
    missing = any(p["gt_count"] is None for p in series)
    return dict(
        run_id=run["run_id"],
        source_id=run["source_id"],
        iou=threshold,
        series=series,
        summary=summary,
        state="unavailable" if missing else "ready",
        reason="Incomplete reference labels." if missing else None,
        overall=None if missing else metrics(*map(sum, zip(*counts))),
        by_class=(
            []
            if missing
            else [dict(class_id=i, **metrics(*row)) for i, row in enumerate(counts)]
        ),
    )
