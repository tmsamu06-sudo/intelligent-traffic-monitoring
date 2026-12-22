# Independent Tracking Verification

**Reviewer:** Bendegúz (古天乐)

**Date:** 2026-12-21

**Verified Git commit:** `8f1cc4a`

**Validation environment:** Ubuntu 22.04.5 LTS, WSL2

## 1. Objective

This review verifies the integrated tracking implementation,
the consistency of the exported results and selected visual
cases from the ByteTrack V0 and V1 validation experiments.

## 2. Test environment

| Component    | Version                            |
| ------------ | ---------------------------------- |
| Python       | 3.10.22                            |
| PyTorch      | 2.6.0+cu118                        |
| Ultralytics  | 8.4.215                            |
| OpenCV       | 5.1.0                              |
| CUDA runtime | 11.8                               |
| GPU          | NVIDIA GeForce RTX 4060 Laptop GPU |

## 3. Automated integration tests

The automated test suite was executed from the repository root.

```bash
python -m pytest -o pythonpath=ai -q ai/tests
```

| Result   |  Count |
| -------- | -----: |
| Passed   |     87 |
| Skipped  |      1 |
| Failed   |      0 |
| Duration | 3.24 s |

The skipped real-model test was executed separately using CUDA.

```bash
TRACKING_DEVICE=cuda python -m pytest \
    -o pythonpath=ai -q -s ai/tests/test_tracking_real.py
```

| Metric               |    Result |
| -------------------- | --------: |
| Source               | MVI_20062 |
| Processed frames     |        12 |
| Decoded video frames |        12 |
| Tracked observations |       117 |
| Distinct track IDs   |        10 |
| Export validation    |    Passed |
| Execution device     |      CUDA |
| Test result          |    Passed |

All 88 test cases passed across the two executions.

## 4. Independent export validation

The original exports from five validation sequences were
checked using validate_tracking_outputs() and check_pair().

Both V0 and V1 were validated for each sequence.

| Sequence  | Frames per profile | V0 observations | V1 observations |
| --------- | -----------------: | --------------: | --------------: |
| MVI_40204 |               1225 |           17582 |           17582 |
| MVI_40243 |               1265 |           11660 |           11660 |
| MVI_63552 |               1150 |            9851 |            9853 |
| MVI_63553 |               1405 |           11952 |           11956 |
| MVI_63562 |               1185 |            7526 |            7537 |

### Validation results

- Validated exports: 10/10
- Validated configuration pairs: 5/5
- Validated frames: 12,460
- Validated observations: 117,159
- Validation failures: 0

The exported CSV files, metadata, summaries and decoded
video frame counts passed the consistency checks.

All configuration pairs used matching detector weights
and the expected track buffer difference.

## 5. Review of teammate case studies

### S41 – Identity recovery

![S41 comparison](validation_media/S41.png)

Sequence: MVI_40141

The white vehicle remains partially visible near the left
edge of the image.

V0 initially assigns ID 136 and later assigns ID 152.
V1 retains ID 134 after 41 missing frames.

The visual evidence and published frame-level records
support the interpretation that the longer buffer can
improve identity continuity in this case.

Both configurations still experience missing observations.

### S01 – Overlapping vehicle labels

![S01 comparison](validation_media/S01.png)

Sequence: MVI_20062

Both configurations maintain a bus-labelled track while
additional van-labelled boxes overlap the same vehicle
at frames 369 and 401.

The longer track buffer does not resolve this issue.

The selected images are consistent with the published
frame evidence.

## 6. Additional investigation of MVI_63562

This sequence produced the largest reduction in distinct
track IDs among the five independently evaluated sequences.

| Metric                                |   V0 |   V1 |
| ------------------------------------- | ---: | ---: |
| Distinct track IDs                    |  200 |  193 |
| Tracked observations                  | 7526 | 7537 |
| Single-frame tracks                   |   26 |   12 |
| Tracks with at most five observations |   51 |   43 |
| Same-ID interruptions                 |   27 |   37 |
| Gaps exceeding 30 frames              |    1 |   11 |
| Longest gap                           |   31 |   56 |

A gap is defined as the number of missing frames between
two consecutive observations of the same track ID.

Single-frame tracks decreased by 53.85%, while the total
number of distinct IDs decreased by 3.5%.

More same-ID interruptions were observed under V1.
This can occur when an earlier ID is reused after a gap
that would otherwise produce a separate track.

The correctness of these associations requires visual
inspection or ground-truth identity annotations.

## 7. Additional visual case studies

Three long interruptions were selected for manual review.
The same image regions and frame indices were compared
between V0 and V1.

### GTL148 – Suspected incorrect reassociation

![GTL148](validation_media/GTL148.png)

| Property              | Value     |
| --------------------- | --------- |
| Sequence              | MVI_63562 |
| V1 track ID           | 148       |
| Previous observation  | Frame 332 |
| Intermediate frame    | Frame 359 |
| Returning observation | Frame 386 |
| Missing frames        | 53        |
| Gap duration          | 2.12 s    |

The earlier observation shows a partially visible
light-coloured vehicle. The later observation shows
an orange vehicle near the image boundary.

V1 assigns ID 148 to both observations despite their
different visual appearance.

This suggests a possible incorrect reassociation.
Limited visibility at the image boundary prevents
a definitive identity judgement.

### GTL340 – Ambiguous reassociation

![GTL340](validation_media/GTL340.png)

| Property              | Value     |
| --------------------- | --------- |
| Sequence              | MVI_63562 |
| V1 track ID           | 340       |
| Previous observation  | Frame 702 |
| Intermediate frame    | Frame 730 |
| Returning observation | Frame 759 |
| Missing frames        | 56        |
| Gap duration          | 2.24 s    |

V1 reuses ID 340 after a long interruption.
V0 displays different IDs at the selected endpoints.

Only small parts of the target vehicles are visible
near the boundary, making reliable visual verification
difficult.

### GTL374 – Limited visibility

![GTL374](validation_media/GTL374.png)

| Property              | Value     |
| --------------------- | --------- |
| Sequence              | MVI_63562 |
| V1 track ID           | 374       |
| Previous observation  | Frame 812 |
| Intermediate frame    | Frame 837 |
| Returning observation | Frame 863 |
| Missing frames        | 50        |
| Gap duration          | 2.00 s    |

The target area contains partial vehicle observations,
motion blur and foreground branches.

V1 reuses ID 374 after 50 missing frames.
The available image evidence is insufficient to confirm
that both observations represent the same vehicle.

## 8. Limitations

- The reviewed cases were selected for investigation
  and do not represent a random sample.
- Vehicle identity cannot always be established from
  partially visible objects.
- Distinct track IDs do not provide a verified vehicle count.
- Fewer track IDs may result from successful recovery
  or incorrect identity merging.
- Ground-truth annotations are required for IDF1, HOTA,
  MOTA and verified identity-switch measurements.
- The independent raw export validation covers the
  reviewer's five sequences. The teammate review uses
  the published frame evidence and comparison images.

## 9. Conclusion

The integrated tracking pipeline passed all automated
tests and the independent CUDA execution test.

All ten locally available validation exports passed
the structural consistency checks.

The longer track buffer allows identities to be reused
after longer interruptions. Case S41 illustrates a likely
benefit, while GTL148 illustrates a potential risk of
incorrect reassociation.

The independent review supports retaining V0 as the
baseline and V1 as the candidate for the fixed final
test comparison.

Both configurations should remain unchanged during
final testing.

## 10. Related documentation

- [Combined validation report](validation_report.md)
- [Validation results](validation_results.csv)
- [Original benchmark](bytetrack_v0_v1_benchmark.md)
- [Frame evidence](validation_media/frame_evidence.csv)
- [Tracking tests](../ai/tests/TRACKING_TESTS.md)
