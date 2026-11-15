# Confidence calibration

Fitted on 150 dev rows; judged on 183 test rows that the calibrator never saw.

**On 183 held-out rows the confidence signal is a weak predictor of correctness and should not be relied on (AUROC 0.34, ECE 0.008, Brier 0.085; base accuracy 91%). Calibration used: Platt scaling of the raw score, chosen on dev.**

| Signal | ECE | Brier | AUROC |
|---|---|---|---|
| Raw confidence score | 0.168 | 0.121 | 0.66 |
| Calibrated | 0.008 | 0.085 | 0.34 |

ECE is the average gap between stated confidence and observed accuracy, weighted by bin size (lower is better). Brier is the mean squared error of the probability (lower is better). AUROC is the chance that a correct answer outranks an incorrect one (0.5 is chance, 1.0 is perfect).

Every method considered. The one used is chosen by its cross-validated Brier score on dev (folds by question); the test columns are shown only to report it.

| Method | Dev CV Brier | Test ECE | Test Brier | Test AUROC |
|---|---|---|---|---|
| the raw score, unchanged | 0.129 | 0.168 | 0.121 | 0.66 |
| Platt scaling of the raw score (used) | 0.084 | 0.008 | 0.085 | 0.34 |
| logistic regression over the score and every reported factor | 0.095 | 0.097 | 0.088 | 0.73 |

![Reliability diagram](reliability.svg)

| Bin | Rows | Mean confidence | Accuracy |
|---|---|---|---|
| 0.9-1.0 | 183 | 0.91 | 0.91 |
