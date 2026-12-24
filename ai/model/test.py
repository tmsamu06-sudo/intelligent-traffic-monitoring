"""Compare the project's V0 and V1 YOLO11n checkpoints on fixed test samples."""
import csv
from pathlib import Path

import torch
import yaml
from ultralytics import YOLO

ROOT = Path(__file__).resolve().parents[2]
V0 = ROOT / "ai/model/runs/detect/yolo11_detector/weights/best.pt"
V1 = ROOT / "ai/model/runs/detect/yolo11_detector_v1/weights/best.pt"
SAMPLES = ROOT / "documentation/detector_v0_v1_test_samples.csv"
OUTPUT = ROOT / "outputs/model_comparison"
NAMES = {0: "car", 1: "bus", 2: "van", 3: "others"}


def main():
    for path in (V0, V1, SAMPLES):
        if not path.is_file():
            raise FileNotFoundError(f"Required file not found: {path}")

    with SAMPLES.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    if len(rows) < 20:
        raise ValueError("The fixed test manifest must contain at least 20 samples")
    images = [ROOT / row["image"] for row in rows]
    if any(not p.is_file() for p in images):
        raise FileNotFoundError("One or more test images are missing")

    OUTPUT.mkdir(parents=True, exist_ok=True)
    image_list = OUTPUT / "test_images.txt"
    image_list.write_text("\n".join(str(p) for p in images) + "\n", encoding="utf-8")
    data = OUTPUT / "test_data.yaml"
    data.write_text(
        yaml.safe_dump(
            {
                "path": str(ROOT / "ai/dataset"),
                "train": str(image_list),
                "val": str(image_list),
                "test": str(image_list),
                "names": NAMES,
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )

    device = "0" if torch.cuda.is_available() else (
        "mps" if getattr(torch.backends, "mps", None) and torch.backends.mps.is_available() else "cpu"
    )
    print(f"Comparing {len(rows)} fixed test images on {device}.")
    summary = []
    predictions_by_model = {}
    for name, weights in (("v0", V0), ("v1", V1)):
        model = YOLO(str(weights))
        metrics = model.val(
            data=str(data), split="test", imgsz=640, device=device,
            project=str(OUTPUT), name=f"{name}_validation", exist_ok=True,
            plots=True, verbose=False,
        )
        results = model.predict(
            source=[str(p) for p in images], imgsz=640, conf=0.25, iou=0.70,
            device=device, verbose=False,
        )
        predicted = []
        for result in results:
            counts = [0, 0, 0, 0]
            if result.boxes is not None:
                for class_id in result.boxes.cls.cpu().numpy().astype(int):
                    if 0 <= class_id < 4:
                        counts[class_id] += 1
            predicted.append(counts)
        predictions_by_model[name] = predicted
        box = metrics.box
        summary.append({
            "model": name,
            "precision": box.mp,
            "recall": box.mr,
            "mAP50": box.map50,
            "mAP50-95": box.map,
        })
        print(f"{name.upper()}: P={box.mp:.4f}, R={box.mr:.4f}, "
              f"mAP50={box.map50:.4f}, mAP50-95={box.map:.4f}")

    fields = list(rows[0].keys())
    with SAMPLES.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    for i, row in enumerate(rows):
        gt = [int(row[f"gt_{name}"]) for name in NAMES.values()]
        for model_name in ("v0", "v1"):
            predicted = predictions_by_model[model_name][i]
            for class_id, class_name in NAMES.items():
                row[f"{model_name}_{class_name}"] = predicted[class_id]
            row[f"exact_count_{model_name}"] = str(predicted == gt).lower()
        v0_exact = row["exact_count_v0"] == "true"
        v1_exact = row["exact_count_v1"] == "true"
        row["decision"] = (
            "Both exact" if v0_exact and v1_exact else
            "V0 exact count" if v0_exact else
            "V1 exact count" if v1_exact else
            "Neither exact count"
        )
    with SAMPLES.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)

    summary_path = ROOT / "documentation/detector_v0_v1_summary.csv"
    with summary_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=summary[0].keys())
        writer.writeheader()
        writer.writerows(summary)
    print(f"Per-sample results: {SAMPLES}")
    print(f"Aggregate results: {summary_path}")


if __name__ == "__main__":
    main()
