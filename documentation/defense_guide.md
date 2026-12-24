# Demonstration and defense notes

## Before class

Extract the ZIP into a writable directory. Activate the tested environment. Confirm both entries at /api/models are available. Open the local production UI, check projection, and locate MVI_39031, MVI_39311 and the disabled MVI_39051. The packaged sequences are short excerpts, ordered by original frame number. Close any older worker using the same port. Have the packaged saved export at hand. Ask the instructor about seven minutes overall versus 3 + 2 + 1 + 4 minutes in the activity table. Confirm the team registration, IDs and leader before submitting.

1. Start the server as in the PDF and open the browser. Select MVI_39031 and detector V0. Press Start processing. Pause on a car and step one frame. Trace its ID, class and box; the count describes the displayed frame. Toggle each layer and resume. Export the evaluation at IoU 0.50.
2. Start MVI_39311 with V1. Each POST creates a fresh task and tracking session. Switching clears the previous frame and trajectory. Stop early to demonstrate partial status, then select it again for a complete independent run.
3. Show the disabled MVI_39051 with Missing frames. For a teacher-supplied video run the CLI command in the PDF. For a new web sequence put consecutive MVI-numbered JPEGs in images/test, restart the server and select the new card. Its labels are optional. Playback uses 25 FPS in the web catalog; use the CLI for other rates.
4. If CUDA fails, restart with TRACKING_DEVICE=cpu. If inference cannot run, explain the fault and show demo_replay/annotated.mp4 or restart with DEMO_RUN=demo_replay. Arrange the instructor's live recheck.

## Questions to practice

|Question|Answer and code to point to|
|---|---|
|Why a nano detector?|A small CNN supports frame-by-frame inference on the laptop. The two trained models use four surveillance categories. The pretrained weights initialized training.|
|Where do boxes come from?|YOLO extracts features at several scales, predicts boxes, class scores and confidence, and suppresses overlapping predictions. See track_frame in ai/tracker/tracker.py.|
|How are IDs assigned?|ByteTrack predicts track positions, associates high-confidence boxes first and uses lower-confidence boxes to recover existing tracks. Detector confidence and tracker thresholds serve different purposes. Inspect ai/tracker/bytetrack.yaml.|
|What changed in training?|ai/model/train.py configures AdamW, lr0=0.0005, cosine decay and patience 10. V0 used optimizer auto and patience 20. Validation peaked at epochs 6 and 4; runs stopped at epochs 26 and 14. Multiple settings changed together.|
|Why split by sequence?|Adjacent frames are correlated. The 20 fixed test IDs were checked against local train/val sequence IDs. Similar camera views can remain across distinct recordings. The final label format has boxes and classes only.|
|How are metrics calculated?|IoU is intersection area divided by union area. Precision = TP/(TP+FP), recall = TP/(TP+FN), F1 = 2TP/(2TP+FP+FN). Use one class-matched label per prediction. AP integrates ranked detections along the precision–recall curve. mAP50 uses IoU 0.50; mAP50–95 averages ten IoUs. The app evaluates tracked boxes; the detector experiment evaluates raw post-NMS predictions.|
|Why retain V0 by default?|Its lower count error and fewer false positives fit operator review. At confidence 0.25 V1 adds seven true positives but fourteen false positives on this manifest. Show S02. No universal winner follows.|
|What happens if the buffer grows?|At 25 FPS 30 and 60 frames span roughly 1.2 and 2.4 seconds. S41 illustrates recovery after a gap. GTL148 illustrates reassociation risk. Distinct IDs are a diagnostic, not an identity-accuracy metric.|
|How does the UI stay aligned?|backend/tracking.py allocates one run and emits ordered frame events. backend/streaming.py sends JSON and the corresponding JPEG. frontend/src/hooks/usePlayback.ts waits for image decoding; TrackingOverlay uses original pixel dimensions. evaluation.py reads corresponding labels.|
|Where can we change settings?|Select the detector before starting. For CLI runs use --conf, --iou, --imgsz, --fps, --device and --tracker. Show --help. Change track_buffer in a copy of the YAML and pass that path. Each run has its own metadata and output folder.|
|What should we improve next?|Collect independently annotated IDs, evaluate on more camera sites and measure cold-start versus steady-state latency. There is no verified speed estimation or road-crossing vehicle counter.|
