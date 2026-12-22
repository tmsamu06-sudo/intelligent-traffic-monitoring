# ByteTrack V0 and V1 Validation Benchmark

## 1. Objective

The purpose of this experiment was to investigate whether
increasing the ByteTrack track buffer could improve tracking
continuity after temporary detection loss.

The experiment used five validation sequences from the
traffic monitoring dataset.

## 2. Experimental environment

| Component            | Value                              |
| -------------------- | ---------------------------------- |
| Operating system     | Ubuntu 22.04.5 LTS (WSL2)          |
| GPU                  | NVIDIA GeForce RTX 4060 Laptop GPU |
| Python               | 3.10.22                            |
| PyTorch              | 2.6.0+cu118                        |
| CUDA runtime         | 11.8                               |
| Ultralytics          | 8.4.215                            |
| OpenCV               | 5.1.0                              |
| Detector             | Custom-trained YOLO11              |
| Image size           | 640                                |
| Source FPS           | 25                                 |
| Detection confidence | 0.10                               |
| NMS IoU              | 0.70                               |

## 3. Configuration

Only the track_buffer parameter was changed between
the baseline and the experimental configuration.

| Parameter         |   V0 |   V1 |
| ----------------- | ---: | ---: |
| track_high_thresh | 0.25 | 0.25 |
| track_low_thresh  | 0.10 | 0.10 |
| new_track_thresh  | 0.25 | 0.25 |
| track_buffer      |   30 |   60 |
| match_thresh      | 0.80 | 0.80 |
| fuse_score        | true | true |

The larger buffer allows lost tracks to remain available
for reassociation over a longer period.

This may improve continuity after temporary occlusion,
although it may also increase incorrect associations.

## 4. Methodology

- Five continuous validation sequences were selected.
- Each sequence was processed with both configurations.
- Each run used a new tracking session and Python process.
- The same detector weights were used throughout.
- All source frames were processed without frame skipping.
- Each run was exported into a separate directory.
- No final test sequences were used for tuning.

A total of 10 runs and 12,460 frame-processing operations
were completed.

## 5. Results

| Sequence  | Frames | V0 IDs | V1 IDs | V0 observations | V1 observations |
| --------- | -----: | -----: | -----: | --------------: | --------------: |
| MVI_40204 |   1225 |    238 |    238 |           17582 |           17582 |
| MVI_40243 |   1265 |    212 |    212 |           11660 |           11660 |
| MVI_63552 |   1150 |    226 |    223 |            9851 |            9853 |
| MVI_63553 |   1405 |    271 |    269 |           11952 |           11956 |
| MVI_63562 |   1185 |    200 |    193 |            7526 |            7537 |
| Total     |   6230 |   1147 |   1135 |           58571 |           58588 |

Track ID counts are summed separately across independent
sequences. They do not represent a verified vehicle count.

### Processing performance

| Sequence  | V0 avg ms | V1 avg ms | V0 elapsed s | V1 elapsed s |
| --------- | --------: | --------: | -----------: | -----------: |
| MVI_40204 |    16.531 |    16.169 |        23.93 |        23.41 |
| MVI_40243 |    15.254 |    15.478 |        23.17 |        23.31 |
| MVI_63552 |    15.141 |    15.233 |        20.92 |        20.98 |
| MVI_63553 |    15.455 |    16.103 |        26.00 |        27.02 |
| MVI_63562 |    15.478 |    15.539 |        21.99 |        22.09 |

Average frame processing time includes frame reading,
tracking and visualization, excluding export and preview.

Elapsed time represents the tracking runner's reported
wall-clock duration, including initialization and export.

Both profiles reported zero frames without tracked
observations across the five sequences.

## 6. Analysis

Increasing track_buffer from 30 to 60 reduced the summed
number of distinct track IDs from 1147 to 1135,
a reduction of approximately 1.05%.

Three sequences produced fewer distinct IDs.
Two sequences produced unchanged ID and observation counts.

The largest reduction occurred in MVI_63562, where the
number of distinct IDs decreased from 200 to 193.

The number of tracked observations increased by 17.

Total reported elapsed time increased from 116.01 seconds
to 116.81 seconds, approximately 0.69%.

## 7. Limitations

The experiment measures tracking diagnostics without
ground-truth identity annotations.

A reduction in distinct IDs may indicate improved
reassociation or incorrect merging of separate vehicles.

IDF1, HOTA, MOTA and identity-switch metrics cannot be
reliably calculated from these exports alone.

Each configuration was measured once per sequence.
Timing results are preliminary development measurements.

## 8. Conclusion

The V1 configuration produced fewer distinct track IDs
on three validation sequences with a small observed
difference in processing time.

The results suggest that a larger track buffer is worth
further investigation.

Additional visual inspection and ground-truth-based
evaluation are required before concluding that tracking
accuracy has improved.
