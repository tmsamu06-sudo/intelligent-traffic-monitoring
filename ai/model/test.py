"""Paired detector evaluation. Run with python -m ai.model.test from the project root."""
import csv
import hashlib
import json
import shutil
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

import torch
import yaml
from PIL import Image
from ultralytics import YOLO, __version__

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from backend.evaluation import read_labels, scores
from backend.tracking import match_frame

ROOT = Path(__file__).resolve().parents[2]
SAMPLES = ROOT / "documentation/detector_v0_v1_test_samples.csv"
NAMES = ["car", "bus", "van", "others"]


def write_table(path, rows):
    with path.open("x", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main():
    with SAMPLES.open(encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    sources = {row["source_id"] for row in rows}
    if len(sources) != len(rows) or len(rows) < 20:
        raise ValueError("Expected at least 20 distinct sequences")
    output = ROOT / "outputs/model_comparison" / datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    output.mkdir(parents=True)
    labels = []
    images = []
    for split in ("train", "val"):
        if any(p.name.split("_img")[0] in sources for p in (ROOT / "ai/dataset/images" / split).glob("*.jpg")):
            raise ValueError("A test sequence also appears in training or validation")
    for row in rows:
        for kind, key in (("images", "image"), ("labels", "label")):
            path = ROOT / row[key]
            if path.parent != ROOT / "ai/dataset" / kind / "test" or not path.stem.startswith(row["source_id"] + "_img"):
                raise ValueError(f"Invalid test path: {path}")
            dest = output / kind / "test" / path.name
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, dest)
        image = output / "images/test" / Path(row["image"]).name
        if image.stem != dest.stem:
            raise ValueError("Image and label names differ")
        with Image.open(image) as im:
            boxes = read_labels(dest, *im.size)
        if boxes is None:
            raise ValueError(f"Invalid labels: {dest}")
        counts = Counter(box["class_id"] for box in boxes)
        if any(counts[i] != int(row["gt_" + n]) for i, n in enumerate(NAMES)):
            raise ValueError(f"Manifest does not match labels: {dest}")
        images.append(image)
        labels.append(boxes)

    data = output / "data.yaml"
    data.write_text(yaml.safe_dump(dict(path=str(output), train="images/test", val="images/test", test="images/test", names=NAMES)))
    device = "0" if torch.cuda.is_available() else "cpu"
    settings = dict(imgsz=640, device=device, iou=0.70, batch=1, half=False, rect=True, verbose=False)
    summary = []
    cases = [dict(sample_id=r["sample_id"], source_id=r["source_id"], image=r["image"], label=r["label"],
                  expected_counts=[int(r["gt_" + n]) for n in NAMES]) for r in rows]
    for version, folder in (("v0", "yolo11_detector"), ("v1", "yolo11_detector_v1")):
        weights = ROOT / "ai/model/runs/detect" / folder / "weights/best.pt"
        model = YOLO(weights)
        if list(model.names.values()) != NAMES:
            raise ValueError("Unexpected detector classes")
        ap = model.val(data=str(data), split="test", conf=0.001, workers=0, plots=False,
                       project=str(output), name=version, **settings).box
        totals = Counter()
        count_errors = []
        with (output / f"{version}_boxes.jsonl").open("x") as raw:
            for case, path, gt in zip(cases, images, labels):
                result = model.predict(str(path), conf=0.25, **settings)[0]
                predictions = [dict(class_id=int(cls), confidence=conf, bbox_xyxy=xy)
                               for cls, conf, xy in zip(result.boxes.cls.tolist(), result.boxes.conf.tolist(), result.boxes.xyxy.tolist())]
                raw.write(json.dumps(dict(sample_id=case["sample_id"], predictions=predictions)) + "\n")
                matched = match_frame(predictions, gt, 0.50)
                for stats in matched.values():
                    totals.update(stats)
                counts = Counter(p["class_id"] for p in predictions)
                observed = [counts[i] for i in range(4)]
                delta = [a - b for a, b in zip(observed, case["expected_counts"])]
                case[version + "_counts"] = observed
                case[version + "_minus_gt"] = delta
                case[version + "_exact"] = not any(delta)
                case[version + "_fp"] = sum(s["fp"] for s in matched.values())
                case[version + "_fn"] = sum(s["fn"] for s in matched.values())
                count_errors.append(abs(sum(delta)))
        summary.append(dict(model=version, sha256=hashlib.sha256(weights.read_bytes()).hexdigest(),
                            device=device, ultralytics=__version__, **scores(**totals),
                            map50=ap.map50, map50_95=ap.map, exact=sum(c[version+"_exact"] for c in cases),
                            count_mae=sum(count_errors)/len(cases)))
    for c in cases:
        c["difference_v1_minus_v0"] = [b-a for a,b in zip(c["v0_counts"], c["v1_counts"])]
        c["rule"] = "Exact count in all four classes"
        c["scenario"] = "Dense traffic" if sum(c["expected_counts"]) >= 15 else "Traffic surveillance"
    write_table(output / "cases.csv", cases)
    write_table(output / "summary.csv", summary)
    print(output)


if __name__ == "__main__":
    main()
