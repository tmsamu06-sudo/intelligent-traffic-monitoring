# ByteTrack validation • 30 vs 60 frames

**Decision.** Keep [V0](../ai/tracker/bytetrack.yaml) as the baseline and carry [V1](../ai/tracker/bytetrack_tuned.yaml) forward as the candidate for the fixed test comparison. In one inspected case V1 recovered the earlier identity after 41 missing frames. Both profiles produced overlapping labels in another scene. The evidence supports testing the longer buffer, but does not establish an overall accuracy gain.

[Watch the 28-second comparison](validation_media/comparison.mp4) · [Ten paired results](validation_results.csv) · [Frame evidence](validation_media/frame_evidence.csv)

## Question and design

Can a longer retention window reconnect a vehicle after tracking drops out? At 25 FPS, 30 and 60 frames correspond to approximately 1.2 and 2.4 seconds. Retaining a lost track for longer can also attach its ID to another vehicle.

We used the ten continuous UA-DETRAC validation sequences. MVI_39851 and MVI_40213 had gaps in their source numbering. Each profile processed all frames in a fresh session using the trained YOLO11n detector at 640, confidence 0.10 and NMS IoU 0.70. Only track_buffer changed in the ByteTrack YAML. No final test sequences were used for this comparison.

## Paired results

| Validation set        | Frames per profile |       IDs V0 → V1 | Observations V0 → V1 | Frames without tracks V0 → V1 |
| --------------------- | -----------------: | ----------------: | -------------------: | ----------------------------: |
| Samu, 5 sequences     |              4,830 |         300 → 297 |      27,228 → 27,245 |                     265 → 265 |
| Bendegúz, 5 sequences |              6,230 |     1,147 → 1,135 |      58,571 → 58,588 |                         0 → 0 |
| **Combined**          |         **11,060** | **1,447 → 1,432** |  **85,799 → 85,833** |                 **265 → 265** |

Across 20 runs and 22,120 processed frames, six sequences had fewer IDs and four had unchanged counts. The sum of per-run distinct IDs fell by 15 (1.04%). Observations rose by 34. MVI_63562 accounted for seven of the 15 fewer IDs. The ID totals can reflect fragmentation or incorrect merging. They are unsuitable as verified vehicle counts.

## Visual check • S41

![White car at the far left of MVI_40141, before, during and after the gap](validation_media/S41.png)

The car remains partially visible against the left border. At frame 1507 V0 reports ID 136. There is no box in the target region for frames 1508–1549, and ID 152 appears at 1550. V1 reports ID 134 at 1507 and again at 1549 and 1550. The interruption lasts 41 frames (1.64 s) in V1 and 42 frames (1.68 s) in V0. The main difference is identity continuity across the gap. Both profiles still miss observations. The images do not establish a full occlusion or its cause.

## Counterexample • S01

![A yellow-backed vehicle at frames 369, 385 and 401 in MVI_20062](validation_media/S01.png)

In all 33 frames from 369 to 401 the bus-labelled track persists (V0 ID 79, V1 ID 78). Overlapping van-labelled boxes appear at the endpoints (97 and 104 in V0, 96 and 103 in V1). The larger buffer did not resolve the duplicate labels. Counting each apparent ID change as fragmentation would be misleading.

## Evidence and limits

- The [V0 screening notes](bytetrack_v0_review.md) describe the 42 candidate pairs. The [endpoint comparison](samu_v0_v1_cases.csv) found one same-ID pair, 22 different-ID pairs and 19 ambiguous pairs in V1. S41 and S01 were selected for inspection. They are illustrative cases, not a random sample. IDs are compared within runs.
- [Samu’s comparison](samu_v0_v1_comparison.md) used validated local exports, matching weights and paired frame indices. V0 preview was on and V1 preview was off. Both requested MPS while metadata reported it unavailable. [Bendegúz’s measurements](bytetrack_v0_v1_benchmark.md) used an RTX 4060 Laptop GPU and a different Ultralytics version. Each pair was measured once. We draw no speed conclusion across these runs.
- The [team CSV](validation_results.csv) was reconciled against both source tables. Bendegúz’s [published CSV](bytetrack_v0_v1_results.csv) supports the counts. His raw exports were unavailable locally, so the frame-level review covers Samu’s runs only. Independent teammate review remains open.
- Ground-truth identities are required for verified ID-switch counts, IDF1 and HOTA. Keep both profiles unchanged for the 40 test sequences. Use matched runtime settings and a common device for timing. Do not tune on the test results.

## Reproduction and review

From the repository root run the following with the tracking dependencies installed.

```sh
python -m pytest -o pythonpath=ai -q ai/tests/test_validation_report.py
python -m ai.tracker.compare_profiles
python -m ai.tracker.render_comparison
```

The first command checks the published tables without local media. The next two require the original run directories, the 7B candidate table and, for rendering, validation JPGs and OpenCV with H.264 encoding. The visual script reproduces the specific recorded cases. Its captions describe these runs. Recheck captions and report numbers if inputs change.

The 1280 × 720 video displays synchronized 192 × 108 source crops at quarter speed. S41 starts at 0 s and S01 at 15.04 s. The boxes are drawn from the CSVs for the indicated target areas. An empty ID in the evidence table means no matching box in that area. Source imagery comes from UA-DETRAC. For team review, verify S41 at 1507/1549/1550 and S01 at 369/385/401, then check MVI_63562 against Bendegúz’s original exports before attributing its ID decrease to improved tracking.
