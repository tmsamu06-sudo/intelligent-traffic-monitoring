"""Render synchronized validation crops from UA-DETRAC images and real CSV boxes."""

import csv
from collections import defaultdict
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
from matplotlib import get_data_path
from PIL import Image, ImageDraw, ImageFont

DOC = Path("documentation")
MEDIA = DOC / "validation_media"
BG, CARD, TEXT, SUB = "#0a1321", "#162439", "#f1f6fc", "#abbed3"
COLORS = ("#ffbe69", "#55e2c3")
CASES = [
    (
        "S41",
        "MVI_40141",
        (0, 214),
        (1507, 1528, 1550),
        (1482, 1575),
        "A car at the left edge",
        "V1 reuses ID 134 after 41 missing frames. V0 assigns a new ID after 42.",
    ),
    (
        "S01",
        "MVI_20062",
        (642, 10),
        (369, 385, 401),
        (344, 426),
        "Two labels on one vehicle",
        "Both profiles keep the bus track. A second van label overlaps it at both endpoints.",
    ),
]


@lru_cache(None)
def font(size, bold):
    name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    return ImageFont.truetype(str(Path(get_data_path()) / "fonts/ttf" / name), size)


def text(draw, x, y, s, size=22, color=TEXT, bold=False):
    draw.text((x, y), s, font=font(size, bold), fill=color, anchor="lt")


def read_tracks(seq):
    with (DOC / "samu_v0_v1_results.csv").open(newline="") as file:
        (row,) = [r for r in csv.DictReader(file) if r["sequence"] == seq]
    for version, root in (("v0", "tracking"), ("v1", "tracking_v1")):
        frames = defaultdict(list)
        with (Path("outputs") / root / row[version + "_run"] / "tracks.csv").open(
            newline=""
        ) as file:
            for r in csv.DictReader(file):
                frames[int(r["frame_index"])].append(
                    (
                        int(r["track_id"]),
                        int(r["class_id"]),
                        tuple(float(r[k]) for k in ("x1", "y1", "x2", "y2")),
                    )
                )
        yield frames


def sample(seq, origin, index, tracks):
    x, y = origin
    path = Path("ai/dataset/images/val") / f"{seq}_img{index:05d}.jpg"
    with Image.open(path) as frame:
        crop = frame.crop((x, y, x + 192, y + 108))

    def relevant(box):
        l, t, r, b = box
        if seq == "MVI_40141":
            return l < 27 and b > 265 and t < 316
        return 655 < (l + r) / 2 < 805 and 12 < (t + b) / 2 < 103

    return crop, [
        sorted(item for item in by_frame[index] if relevant(item[2]))
        for by_frame in tracks
    ]


def tile(im, pos, width, sample_data, origin, version):
    x, y = pos
    crop, tracks = sample_data
    h = width * 9 // 16
    panel = crop.resize((width, h), Image.Resampling.BICUBIC)
    draw = ImageDraw.Draw(panel)
    items = tracks[version]
    labels = []
    for k, (tid, cls, box) in enumerate(items):
        color = COLORS[version] if not k else "#f8faff"
        rect = [
            round((coord - origin[i % 2]) * width / 192) for i, coord in enumerate(box)
        ]
        draw.rectangle(rect, outline=color, width=6 if not k else 2)
        labels.append(f"{('car','bus','van','other')[cls]}  #{tid}")
    im.paste(panel, pos)
    draw = ImageDraw.Draw(im)
    draw.rectangle((x, y + h, x + width - 1, y + h + 51), fill=CARD)
    text(
        draw,
        x + 16,
        y + h + 15,
        "   /   ".join(labels) or "No box in target area",
        21,
        COLORS[version] if items else SUB,
        True,
    )


def render(case, writer):
    code, seq, origin, points, (first, last), title, remark = case
    tracks = list(read_tracks(seq))
    sheet = Image.new("RGB", (1920, 1080), BG)
    d = ImageDraw.Draw(sheet)
    text(
        d,
        66,
        44,
        f"BYTETRACK    /    {code}     •     {seq}     /     25 FPS",
        23,
        SUB,
        True,
    )
    text(d, 64, 94, title, 49, TEXT, True)
    for v in range(2):
        y = 246 + v * 376
        text(d, 60, y + 108, f"V{v}", 50, COLORS[v], True)
        text(d, 60, y + 180, f"{30*(v+1)} frames", 19, SUB)
        for col, f in enumerate(points):
            x = 220 + col * 554
            if not v:
                text(d, x, 196, f"Frame {f}    /    {(f-1)/25:.2f} s", 25, TEXT, True)
            tile(sheet, (x, y), 528, sample(seq, origin, f, tracks), origin, v)
    text(d, 60, 1020, remark, 28, TEXT, True)
    sheet.save(MEDIA / f"{code}.png")
    for f in range(first, last + 1):
        data = sample(seq, origin, f, tracks)
        im = Image.new("RGB", (1280, 720), BG)
        d = ImageDraw.Draw(im)
        text(
            d,
            40,
            27,
            f"BYTETRACK    /    {code}     •     {seq}     /     0.25×",
            18,
            SUB,
            True,
        )
        text(d, 40, 63, title, 36, TEXT, True)
        text(d, 912, 71, f"Frame {f}   /   {(f-1)/25:.2f} s", 23, TEXT, True)
        for v in range(2):
            x = 40 + v * 608
            text(d, x, 132, f"V{v}    /    buffer {30*(v+1)}", 23, COLORS[v], True)
            tile(im, (x, 174), 592, data, origin, v)
        d.rectangle((40, 586, 1239, 590), fill=CARD)
        d.rectangle(
            (40, 586, 40 + 1199 * (f - first) / (last - first), 590), fill=COLORS[1]
        )
        if f < points[2]:
            note = (
                "Watch the white car against the left border."
                if code == "S41"
                else "Watch the yellow rear panel and the labels below each crop."
            )
        else:
            note = remark
        text(d, 40, 620, note, 23, TEXT, True)
        text(
            d,
            40,
            670,
            "Synchronized crops   /   CSV overlays   /   IDs are local to each run",
            18,
            SUB,
        )
        bgr = cv2.cvtColor(np.asarray(im), cv2.COLOR_RGB2BGR)
        for _ in range(4):
            writer.write(bgr)


def main():
    MEDIA.mkdir(exist_ok=True)
    writer = cv2.VideoWriter(
        str(MEDIA / "comparison.mp4"), cv2.VideoWriter_fourcc(*"avc1"), 25, (1280, 720)
    )
    if not writer.isOpened():
        raise RuntimeError("OpenCV requires an H.264 encoder")
    try:
        for case in CASES:
            render(case, writer)
    finally:
        writer.release()


if __name__ == "__main__":
    main()
