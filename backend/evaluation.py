"""Aggregate frame-level box matching without inventing missing references."""

from pathlib import Path

from . import videos
from .schemas import ClassMetrics, EvaluationResponse, Metrics, SeriesPoint, Summary


def read_labels(path: Path, width: int, height: int):
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeError):
        return None
    labels = []
    for line in lines:
        if not line.strip():
            continue
        try:
            cls, cx, cy, w, h = map(float, line.split())
        except ValueError:
            return None
        if not (
            cls in range(4)
            and 0 <= cx <= 1
            and 0 <= cy <= 1
            and 0 < w <= 1
            and 0 < h <= 1
        ):
            return None
        labels.append(
            dict(
                class_id=int(cls),
                bbox_xyxy=[
                    (cx - w / 2) * width,
                    (cy - h / 2) * height,
                    (cx + w / 2) * width,
                    (cy + h / 2) * height,
                ],
            )
        )
    return labels


def scores(tp, fp, fn, iou_sum):
    def ratio(value, denominator):
        return value / denominator if denominator else None

    return dict(
        tp=tp,
        fp=fp,
        fn=fn,
        precision=ratio(tp, tp + fp),
        recall=ratio(tp, tp + fn),
        f1=ratio(2 * tp, 2 * tp + fp + fn),
        mean_iou=ratio(iou_sum, tp),
    )


def build_evaluation(run, iou, match_frame):
    if iou not in (0.50, 0.75):
        raise ValueError("Unsupported IoU")
    info = dict(run_id=run.run_id, source_id=run.source_id, iou=iou)
    raw = videos.read_json(run.run_dir / "summary.json")
    summary = Summary(**{key: raw[key] for key in Summary.model_fields})
    if (
        raw["source_id"] != run.source_id
        or raw["processed_frames"] != run.source["total_frames"]
        or raw["status"] != "completed"
        or raw["partial"] is not False
    ):
        raise ValueError("Expected matching completed summary")

    totals = [dict(tp=0, fp=0, fn=0, iou_sum=0.0) for _ in range(4)]
    series = []
    ids = set()
    for frame in videos.iter_saved_frames(run.run_dir, run.source):
        i = frame["frame_index"]
        image = run.source["frame_files"][i - 1][1]
        path = videos.DATA / "labels" / run.split / (image.stem + ".txt")
        labels = read_labels(path, run.source["width"], run.source["height"])
        series.append(
            SeriesPoint(
                frame_index=i,
                timestamp_s=frame["timestamp_s"],
                tracked_count=frame["tracked_count"],
                gt_count=None if labels is None else len(labels),
            )
        )
        ids.update(o["track_id"] for o in frame["observations"])
        if labels is None:
            continue
        counts = match_frame(frame["observations"], labels, iou)
        for cls, total in enumerate(totals):
            for key in total:
                total[key] += counts[cls][key]

    if (
        sum(p.tracked_count for p in series) != summary.tracked_observations
        or max(p.tracked_count for p in series) != summary.max_simultaneous_tracks
        or len(ids) != summary.distinct_track_ids
    ):
        raise ValueError("Summary disagrees with tracked observations")
    if any(p.gt_count is None for p in series):
        return EvaluationResponse(
            **info,
            state="unavailable",
            summary=summary,
            series=series,
            overall=None,
            by_class=[],
            reason="Missing or invalid reference labels."
        )
    overall = {key: sum(row[key] for row in totals) for key in totals[0]}
    return EvaluationResponse(
        **info,
        state="ready",
        summary=summary,
        series=series,
        overall=Metrics(**scores(**overall)),
        reason=None,
        by_class=[
            ClassMetrics(class_id=i, **scores(**row)) for i, row in enumerate(totals)
        ]
    )
