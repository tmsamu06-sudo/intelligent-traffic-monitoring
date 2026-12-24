# Final requirements audit

Authority: the instructor's complete task book (sections I–VII, including tables) and Week 15 slides 1–11. The grade weights are 30/20/10/20/20. The project contributes 45% × 60% = 27% to the course grade. The stated 0–59 band applies to code that cannot run or evident plagiarism. The examples on slide 3 are alternative topics.

## Initial inspection at 0a3bb70

Each row records verification at intake. See final_audit_status.md for subsequent evidence. C = completeness, E = effectiveness, I = innovation, P = presentation and collaboration, R = report.

|ID|Chinese requirement|English interpretation|Level|Category|Status|Files|Verification|Observed result|Deficiency|Action|
|---|---|---|---|---|---|---|---|---|---|---|
|01|说清谁在什么情况下使用系统，提供什么输入，期望得到什么结果|Define users, task and I/O|Mandatory|C|PARTIAL|draft report, README.md|Read report and trace CLI|Traffic analyst, sequences, boxes, tracks and exports described|Draft asks for confirmation|Finalize scenario|
|02|至少确定一项可测量的成功标准|Specify measurable acceptance|Mandatory|E|PARTIAL|documentation/detector_v0_v1_test_samples.csv|Inspect per-case rule|Exact four-class count is defined|Report still has blank criterion|Use existing exact-count rule and separate export integrity check|
|03|至少使用一种课程所学的深度学习方法|Apply a taught method|Mandatory|C|PASS|ai/model/train.py, ai/tests/test_tracking_real.py|Run CUDA test|YOLO CNN and ByteTrack exported 117 observations in 12 frames|—|Retain evidence|
|04|提供可交互的界面，展示输入、处理结果和异常提示|Interactive inputs, results and errors|Mandatory|C|PARTIAL|frontend/src, backend|Build and trace start→worker→events→overlay|Build passed, unavailable model selectable, replay validation split rejected|Browser path incomplete|Repair and exercise rendered UI|
|05|体现自主设计|Original technical implementation|Mandatory|I|PASS|backend/tracking.py, ai/tracker, documentation/validation_report.md|Trace session lifecycle and compare both configurations against exports|Independent sessions, event sequencing and paired buffer experiment|—|Document roles|
|06|先运行初版…用相同测试样本比较两版表现|Paired versions and honest failure analysis|Mandatory|E|PARTIAL|ai/model/test.py, documentation/validation_results.csv|Inspect CSV and code|20 fixed image pairs, 10 tracker sequence pairs; script overwrites historical results|Missing safe rerun and per-case analysis|Freeze inputs; use fresh result directory|
|07|建议准备至少20个独立测试样例|20 independent inputs covering common, difficult and invalid cases|Recommended|E|PARTIAL|documentation/detector_v0_v1_test_samples.csv|Inspect sequence IDs|20 scenes, invalid cases absent from table|Coverage incomplete|Separate invalid-input outcomes|
|08|训练和调试另用样本，最终测试时固定数据与评分规则|Separate splits and lock scoring|Mandatory|E|PARTIAL|ai/dataset, ai/model/test.py|Inspect manifest and validation data|Test paths fixed; membership and labels unchecked|Potential drift|Check manifests against source labels/split IDs|
|09|01_系统与源码|Runnable source, dependencies, configs and models|Mandatory|C|PARTIAL|backend/requirements.txt, frontend/package-lock.json, ai/model/runs|Inventory and SHA256|Both models local; Git omits V0 and dataset|Clean checkout insufficient|Bundle both best weights and selected inputs|
|10|平台类项目提交工作流导出文件|Platform workflow export|Conditional|C|NOT APPLICABLE|backend/main.py|Inspect entry point|Python/React system|—|—|
|11|02_运行说明.pdf|Environment, startup, URL, examples, secret names|Mandatory|R|PARTIAL|交付材料草稿|Inspect draft and backend/DATA.md|Draft present; demo mode instructions conflict with client|Portable install/start not established|Update and verify extracted app|
|12|03_测试材料|Inputs, expected and both outputs, judgements, summary|Mandatory|E|PARTIAL|documentation/*csv|Compare inputs to delivery folder|Tables exist outside package|No usable standalone bundle|Package images, labels and tables|
|13|04_项目成果报告.docx|Cover, needs, flow, model, screenshots, results, failure, limitations, roles, references, AI|Mandatory|R|PARTIAL|draft DOCX|Inspect paragraphs, tables and media|No screenshots; blank disclosure, team and references|Incomplete report|Produce Chinese report|
|14|05_答辩汇报.pptx|Cover, class, members and IDs; concise talk|Mandatory|P|PARTIAL|draft PPTX|Inspect seven slides|Unfilled cover, Hungarian draft notes|Identity data unavailable|Revise and request metadata|
|15|建议5～8页；建议6～8页|Report and deck lengths|Recommended|R/P|PARTIAL|draft DOCX/PPTX|Count slides|7 slides; draft page layout unverified|Layout review|Render final files|
|16|现场输入新样例…异常输入或失败案例|Live demo, instructor may change input|Mandatory|P|NOT VERIFIED|backend/main.py, ai/tracker/tracker.py|CLI CUDA smoke|Real inference confirmed; classroom performance pending|Live workflow rehearsal needed|Exercise new scene and failure|
|17|全组到场…教师指定成员独立回答|All present, independent answers, contributions|Mandatory|P|NOT VERIFIED|git log, validation_report.md|Inspect history|Commits and named evaluations exist|Attendance/answers require humans|Prepare defense guide|
|18|由组长统一提交…班级_组长学号_项目名称.zip|Leader submits correctly named archive|Mandatory|P|FAIL|draft folder|Inspect delivery directory|No final ZIP or confirmed class/leader ID|Missing metadata|Assemble local candidate|
|19|另一名组员解压…完成一次测试，并检查链接权限|Independent teammate extraction and link check|Mandatory|P|NOT VERIFIED|no signed record|Inspect artifacts|No attestation|Human verification pending|Provide exact checklist|
|20|选题时提交…中期检查时…真实样例|Topic registration and midterm demonstration|Mandatory|P|NOT VERIFIED|Week 15 slide 9|Inspect roster/history|Both names shown under ungrouped; subsequent registration unknown|Past events unverified|Members confirm with instructor|
|21|建议每组4–6人；建议每组共7分钟|Team size and timing guidance|Recommended|P|PARTIAL|task book VI; slides 5,8–9|Compare documents|2 named members; listed 3+2+1+4 = 10 minutes|Actual allocation unknown|Confirm schedule and grouping|
|22|演示预案，可自备本地录屏|Optional backup recording|Recommended|P|PARTIAL|documentation/validation_media/comparison.mp4|Inspect asset purpose|Case comparison clip, not a recording of live UI|Backup demo guidance needed|Use saved replay and disclose mode|

Internal intake estimates: C 21/30 (GPU path works, browser handoff unverified), E 14/20 (paired tables, reproducibility gaps), I 8/10 (fine-tuning and tracking validation), P 7/20 (history and outline, no live assessment), R 10/20 (substantive draft with blanks). Total 60/100, not an instructor grade.

## After correction

|IDs|Final status|Actual evidence and outstanding action|
|---|---|---|
|01–03|PASS|Chinese report names users and I/O; case-level exact-count rule, 12-frame CPU/CUDA acceptance and paired metrics are documented in final_evidence.|
|04–05|PASS|Live browser tests on 96/64 frames and saved replay; 99 Python checks, actual exports, original session management and model fine-tuning.|
|06–08|PASS|Two evaluated UA-DETRAC weights with recorded hashes; original test frame IDs, sequence split check, fixed thresholds and paired per-case results. Six invalid cases tested separately. Similar camera views limit independence beyond sequence ID.|
|09|PASS|Package includes source, build, both weights, images, matching labels, replay and pinned model-library versions; clean CPU environment executed inference.|
|10|NOT APPLICABLE|Custom Python/React architecture.|
|11–13|PASS|2-page PDF, executable test materials and six-page Chinese report; outputs, failure evidence, citations and AI disclosure checked. Cover identity fields still require team confirmation as recorded for ID 14.|
|14|PARTIAL|Seven-slide deck and names present; class, IDs and leader pending.|
|15|PASS|LibreOffice rendered six report pages and seven slides.|
|16–17|PARTIAL|Software rehearsal passed; classroom demonstration, attendance and individual questions remain human tasks.|
|18|PARTIAL|Local candidate prepared, identifying fields and external submission pending.|
|19–20|NOT VERIFIED|Second member extraction, registration and midterm demonstration require human evidence.|
|21|PARTIAL|Two-member team and actual time allocation to be confirmed by instructor.|
|22|PASS|Saved annotated MP4 and matching replay available as fallback; runbook gives separate live procedure.|

Final internal scores and verification detail are in final_audit_status.md.
