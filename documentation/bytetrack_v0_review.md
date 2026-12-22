# ByteTrack V0 review — Samu, step 7B

**Start with S41.** The five local validation exports contain 4,830 frames (193.20 s at 25 FPS). The screen identified 42 candidate pairs. Two cases were examined in context. The other 40 remain unverified. No V1 outcome or ground-truth identity metric is reported here.

## Evidence for the V1 comparison

### S41 · MVI_40141 · probable fragmentation at the left image boundary

[Review 59.24–63.00 s](../outputs/tracking/MVI_40141_20261219_154341/annotated.mp4#t=59.24,63.00)

| V0 frame |    Time |  ID | Class | Confidence | Box in pixels (rounded) |
| -------- | ------: | --: | ----- | ---------: | ----------------------- |
| 1507     | 60.24 s | 136 | car   |      0.155 | 0, 265, 26, 316         |
| 1550     | 61.96 s | 152 | car   |      0.378 | 0, 264, 26, 314         |

A partially visible white car stays at the far left edge in sampled original frames, including 1508, 1519, 1532 and 1545. No exported track box overlaps that region in frames 1508–1549. The 42 missing frames span 1.68 s. The nearly identical position and appearance support a possible break in tracking. The vehicle is heavily cropped and the evidence does not establish a full occlusion or the cause of the gap.

**V1 check.** Inspect the same location before and after the gap. Record whether the pre-gap V1 ID returns on the same car, whether the gap remains and whether the ID attaches to another object. A longer buffer can preserve an identity during missing observations. It cannot supply the missing detections.

### S01 · MVI_20062 · overlapping IDs on a continuously tracked vehicle

[Review 13.72–17.04 s](../outputs/tracking/MVI_20062_20261219_152813/annotated.mp4#t=13.72,17.04)

The screen paired ID 97 at frame 369 with ID 104 at frame 401 (31 intervening frames). Both endpoints are labelled van. The original frames show a yellow-backed vehicle. A third track, ID 79 (bus at both endpoints), is present on all 33 frames from 369 through 401. At frame 369 both boxes round to approximately (709, 36, 774, 103). At frame 401 both cover approximately (691, 24, 742, 77).

This is evidence of overlapping tracks and conflicting class labels. Exclude S01 from claims of recovered identity after a gap. In V1 inspect whether simultaneous boxes persist.

## Review queue

The [candidate table](bytetrack_v0_candidates.csv) lists both IDs, timestamps, frame numbers, review windows and screening scores. Each link below targets a local V0 export. Open the Markdown locally with the original outputs present. If the player ignores the time fragment, seek to the listed start time. The media files are excluded from Git.

| Window | Sequence                                                                               | Start–end (s) | Candidates                                                                                                                            |
| ------ | -------------------------------------------------------------------------------------- | ------------: | ------------------------------------------------------------------------------------------------------------------------------------- |
| W01    | [MVI_20062](../outputs/tracking/MVI_20062_20261219_152813/annotated.mp4#t=13.72,17.04) |   13.72–17.04 | S01                                                                                                                                   |
| W02    | [MVI_20064](../outputs/tracking/MVI_20064_20261219_153401/annotated.mp4#t=0.12,5.84)   |     0.12–5.84 | S07, S24                                                                                                                              |
| W03    | [MVI_20064](../outputs/tracking/MVI_20064_20261219_153401/annotated.mp4#t=15.12,29.40) |   15.12–29.40 | S02, S03, S04, S05, S06, S08, S09, S10, S11, S12, S13, S14, S15, S16, S17, S18, S19, S20, S21, S22, S23, S25, S26, S27, S28, S29, S30 |
| W04    | [MVI_39801](../outputs/tracking/MVI_39801_20261219_153856/annotated.mp4#t=5.20,14.04)  |    5.20–14.04 | S31, S32, S34, S35, S39                                                                                                               |
| W05    | [MVI_39801](../outputs/tracking/MVI_39801_20261219_153856/annotated.mp4#t=14.88,21.28) |   14.88–21.28 | S33, S36, S37, S40                                                                                                                    |
| W06    | [MVI_39801](../outputs/tracking/MVI_39801_20261219_153856/annotated.mp4#t=28.28,32.44) |   28.28–32.44 | S38                                                                                                                                   |
| W07    | [MVI_40141](../outputs/tracking/MVI_40141_20261219_154341/annotated.mp4#t=40.44,44.20) |   40.44–44.20 | S42                                                                                                                                   |
| W08    | [MVI_40141](../outputs/tracking/MVI_40141_20261219_154341/annotated.mp4#t=59.24,63.00) |   59.24–63.00 | S41                                                                                                                                   |

The 8 merged windows cover 50.24 seconds. Every pair includes one second of context on either side where available. Multiple pairs can share an endpoint or describe the same event.

## Reproduction and limitations

Source files are the local December 19 V0 exports under `outputs/tracking/<run_id>/tracks.csv`. Frame numbering starts at 1. Frame time in seconds is (frame − 1) / 25. The model was best.pt, image size 640, confidence 0.10, NMS IoU 0.70, track_buffer 30. Compare against the [V1 configuration](../ai/tracker/bytetrack_tuned.yaml) on the same inputs and device. Keep these observations separate from [Bendegúz’s benchmark](bytetrack_v0_v1_benchmark.md).

| Sequence  |   Frames | Time filter | Same endpoint class | ≥5 rows each | Motion filter |
| --------- | -------: | ----------: | ------------------: | -----------: | ------------: |
| MVI_20062 |      800 |          59 |                  27 |           17 |             1 |
| MVI_20064 |      800 |         258 |                 157 |          100 |            29 |
| MVI_39801 |      885 |         130 |                 115 |           62 |            10 |
| MVI_39861 |      745 |           0 |                   0 |            0 |             0 |
| MVI_40141 |     1600 |          75 |                  45 |           19 |             2 |
| **Total** | **4830** |     **522** |             **344** |      **198** |        **42** |

1. Within each sequence group observations by track ID in frame order. Pair the last observation of A with the first of B. Keep 31–60 intervening frames, calculated as first(B) − last(A) − 1. This targets the change from a 30 to a 60 frame buffer.
2. Require matching endpoint classes and at least five observations per track.
3. Estimate A's velocity from the box centers of its last and fifth-last observations divided by their frame difference. Extrapolate from A's last center to B's first frame.
4. Divide the Euclidean prediction error by the larger endpoint box diagonal. Keep scores ≤2, sorted within each sequence by ascending error. This heuristic score is a distance, not a probability.
5. Review the scene and other IDs before assigning a cause. Numeric IDs are local to each run. Compare the same physical vehicle and time interval across V0 and V1.

The method can miss brief switches, same-ID gaps, class changes, short tracks and abrupt turns. Dense traffic can generate many unrelated pairs. Zero candidates does not establish error-free tracking. Ground-truth identities are required for verified ID-switch counts.
