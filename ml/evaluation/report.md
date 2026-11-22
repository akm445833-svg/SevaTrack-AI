# SevaTrack AI - Model Evaluation

- Model version: `sevatrack-20261122-164332`
- Trained at: 2026-11-22T16:43:32.841283+00:00
- Dataset: `synthetic-529a7c7a342e` (SHA-256 `529a7c7a342e808c80dcb1db58c986fba2138b86c94faacf89248f113c185023`)
- Split: chronological (80/20 with 7-day purge); selection and Platt calibration on the last 15% of the training window
- Test rows: 16,416

## Dataset coverage

- Facilities: 520
- States: 25
- Districts: 77
- Facility categories: 10
- Operational records: 92,448
- Synthetic ratio: 100%

## Availability models

Selected: **logistic_regression** (calibrated with Platt scaling)

| Model | ROC-AUC | Accuracy | Precision | Recall | F1 | Brier | ECE |
| --- | --- | --- | --- | --- | --- | --- | --- |
| logistic_regression (raw) | 0.6944 | 0.6930 | 0.7385 | 0.8405 | 0.7862 | 0.2037 | 0.0731 |
| random_forest | 0.6895 | 0.6697 | 0.7629 | 0.7373 | 0.7499 | 0.2143 | 0.1231 |
| xgboost | 0.6833 | 0.6548 | 0.7678 | 0.6967 | 0.7305 | 0.2197 | 0.1364 |
| **logistic_regression (served, calibrated) *** | **0.6944** | **0.6979** | **0.7119** | **0.9242** | **0.8042** | **0.1991** | **0.0321** |

Baselines: prevalence ROC-AUC 0.5000 / Brier 0.2231, 7-day uptime ≥ 20 h rule ROC-AUC 0.6133 / Brier 0.3384.

Top features: `uptime_mean_30d` (0.428), `downtime_days_90d` (0.150), `month` (0.101), `downtime_sum_30d` (0.094), `uptime_mean_7d` (0.034), `avg_resolution_hours_90d` (0.034), `utilization_mean_7d` (0.026), `complaint_count_30d` (0.022)

## Failure risk models

Selected: **logistic_regression** (calibrated with Platt scaling)

| Model | ROC-AUC | Accuracy | Precision | Recall | F1 | Brier | ECE |
| --- | --- | --- | --- | --- | --- | --- | --- |
| logistic_regression (raw) | 0.8626 | 0.6332 | 0.9651 | 0.5564 | 0.7059 | 0.2384 | 0.2975 |
| random_forest | 0.8503 | 0.8219 | 0.8934 | 0.8798 | 0.8865 | 0.1273 | 0.0816 |
| xgboost | 0.8429 | 0.7753 | 0.9184 | 0.7858 | 0.8469 | 0.1494 | 0.1376 |
| **logistic_regression (served, calibrated) *** | **0.8626** | **0.8292** | **0.9055** | **0.8755** | **0.8902** | **0.1182** | **0.0558** |

Baselines: prevalence ROC-AUC 0.5000 / Brier 0.1695, 7-day downtime > 2 h rule ROC-AUC 0.6744 / Brier 0.2125.

Top features: `uptime_mean_30d` (0.420), `downtime_days_90d` (0.144), `uptime_mean_7d` (0.101), `downtime_sum_7d` (0.092), `downtime_days_30d` (0.071), `month` (0.065), `avg_resolution_hours_90d` (0.020), `complaint_count_30d` (0.017)

## Anomaly detection

Isolation Forest (250 trees, contamination 0.03), trained on the same feature matrix.
Flag rate: 3.0% on train, 1.5% on the chronological test window. Anomaly explanations rank
features by standardised deviation from the training baseline.

## Notes

Metrics describe the synthetic demonstration dataset only and are not claims of real-world
accuracy. Raw candidate rows are uncalibrated test scores; the served model applies the
Platt calibrator fitted on the time-ordered validation tail, which is why its precision,
recall and Brier/ECE differ from the raw row. The availability task has weak discrimination
(ROC-AUC ≈ 0.69) and is reported as measured.
