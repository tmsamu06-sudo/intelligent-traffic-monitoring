# YOLO11n Detector V1

## Objective

Evaluate whether AdamW and a lower initial learning rate improve vehicle detection performance and generalization on the UA-DETRAC dataset.

## Training configuration

- Model: YOLO11n (pretrained)
- Optimizer: AdamW
- Initial learning rate: 0.0005
- Image size: 640
- Batch size: 16
- Maximum epochs: 50
- Early stopping patience: 10
- Cosine learning rate schedule: enabled
- Weight decay: 0.0005
- GPU: NVIDIA GeForce RTX 4060 Laptop GPU

## Validation results

| Metric | V0 | V1 |
|---|---:|---:|
| Precision | 78.82% | 72.40% |
| Recall | 68.05% | 71.50% |
| mAP50 | 75.87% | 76.40% |
| mAP50-95 | 59.56% | 59.80% |
| Best epoch | 6 | 4 |
| Completed epochs | 26 | 14 |

V0 metrics were obtained from the training CSV at the best mAP50-95 epoch. V1 metrics were obtained from the final validation of best.pt.

## Training duration

- V0: approximately 4 hours and 6 minutes
- V1: approximately 1 hour and 44 minutes

## Conclusion

V1 achieved a higher recall and marginal improvements in mAP50 and mAP50-95, accompanied by lower precision.

Early performance degradation remained present despite the modified optimization configuration. Further experiments are necessary to establish whether V1 provides a consistent improvement in detection and tracking performance.

Temporal subsampling and dataset class distribution analysis are potential directions for future investigation.

## Training curves

![Training results](results.png)