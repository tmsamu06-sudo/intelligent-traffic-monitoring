# 综合项目交付状态清单

## 已完成

- [x] 系统源码：YOLO11n + ByteTrack、FastAPI、React/Vite 前端。
- [x] 运行前选择 YOLO11n V0/V1；运行开始后锁定所选模型，暂停时也不能切换。
- [x] V0/V1 权重文件均在当前工作区；V1 SHA-256 与记录值一致。
- [x] 20 张固定 test 图像小样本比较，20 个不同 UA-DETRAC 视频各取一张；逐样本输出和总体指标已保存。
- [x] `02_运行说明.pdf` 中文草稿已制作。
- [x] `04_项目成果报告.docx` 中文草稿已制作，共 5 页。
- [x] `05_答辩汇报.pptx` 中文草稿已制作，共 7 页。
- [x] 现有 ByteTrack track_buffer=30/60 验证材料保留，并与 detector V0/V1 比较区分。

## 小样本模型结果

| 指标 | V0 | V1 |
|---|---:|---:|
| Precision | 76.71% | 69.17% |
| Recall | 61.90% | 69.50% |
| mAP50 | 58.74% | 66.26% |
| mAP50–95 | 48.07% | 51.75% |
| 四类计数全部准确的样本 | 1/20 | 0/20 |

测试环境为 Apple M1 CPU、Ultralytics 8.4.137、640 px 输入。20 张图来自不同序列，结果仅为小样本初步比较，不代表完整测试集总体性能。

## KIEGÉSZÍTENDŐ 提交前必须补齐

- [ ] 课程班级、全体姓名及学号、组长信息、真实分工表。
- [ ] 预先设定至少一个量化成功阈值，并说明是否达到。
- [ ] 增加易错/困难/异常输入并分析失败原因；现有固定 20 张样本主要是正常图像。
- [ ] 获取正式 UA-DETRAC、Ultralytics、ByteTrack 文献/资料引用信息，补齐报告来源。
- [ ] 按实际情况补充 AI 辅助使用说明。
- [ ] 运行并截图展示网页模型按钮、正常视频、新输入结果及异常提示。
- [ ] 在干净环境复现 PDF 中的安装/启动步骤，并由另一位组员完成一次运行。
- [ ] 提交 ZIP 时包含 V0/V1 checkpoint、必需数据或有效下载链接，并核对链接权限。权重和数据被 Git 忽略，不会随普通源码克隆自动交付。
- [ ] 复查依赖清单：`backend/requirements.txt` 不是 tracker 和前端完整依赖锁定文件。

## 文件位置

- 逐样本数据：`documentation/detector_v0_v1_test_samples.csv`
- 汇总指标：`documentation/detector_v0_v1_summary.csv`
- 详细比较：`documentation/detector_v0_v1_osszehasonlitas.md`
- 原始模型结果：`outputs/model_comparison/`
- 可重复执行：`python ai/model/test.py`
