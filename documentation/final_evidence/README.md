# Audit measurements

All detector results here come from Ultralytics 8.4.215 on the RTX 4060 Laptop GPU with PyTorch 2.6.0+cu118. Each of the 20 manifest rows has a distinct source ID in test and none of those IDs occurred in the local train or validation image filenames. Images can share a camera view. The same previously used test manifest is a repeatability check, so it cannot stand in for a never-before-examined external dataset.

## Reading the tables

Run `python -m ai.model.test` from the source root. The script reads documentation/detector_v0_v1_test_samples.csv for fixed paths and expected counts, validates original labels and compares both custom detectors. Outputs go in a new directory. Copying only these images/labels isolates the validator's generated cache from the full dataset. The YAML train field is required by the validator; the evaluator never calls training. The local YOLO labels do not encode difficult flags, ignored regions or object IDs.

Each class vector follows car, bus, van, others. In cases.csv the signed difference from GT shows excess and missing counts by class; FP/FN count unmatched boxes and labels, even when class counts agree. Box dumps retain all operating-point detections. summary.csv contains the exact SHA-256 values. Threshold metrics use one-to-one confidence-ordered class-aware matching at confidence 0.25 / IoU 0.50. AP uses the library validator at confidence 0.001, swept over ranked detections. Both runs use 640 pixels, batch 1, rectangular preprocessing, full precision and NMS IoU 0.70. Differences from the earlier Apple M1 results include software version, device and batch settings. Historical validator P/R and current fixed-threshold metrics have different definitions.

|Measure|Detector V0|Detector V1|
|---|---:|---:|
|TP / FP / FN|108 / 76 / 46|115 / 90 / 39|
|P / R / F1|0.5870 / 0.7013 / 0.6391|0.5610 / 0.7468 / 0.6407|
|mAP50 / mAP50–95|0.5875 / 0.4810|0.6823 / 0.5330|
|Exact four-class counts|1/20|0/20|
|Total count MAE|4.30|4.85|

The comparison measures box quality and class counts on a small test set. The default remains detector V0 for operators concerned about false alarms and count error. V1 is available where recall matters more. These trade-offs appeared at the predeclared operating point. Neither training settings nor thresholds were tuned during the audit.

## Training evidence

The backup run named yolo11_detector-3 had a byte-identical V0 best.pt. Its CSV (detector_v0_training.csv) has 26 rows and peaks at epoch 6 with mAP50–95 0.59556. V1 training peaks at epoch 4, 0.59835, then ends at 14. Both checkpoint train_metrics dictionaries matched their best rows. For V1 the checkpoint holds P 0.72230, R 0.71695, mAP50 0.76414. The historical V1 final-revalidation rounded P/R values 0.724/0.715 are separately reported in documentation/detector_v1/README.md; this audit did not repeat a full validation-split run. Only the best weights were evaluated.

## Failure interpretation

S02 contains three labeled cars. V0 correctly matches all three; V1 adds two false positives. S03 drops from seven extra predictions to three. S19 is a night intersection; V1 misses four instead of eight labeled cars. S01 has distant vehicles under trees and V1 misses five objects versus four for V0. These associations describe visible conditions and measured errors, without identifying a causal mechanism. Per-case signed class discrepancies and unmatched counts are in cases.csv.

The 96-frame and 64-frame web runs use different clips; their UI exports are functional evidence and must not be compared as a model experiment. Both completed and their JPEGs at frame 11 matched the source bytes. Separately the four historical static browser checks cover the saved 800-frame replay, error recovery, layout, thresholds, polling and CSV contents. The independent ByteTrack experiment and selected identity recovery/reassociation examples remain in validation_report.md and tracking_independent_review.md one directory above.
