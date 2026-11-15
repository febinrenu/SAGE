# Confidence calibration

Fitted on 150 dev rows; judged on 183 test rows that the calibrator never saw.

**On 183 held-out rows the confidence signal predicts correctness modestly (AUROC 0.71, ECE 0.119, Brier 0.129; base accuracy 86%). Calibration used: logistic regression over the score and every reported factor, chosen on dev.**

| Signal | ECE | Brier | AUROC |
|---|---|---|---|
| Raw confidence score | 0.194 | 0.141 | 0.81 |
| Calibrated | 0.119 | 0.129 | 0.71 |

ECE is the average gap between stated confidence and observed accuracy, weighted by bin size (lower is better). Brier is the mean squared error of the probability (lower is better). AUROC is the chance that a correct answer outranks an incorrect one (0.5 is chance, 1.0 is perfect).

Every method considered. The one used is chosen by its cross-validated Brier score on dev (folds by question); the test columns are shown only to report it.

| Method | Dev CV Brier | Test ECE | Test Brier | Test AUROC |
|---|---|---|---|---|
| the raw score, unchanged | 0.183 | 0.194 | 0.141 | 0.81 |
| Platt scaling of the raw score | 0.145 | 0.020 | 0.118 | 0.81 |
| logistic regression over the score and every reported factor (used) | 0.133 | 0.119 | 0.129 | 0.71 |

![Reliability diagram](reliability.svg)

| Bin | Rows | Mean confidence | Accuracy |
|---|---|---|---|
| 0.1-0.2 | 3 | 0.18 | 0.00 |
| 0.2-0.3 | 8 | 0.26 | 0.62 |
| 0.3-0.4 | 7 | 0.35 | 0.86 |
| 0.5-0.6 | 8 | 0.54 | 0.88 |
| 0.6-0.7 | 6 | 0.66 | 1.00 |
| 0.7-0.8 | 35 | 0.74 | 0.86 |
| 0.8-0.9 | 30 | 0.84 | 0.73 |
| 0.9-1.0 | 86 | 0.97 | 0.94 |
