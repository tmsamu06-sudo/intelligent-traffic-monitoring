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
        epochs=100,
        imgsz=640,
        batch=16,
        device=0,
        workers=4,
        amp=True,
        patience=20,
        save=True,
        save_period=10,
        project=BASE_DIR.parent / "model/runs/detect",
        name="yolo11_detector",
    )

    torch.cuda.synchronize()

    elapsed_time = time.perf_counter() - start_time

    hours = int(elapsed_time // 3600)
    minutes = int((elapsed_time % 3600) // 60)
    seconds = elapsed_time % 60

    print(f"Total training time: {hours}h {minutes}m {seconds:.2f}s")


if __name__ == "__main__":
    main()
