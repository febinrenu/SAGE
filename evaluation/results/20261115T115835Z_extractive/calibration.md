# Confidence calibration

Fitted on 150 dev rows; judged on 183 test rows that the calibrator never saw.

**On 183 held-out rows the confidence signal predicts correctness modestly (AUROC 0.72, ECE 0.084, Brier 0.129; base accuracy 85%). Calibration used: Platt scaling of the raw score, chosen on dev.**

| Signal | ECE | Brier | AUROC |
|---|---|---|---|
| Raw confidence score | 0.273 | 0.195 | 0.72 |
| Calibrated | 0.084 | 0.129 | 0.72 |

ECE is the average gap between stated confidence and observed accuracy, weighted by bin size (lower is better). Brier is the mean squared error of the probability (lower is better). AUROC is the chance that a correct answer outranks an incorrect one (0.5 is chance, 1.0 is perfect).

Every method considered. The one used is chosen by its cross-validated Brier score on dev (folds by question); the test columns are shown only to report it.

| Method | Dev CV Brier | Test ECE | Test Brier | Test AUROC |
|---|---|---|---|---|
| the raw score, unchanged | 0.190 | 0.273 | 0.195 | 0.72 |
| Platt scaling of the raw score (used) | 0.061 | 0.084 | 0.129 | 0.72 |
| logistic regression over the score and every reported factor | 0.068 | 0.114 | 0.146 | 0.57 |

![Reliability diagram](reliability.svg)

| Bin | Rows | Mean confidence | Accuracy |
|---|---|---|---|
| 0.8-0.9 | 15 | 0.89 | 0.80 |
| 0.9-1.0 | 168 | 0.94 | 0.86 |
