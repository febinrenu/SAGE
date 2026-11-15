# Confidence calibration

Fitted on 150 dev rows; judged on 183 test rows that the calibrator never saw.

**On 183 held-out rows the confidence signal is a weak predictor of correctness and should not be relied on (AUROC 0.63, ECE 0.242, Brier 0.237; base accuracy 74%). Calibration used: Platt scaling of the raw score, chosen on dev.**

| Signal | ECE | Brier | AUROC |
|---|---|---|---|
| Raw confidence score | 0.309 | 0.284 | 0.63 |
| Calibrated | 0.242 | 0.237 | 0.63 |

ECE is the average gap between stated confidence and observed accuracy, weighted by bin size (lower is better). Brier is the mean squared error of the probability (lower is better). AUROC is the chance that a correct answer outranks an incorrect one (0.5 is chance, 1.0 is perfect).

Every method considered. The one used is chosen by its cross-validated Brier score on dev (folds by question); the test columns are shown only to report it.

| Method | Dev CV Brier | Test ECE | Test Brier | Test AUROC |
|---|---|---|---|---|
| the raw score, unchanged | 0.200 | 0.309 | 0.284 | 0.63 |
| Platt scaling of the raw score (used) | 0.190 | 0.242 | 0.237 | 0.63 |
| logistic regression over the score and every reported factor | 0.207 | 0.268 | 0.251 | 0.58 |

![Reliability diagram](reliability.svg)

| Bin | Rows | Mean confidence | Accuracy |
|---|---|---|---|
| 0.2-0.3 | 6 | 0.29 | 0.50 |
| 0.3-0.4 | 39 | 0.35 | 0.69 |
| 0.4-0.5 | 75 | 0.43 | 0.72 |
| 0.7-0.8 | 21 | 0.77 | 0.43 |
| 0.9-1.0 | 42 | 0.98 | 1.00 |
