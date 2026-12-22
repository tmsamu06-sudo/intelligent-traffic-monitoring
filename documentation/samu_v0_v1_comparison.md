# ByteTrack validation comparison — Samu, step 7E

The clearest candidate for visual review is **S41 on MVI_40141**. V1 reused the pre-gap ID when the vehicle was tracked again. The gap itself lasted 41 frames.

## Five paired runs

| Sequence  | Frames per profile |  V0 IDs |  V1 IDs | V0 observations | V1 observations | Empty frames in each profile |
| --------- | -----------------: | ------: | ------: | --------------: | --------------: | ---------------------------: |
| MVI_20062 |                800 |      53 |      52 |           5,678 |           5,683 |                            0 |
| MVI_20064 |                800 |      97 |      96 |          10,300 |          10,307 |                            0 |
| MVI_39801 |                885 |      71 |      71 |           5,795 |           5,796 |                            0 |
| MVI_39861 |                745 |      14 |      14 |             689 |             689 |                          259 |
| MVI_40141 |              1,600 |      65 |      64 |           4,766 |           4,770 |                            6 |
| **Total** |          **4,830** | **300** | **297** |      **27,228** |      **27,245** |                      **265** |

Distinct IDs are counted inside each run and summed across the five sequences. The decrease of 3 IDs (1%) and increase of 17 observations are diagnostics. They cannot establish identity accuracy or vehicle counts.

All ten exports passed CSV, metadata, summary and MP4 validation. Within each pair the frame indices, model hash, environment, detector settings and source metadata matched. The only tracker change was track_buffer from 30 to 60. Both profiles requested MPS, although the recorded environment reported mps_available=false. Actual acceleration is unverified. V0 used preview and V1 did not. Each sequence was measured once per profile. Timing columns in the [results](samu_v0_v1_results.csv) are descriptive only.

## Endpoint check

For every [V0 candidate](bytetrack_v0_candidates.csv), locate the corresponding V1 box on each of the two original frames using intersection over union (IoU) ≥ 0.50. Exactly one match per endpoint is required. Matching uses geometry only, allowing for label changes. Compare the two matched IDs within V1. The [case table](samu_v0_v1_cases.csv) contains one same-ID pair, 22 different-ID pairs and 19 unresolved pairs with overlapping alternatives. S01 is ambiguous at both ends. The pairs may overlap or involve unrelated vehicles. These counts are not an error rate.

### S41 — inspect frames 1507, 1549 and 1550

| Profile | ID at 1507 | First return in the left-edge region | ID at 1550 | Missing frames |
| ------- | ---------: | ------------------------------------ | ---------: | -------------: |
| V0      |        136 | 1550 (61.96 s)                       |        152 |             42 |
| V1      |        134 | 1549 (61.92 s)                       |        134 |             41 |

The white car described in the [baseline review](bytetrack_v0_review.md) is partially visible at the far left. V1 has no ID 134 observations from 1508 through 1548. Its box at 1549 is approximately (0, 264, 26, 315). This is consistent with reassociation after a gap. For visual confirmation compare both annotated videos at 59.24–63.00 s and check that the ID remains attached to the same vehicle.

## Reproduce

From the repository root run `python -m ai.tracker.compare_profiles`. The script reads one local run per selected sequence under each of `outputs/tracking` and `outputs/tracking_v1`. The original exports are excluded from Git. Use `--v0` and `--v1` for alternative parent directories. The candidate file references specific baseline run IDs. Regenerate it before using different baseline runs. The command rewrites the two comparison CSVs. This note describes the run IDs listed in the original results.
