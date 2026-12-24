import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import prepare_demo as demo
from demo_evaluation import evaluate


class DemoTests(unittest.TestCase):
    def test_inventory_numeric_order_and_gaps(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            images = root / "images/test"
            images.mkdir(parents=True)
            for name in (
                "MVI_A_img9.jpg",
                "MVI_A_img10.jpg",
                "MVI_B_img1.jpg",
                "MVI_B_img3.jpg",
            ):
                (images / name).touch()
            with patch.multiple(demo, DATA=root, OUT=root):
                demo.inventory(25)
            first, second = demo.read(root / "test_catalog.json")
            self.assertTrue(first["available"])
            self.assertFalse(second["available"])
            self.assertIn("Missing frames: 1", second["reason"])

    def test_empty_and_missing_reference(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            run = dict(source_id="test", run_id="test", width=960, height=540)
            frame = dict(
                frame_index=1,
                source_frame_index=30,
                timestamp_s=0,
                tracked_count=0,
                observations=[],
            )
            summary = dict(max_simultaneous_tracks=0)
            result = evaluate(run, [frame], summary, root)
            self.assertIsNone(result["series"][0]["gt_count"])
            self.assertIsNone(result["overall"])
            self.assertEqual(result["summary"], summary)
            (root / "test_img00030.txt").write_text("invalid row")
            result = evaluate(run, [frame], summary, root)
            self.assertIsNone(result["overall"])
            self.assertIsNone(result["series"][0]["gt_count"])
            (root / "test_img00030.txt").write_text("")
            result = evaluate(run, [frame], summary, root)
            self.assertEqual(result["series"][0]["gt_count"], 0)
            self.assertEqual(result["overall"]["fp"], 0)
            self.assertIsNone(result["overall"]["f1"])

    def test_only_one_prediction_can_claim_a_label(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "test_img00001.txt").write_text("0 .5 .5 1 1")
            run = dict(source_id="test", run_id="test", width=100, height=100)
            frame = dict(
                frame_index=1,
                source_frame_index=1,
                timestamp_s=0,
                tracked_count=2,
                observations=[
                    dict(class_id=0, confidence=c, bbox_xyxy=[0, 0, x, 100])
                    for c, x in [(0.2, 100), (0.8, 50)]
                ],
            )
            scores = evaluate(run, [frame], {}, root)["overall"]
            self.assertEqual(
                (scores["tp"], scores["fp"], scores["mean_iou"]), (1, 1, 0.5)
            )
