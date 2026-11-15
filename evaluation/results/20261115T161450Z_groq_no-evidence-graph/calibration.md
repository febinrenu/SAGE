# Confidence calibration

Fitted on 150 dev rows; judged on 183 test rows that the calibrator never saw.

**On 183 held-out rows the confidence signal predicts correctness modestly (AUROC 0.76, ECE 0.108, Brier 0.104; base accuracy 90%). Calibration used: logistic regression over the score and every reported factor, chosen on dev.**

| Signal | ECE | Brier | AUROC |
|---|---|---|---|
| Raw confidence score | 0.332 | 0.210 | 0.72 |
| Calibrated | 0.108 | 0.104 | 0.76 |

ECE is the average gap between stated confidence and observed accuracy, weighted by bin size (lower is better). Brier is the mean squared error of the probability (lower is better). AUROC is the chance that a correct answer outranks an incorrect one (0.5 is chance, 1.0 is perfect).

Every method considered. The one used is chosen by its cross-validated Brier score on dev (folds by question); the test columns are shown only to report it.

| Method | Dev CV Brier | Test ECE | Test Brier | Test AUROC |
|---|---|---|---|---|
| the raw score, unchanged | 0.195 | 0.332 | 0.210 | 0.72 |
| Platt scaling of the raw score | 0.132 | 0.098 | 0.102 | 0.72 |
| logistic regression over the score and every reported factor (used) | 0.131 | 0.108 | 0.104 | 0.76 |

![Reliability diagram](reliability.svg)

| Bin | Rows | Mean confidence | Accuracy |
|---|---|---|---|
| 0.3-0.4 | 16 | 0.37 | 0.88 |
| 0.4-0.5 | 9 | 0.46 | 0.78 |
| 0.5-0.6 | 2 | 0.51 | 0.00 |
| 0.6-0.7 | 8 | 0.69 | 0.50 |
| 0.7-0.8 | 12 | 0.77 | 1.00 |
| 0.8-0.9 | 48 | 0.85 | 0.88 |
| 0.9-1.0 | 88 | 0.95 | 0.98 |
