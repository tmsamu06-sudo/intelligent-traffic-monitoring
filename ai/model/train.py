from ultralytics import YOLO
import torch
import time
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_PATH = BASE_DIR.parent / "dataset" / "data.yaml"


def main():
    start_time = time.perf_counter()

    if not torch.cuda.is_available():
        raise RuntimeError("CUDA GPU is not available!")

    print(f"GPU: {torch.cuda.get_device_name(0)}")

    model = YOLO(BASE_DIR.parents[1] / "yolo11n.pt")

    model.train(
        data=str(DATA_PATH),

        # Training configuration
        epochs=50,
        imgsz=640,
        batch=16,
        device=0,
        workers=4,
        amp=True,

        # Optimization
        optimizer="AdamW",
        lr0=0.0005,
        lrf=0.01,
        momentum=0.9,
        weight_decay=0.0005,
        cos_lr=True,

        # Warmup
        warmup_epochs=3.0,
        warmup_bias_lr=0.0,

        # Regularization
        close_mosaic=10,

        # Early stopping
        patience=10,

        # Reproducibility
        seed=0,
        deterministic=True,

        # Output
        save=True,
        save_period=5,
        project=BASE_DIR.parent / "model/runs/detect",
        name="yolo11_detector_v1",
    )

    torch.cuda.synchronize()

    elapsed_time = time.perf_counter() - start_time

    hours = int(elapsed_time // 3600)
    minutes = int((elapsed_time % 3600) // 60)
    seconds = elapsed_time % 60

    print(
        f"Total training time: "
        f"{hours}h {minutes}m {seconds:.2f}s"
    )


if __name__ == "__main__":
    main()