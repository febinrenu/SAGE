# Confidence calibration

Fitted on 150 dev rows; judged on 135 test rows that the calibrator never saw.

**On 135 held-out rows the confidence signal is a weak predictor of correctness and should not be relied on (AUROC 0.65, ECE 0.231, Brier 0.254; base accuracy 64%).**

| Signal | ECE | Brier | AUROC |
|---|---|---|---|
| Raw confidence score | 0.174 | 0.211 | 0.68 |
| Calibrated | 0.231 | 0.254 | 0.65 |

ECE is the average gap between stated confidence and observed accuracy, weighted by bin size (lower is better). Brier is the mean squared error of the probability (lower is better). AUROC is the chance that a correct answer outranks an incorrect one (0.5 is chance, 1.0 is perfect).

![Reliability diagram](reliability.svg)

| Bin | Rows | Mean confidence | Accuracy |
|---|---|---|---|
| 0.0-0.1 | 12 | 0.07 | 0.50 |
| 0.1-0.2 | 18 | 0.17 | 0.33 |
| 0.3-0.4 | 3 | 0.35 | 0.00 |
| 0.4-0.5 | 3 | 0.42 | 1.00 |
| 0.5-0.6 | 3 | 0.58 | 1.00 |
| 0.6-0.7 | 3 | 0.61 | 1.00 |
| 0.7-0.8 | 27 | 0.75 | 0.56 |
| 0.8-0.9 | 12 | 0.87 | 0.75 |
| 0.9-1.0 | 54 | 0.99 | 0.78 |
