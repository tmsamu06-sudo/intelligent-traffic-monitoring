"""Assemble the five course deliverables from verified local evidence and assets."""
import argparse
import csv
import json
import shutil
import subprocess
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "documentation/final_evidence"
DOCUMENTS = ROOT / "documentation/submission"


def copy(source, target):
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target)


def copy_frame(app, split, stem):
    for kind, extension in (("images", "jpg"), ("labels", "txt")):
        path = Path("ai/dataset") / kind / split / f"{stem}.{extension}"
        copy(ROOT / path, app / path)


def assemble(base, replay):
    app = base / "01_系统与源码"
    tests = base / "03_测试材料"
    tracked = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT).decode().split("\0")
    for entry in tracked:
        if not entry:
            continue
        path = Path(entry)
        if path.parts[0] not in {"ai", "backend", "frontend", "documentation", "README.md"}:
            continue
        if set(path.parts) & {"runs", "analytics", "submission", "final_evidence"}:
            continue
        if path.name in {".DS_Store", "requirements_checklist.md"}:
            continue
        copy(ROOT / path, app / path)

    for name in ("final_requirements_audit.md", "final_audit_status.md", "defense_guide.md"):
        copy(ROOT / "documentation" / name, app / "documentation" / name)
    copy(ROOT / "frontend/tests/submission_smoke.py", app / "frontend/tests/submission_smoke.py")
    for folder in ("yolo11_detector", "yolo11_detector_v1"):
        path = Path("ai/model/runs/detect") / folder
        for name in ("args.yaml", "weights/best.pt"):
            copy(ROOT / path / name, app / path / name)
    for name in ("README.md", "summary.csv", "cases.csv", "scene_review.csv", "detector_v0_training.csv"):
        copy(EVIDENCE / name, app / "documentation/final_evidence" / name)

    build = ROOT / "frontend/dist"
    for name in ("index.html", "favicon.svg"):
        copy(build / name, app / "frontend/dist" / name)
    shutil.copytree(build / "assets", app / "frontend/dist/assets")
    # Preserve the historical offline player without duplicating its 800 JPEGs in dist.
    shutil.copytree(ROOT / "frontend/public/demo", app / "frontend/public/demo")

    with (ROOT / "documentation/detector_v0_v1_test_samples.csv").open() as stream:
        rows = list(csv.DictReader(stream))
    for row in rows:
        for key in ("image", "label"):
            path = Path(row[key])
            copy(ROOT / path, tests / path.relative_to("ai/dataset"))
            copy(ROOT / path, app / path)
    starts = {r["source_id"]: int(Path(r["image"]).stem.split("_img")[1]) for r in rows}
    for source, count in (("MVI_39031", 96), ("MVI_39311", 64)):
        for index in range(starts[source], starts[source] + count):
            copy_frame(app, "test", f"{source}_img{index:05d}")
    copy_frame(app, "test", "MVI_39051_img00001")
    for i in range(1, 13):
        copy_frame(app, "val", f"MVI_20062_img{i:05d}")
    (app / "ai/dataset/data.yaml").write_text(
        "train: images/train\nval: images/val\ntest: images/test\nnames: [car, bus, van, others]\n"
    )
    meta = json.loads((replay / "run_metadata.json").read_text())
    if meta["status"] != "completed" or meta["source"]["source_id"] != "MVI_39031" or meta["source"]["total_frames"] != 96:
        raise ValueError("Backup replay must be the complete 96-frame MVI_39031 excerpt")
    for name in ("annotated.mp4", "tracks.csv", "frames.csv", "summary.json", "run_metadata.json"):
        copy(replay / name, app / "demo_replay" / name)
    shutil.copytree(EVIDENCE, tests, dirs_exist_ok=True, ignore=shutil.ignore_patterns("README.md"))
    copy(ROOT / "documentation/validation_results.csv", tests / "validation_results.csv")
    copy(DOCUMENTS / "测试材料说明.md", tests / "测试材料说明.md")
    for name in ("02_运行说明.pdf", "04_项目成果报告.docx", "05_答辩汇报.pptx"):
        copy(DOCUMENTS / name, base / name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replay", type=Path, required=True)
    parser.add_argument("--directory", type=Path, required=True)
    args = parser.parse_args()
    base = args.directory.resolve()
    archive = base.with_name(base.name + ".zip")
    if archive.exists():
        raise FileExistsError(archive)
    base.mkdir(parents=True, exist_ok=False)
    assemble(base, args.replay)
    with zipfile.ZipFile(archive, "x", zipfile.ZIP_DEFLATED, compresslevel=4) as out:
        for path in sorted(base.rglob("*")):
            if path.is_file():
                out.write(path, path.relative_to(base))
    print(archive)


if __name__ == "__main__":
    main()
