"""Small contract tests. No weights, accelerator or external dataset required."""

import json
import os
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from fastapi.testclient import TestClient
from PIL import Image

from . import main, tracking, videos
from .evaluation import build_evaluation, read_labels
from .schemas import RunInfo, StartRequest


class DataTests(TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name)
        self.data = root / "dataset"
        self.folder = root / "export"
        self.folder.mkdir()
        self.images = self.data / "images/test"
        self.labels = self.data / "labels/test"
        self.images.mkdir(parents=True)
        self.labels.mkdir(parents=True)
        (self.data / "data.yaml").write_text("names: [car, bus, van, others]")
        for name in ["1_img9", "1_img10", "2_img1", "2_img3"]:
            Image.new("RGB", (640, 360)).save(self.images / f"MVI_{name}.jpg")
        (self.labels / "MVI_1_img9.txt").write_text("0 0.5 0.5 0.5 0.5")
        (self.labels / "MVI_1_img10.txt").touch()
        source = dict(
            source_id="MVI_1",
            width=640,
            height=360,
            fps=25,
            path="/old/path/images/test/MVI_1_img9.jpg",
            total_frames=2,
        )
        (self.folder / "run_metadata.json").write_text(
            json.dumps(
                dict(
                    status="completed",
                    partial=False,
                    source=source,
                    execution=dict(processed_frames=2),
                )
            )
        )
        (self.folder / "summary.json").write_text(
            json.dumps(
                dict(
                    status="completed",
                    partial=False,
                    source_id="MVI_1",
                    processed_frames=2,
                    distinct_track_ids=1,
                    tracked_observations=1,
                    max_simultaneous_tracks=1,
                    average_processing_ms=None,
                )
            )
        )
        (self.folder / "frames.csv").write_text(
            "source_id,frame_index,source_frame_index,timestamp_s,tracked_count\n"
            "MVI_1,1,9,0,1\nMVI_1,2,10,0.04,0\n"
        )
        (self.folder / "tracks.csv").write_text(
            "source_id,frame_index,source_frame_index,track_id,class_id,confidence,x1,y1,x2,y2\n"
            "MVI_1,1,9,1,0,0.95,160,90,480,270\n"
        )
        videos.catalog.cache_clear()
        self.addCleanup(videos.catalog.cache_clear)
        # Contract tests mock the worker and must also run in a fresh clone.
        weights = root / "fixture.pt"
        weights.touch()
        for context in (
            patch.dict(main.MODELS, {"v0": {**main.MODELS["v0"], "weights_path": weights}}),
            patch.object(videos, "DATA", self.data),
            patch.dict(os.environ, DEMO_RUN=""),
            patch.object(main, "DEMO_RUN", None),
            patch.object(main, "registry", tracking.Registry()),
        ):
            context.start()
            self.addCleanup(context.stop)
        state = patch.object(main.app.state, "registry", main.registry)
        state.start()
        self.addCleanup(state.stop)

    def test_catalog_and_raw_images(self):
        client = TestClient(main.app)
        first, second = client.get("/api/videos").json()
        self.assertEqual(first["source_id"], "MVI_1")
        self.assertFalse(second["available"])
        self.assertEqual(second["reason"], "Missing frames")
        self.assertEqual(
            client.get(second["thumbnail_url"]).headers["content-type"], "image/jpeg"
        )
        self.assertEqual(videos.resolve_source("MVI_1")["frame_files"][0][0], 9)
        self.assertEqual(
            client.get("/api/videos/MVI_1/frames/1").content,
            (self.images / "MVI_1_img9.jpg").read_bytes(),
        )
        for index in (0, 3):
            self.assertEqual(
                client.get(f"/api/videos/MVI_1/frames/{index}").status_code, 404
            )
        for name, code in [("MVI_2", 409), ("unknown", 404), ("", 422)]:
            self.assertEqual(
                client.post("/api/runs", json={"source_id": name}).status_code, code
            )

    def test_untracked_live_box(self):
        packet = next(videos.iter_saved_frames(self.folder))
        packet["frame_bgr"] = object()
        packet["observations"][0]["track_id"] = None
        event = videos.to_frame_event("active", packet)
        self.assertNotIn("frame_bgr", event.model_dump_json())
        self.assertEqual(event.tracked_count, 0)
        self.assertEqual(len(event.observations), 1)

    def test_missing_live_weights(self):
        main.MODELS["v0"]["weights_path"].unlink()
        client = TestClient(main.app)
        response = client.post("/api/runs", json={"source_id": "MVI_1"})
        self.assertEqual(response.status_code, 503)
        self.assertIn("Model weights are unavailable", response.json()["detail"])

    def test_validation_split_replay_catalog(self):
        self.images.rename(self.data / "images/val")
        meta = self.folder / "run_metadata.json"
        meta.write_text(meta.read_text().replace("images/test/", "images/val/"))
        with patch.dict(os.environ, DEMO_RUN=str(self.folder)):
            response = TestClient(main.app).get("/api/videos?split=test")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()[0]["source_id"], "MVI_1")

    def test_invalid_export(self):
        path = self.folder / "frames.csv"
        path.write_text(path.read_text().replace("2,10", "2,11"))
        with self.assertRaises(ValueError):
            list(videos.iter_saved_frames(self.folder))

    def test_missing_reference(self):
        label = self.labels / "MVI_1_img9.txt"
        label.write_text("bad label")
        self.assertIsNone(read_labels(label, 640, 360))
        label.unlink()
        run = tracking.allocate(videos.resolve_source("MVI_1"), self.folder, "cpu")
        result = build_evaluation(run, 0.5, tracking.match_frame)
        self.assertEqual(result.state, "unavailable")
        self.assertEqual([p.gt_count for p in result.series], [None, 0])
        self.assertIsNone(result.overall)
        self.assertEqual(result.summary.tracked_observations, 1)

    def test_switch_after_rejected_and_stopped_runs(self):
        def allocate(source, demo, device):
            return tracking.Run(
                source["source_id"], source, self.folder, "live", device
            )

        def wait_for_stop(run, emit, stop):
            if not stop.wait(timeout=5):
                raise TimeoutError("Expected a stop request")
            return "stopped"

        for number in (1, 2):
            Image.new("RGB", (640, 360)).save(self.images / f"MVI_3_img{number}.jpg")
        with patch.object(tracking, "allocate", allocate), patch.object(
            tracking, "run_tracking", wait_for_stop
        ), patch.object(main, "import_module", return_value=None), TestClient(
            main.app
        ) as client:

            def start(name):
                return client.post("/api/runs", json={"source_id": name})

            self.assertEqual(start("MVI_2").status_code, 409)
            first = start("MVI_1")
            self.assertEqual(first.status_code, 201)
            self.assertEqual(start("MVI_3").status_code, 409)
            url = "/api/runs/" + first.json()["run_id"]
            end = client.post(url + "/stop").json()
            self.assertEqual(end["status"], "stopped")
            self.assertEqual(
                client.get(url + "/evaluation").json()["state"], "unavailable"
            )
            second = start("MVI_3")
            self.assertEqual(second.status_code, 201)
            self.assertNotEqual(first.json()["run_id"], second.json()["run_id"])
            client.post("/api/runs/" + second.json()["run_id"] + "/stop")

    def test_replay_api(self):
        os.environ["DEMO_RUN"] = str(self.folder)
        main.DEMO_RUN = self.folder
        with TestClient(main.app) as client:
            self.assertEqual(len(client.get("/api/videos").json()), 1)
            response = client.post(
                "/api/runs", json=StartRequest(source_id="MVI_1").model_dump()
            )
            self.assertEqual(response.status_code, 201)
            run = RunInfo.model_validate(response.json())
            self.assertIsNone(run.model_id)
            self.assertEqual(run.mode, "replay")
            url = f"/api/runs/{run.run_id}"
            with client.websocket_connect(url + "/events") as socket:
                first = socket.receive_json()
                self.assertEqual(first["image_transport"], "websocket")
                self.assertEqual(socket.receive_bytes(), (self.images / "MVI_1_img9.jpg").read_bytes())
                empty = socket.receive_json()
                self.assertEqual(socket.receive_bytes(), (self.images / "MVI_1_img10.jpg").read_bytes())
                end = socket.receive_json()
            self.assertEqual(first["image_url"], "/api/videos/MVI_1/frames/1")
            self.assertEqual(empty["observations"], [])
            self.assertEqual(end["status"], "completed")
            self.assertEqual(client.post(url + "/stop").json(), end)
            self.assertEqual(client.get(url + "/evaluation?iou=0.9").status_code, 422)
            for threshold in run.evaluation_ious:
                for _ in range(100):
                    response = client.get(
                        url + "/evaluation", params={"iou": threshold}
                    )
                    if response.status_code != 202:
                        break
                    self.assertEqual(response.json()["state"], "pending")
                    time.sleep(0.01)
                self.assertEqual(response.status_code, 200)
                data = response.json()
                self.assertEqual(data["run_id"], run.run_id)
                self.assertEqual(data["overall"]["f1"], 1)
                self.assertIsNone(data["by_class"][1]["precision"])
