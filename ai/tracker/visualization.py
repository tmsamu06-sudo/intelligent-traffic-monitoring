from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
from matplotlib import get_data_path
from PIL import Image, ImageDraw, ImageFont

TRACK_COLORS = [
    (75, 25, 230),
    (75, 180, 60),
    (25, 225, 255),
    (216, 99, 67),
    (49, 130, 245),
    (180, 30, 145),
    (244, 212, 66),
    (230, 50, 240),
    (60, 245, 210),
    (212, 190, 250),
    (128, 128, 0),
    (36, 99, 170),
]


def get_track_color(track_id):
    if track_id is not None:
        return TRACK_COLORS[track_id % len(TRACK_COLORS)]
    else:
        return (180, 180, 180)


@lru_cache(maxsize=8)
def _font(size):
    for name, index in (
        ("/System/Library/Fonts/Avenir Next.ttc", 2),
        ("seguisb.ttf", 0),
    ):
        try:
            return ImageFont.truetype(name, size, index=index)
        except OSError:
            continue

    path = Path(get_data_path()) / "fonts" / "ttf" / "DejaVuSans-Bold.ttf"
    return ImageFont.truetype(str(path), size)


@lru_cache(maxsize=512)
def _label_tile(text, color, size):
    font = _font(size)
    left, top, right, bottom = font.getbbox(text)
    ascent, descent = font.getmetrics()
    width = right - left + 14
    height = ascent + descent + 4
    tile = Image.new("RGB", (width, height), (17, 24, 35))
    draw = ImageDraw.Draw(tile)
    draw.rectangle((0, 0, 3, height - 1), fill=color[::-1])
    draw.text((9 - left, 2), text, fill=(248, 250, 252), font=font)
    return cv2.cvtColor(np.asarray(tile), cv2.COLOR_RGB2BGR)


def _label_position(box, size, frame_shape, occupied):
    height, width = frame_shape[:2]
    w, h = size
    x1, y1, x2, y2 = box
    candidates = [
        (x1, y1 - h),
        (x2 - w, y1 - h),
        (x2 + 2, y1),
        (x1 - w - 2, y1),
        (x1, y2 + 2),
        (x2 - w, y2 + 2),
        (x1, y1),
    ]

    def overlap(point):
        x, y = point
        return sum(
            max(0, min(x + w, right) - max(x, left))
            * max(0, min(y + h, bottom) - max(y, top))
            for left, top, right, bottom in occupied
        )

    positions = [
        (max(0, min(x, width - w)), max(0, min(y, height - h))) for x, y in candidates
    ]
    return min(positions, key=overlap)


def draw_observations(frame_bgr, observations):
    frame_copy = np.copy(frame_bgr)
    height, width = frame_copy.shape[:2]
    font_size = max(13, min(32, round(height / 36)))
    labels = []

    for observation in observations:
        box = tuple(map(round, observation["bbox_xyxy"]))
        x1, y1, x2, y2 = box
        track_id = observation["track_id"]
        color = get_track_color(track_id)
        cv2.rectangle(frame_copy, (x1, y1), (x2, y2), color, 2)

        id_text = track_id if track_id is not None else "?"
        text = (
            f"{observation['class_name']} #{id_text}  {observation['confidence']:.0%}"
        )
        labels.append((box, _label_tile(text, color, font_size)))

    occupied = [box for box, _ in labels]
    for box, tile in labels:
        h, w = tile.shape[:2]
        if w > width or h > height:
            ratio = min(width / w, height / h)
            w, h = max(1, int(w * ratio)), max(1, int(h * ratio))
            tile = cv2.resize(tile, (w, h), interpolation=cv2.INTER_AREA)
        x, y = _label_position(box, (w, h), frame_copy.shape, occupied)
        frame_copy[y : y + h, x : x + w] = tile
        occupied.append((x, y, x + w, y + h))

    return frame_copy

def draw_track_history(frame_bgr, history, current_observations):

    active_ids = {
        observation["track_id"]
        for observation in current_observations
        if observation["track_id"] is not None
    }

    for track_id in active_ids:
        points = list(history.get(track_id, []))

        if len(points) < 2:
            continue

        color = get_track_color(track_id)

        for previous, current in zip(points, points[1:]):
            previous_index, previous_x, previous_y = previous
            current_index, current_x, current_y = current

            if current_index != previous_index + 1:
                continue

            start = (round(previous_x), round(previous_y))
            end = (round(current_x), round(current_y))

            cv2.line(
                frame_bgr,
                start,
                end,
                color,
                thickness=2,
                lineType=cv2.LINE_AA,
            )

    return frame_bgr

def draw_frame_status(frame_bgr, packet, stats):

    height, width = frame_bgr.shape[:2]
    font_size = max(13, min(28, round(height / 36)))

    frame_index = packet["frame_index"]
    timestamp = packet["timestamp_s"]
    tracked_count = packet["tracked_count"]

    source_fps = stats["source_fps"]
    processing_fps = stats.get("processing_fps")

    lines = [
        f"Frame: {frame_index}",
        f"Time: {timestamp:.2f} s",
        f"Tracked: {tracked_count}",
        f"Source FPS: {source_fps:.1f}",
    ]

    if processing_fps is not None:
        lines.append(f"Processing FPS: {processing_fps:.1f}")

    color = (244, 212, 66)

    x = 12
    y = 12

    for text in lines:
        tile = _label_tile(text, color, font_size)
        tile_height, tile_width = tile.shape[:2]

        if y + tile_height > height:
            break

        visible_width = min(tile_width, width - x)

        if visible_width <= 0:
            break

        frame_bgr[
            y : y + tile_height,
            x : x + visible_width
        ] = tile[:, :visible_width]

        y += tile_height + 3

    return frame_bgr