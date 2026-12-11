from ultralytics import YOLO
import torch
import time

start_time = time.perf_counter()

assert torch.cuda.is_available(), "CUDA GPU is not available!"

print(f"GPU: {torch.cuda.get_device_name(0)}")

model = YOLO("yolo11n.pt")

results = model.train(
    data="../dataset/data.yaml",
    epochs=100,
    imgsz=640,
    batch=16,
    device=0,
    workers=4,
    amp=True,
    patience=20,
    save=True,
    save_period=10,
    project="runs/detect",
    name="yolo11_detector",
)

torch.cuda.synchronize()

elapsed_time = time.perf_counter() - start_time

hours = int(elapsed_time // 3600)
minutes = int((elapsed_time % 3600) // 60)
seconds = elapsed_time % 60

print(f"Total training time: {hours}h {minutes}m {seconds:.2f}s")
