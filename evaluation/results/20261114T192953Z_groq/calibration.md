# Confidence calibration

Fitted on 150 dev rows; judged on 135 test rows that the calibrator never saw.

**On 135 held-out rows the confidence signal predicts correctness modestly (AUROC 0.69, ECE 0.184, Brier 0.218; base accuracy 71%).**

| Signal | ECE | Brier | AUROC |
|---|---|---|---|
| Raw confidence score | 0.129 | 0.199 | 0.67 |
| Calibrated | 0.184 | 0.218 | 0.69 |

ECE is the average gap between stated confidence and observed accuracy, weighted by bin size (lower is better). Brier is the mean squared error of the probability (lower is better). AUROC is the chance that a correct answer outranks an incorrect one (0.5 is chance, 1.0 is perfect).

![Reliability diagram](reliability.svg)

| Bin | Rows | Mean confidence | Accuracy |
|---|---|---|---|
| 0.0-0.1 | 2 | 0.07 | 0.00 |
| 0.2-0.3 | 4 | 0.26 | 0.50 |
| 0.3-0.4 | 4 | 0.36 | 0.25 |
| 0.4-0.5 | 6 | 0.42 | 0.33 |
| 0.5-0.6 | 5 | 0.54 | 0.80 |
| 0.6-0.7 | 10 | 0.64 | 0.80 |
| 0.7-0.8 | 6 | 0.75 | 0.67 |
| 0.8-0.9 | 16 | 0.87 | 0.75 |
| 0.9-1.0 | 82 | 0.98 | 0.77 |
