# SevaTrack AI - Model Evaluation

- Model version: `sevatrack-20261121-1.0`
- Trained at: 2026-11-21T18:10:41.658403+00:00
- Split: chronological (80/20 with 7-day purge)

## Dataset coverage

- Facilities: 520
- States: 25
- Districts: 77
- Facility categories: 10
- Operational records: 92,448

## Availability models

Selected: **logistic_regression**

| Model | ROC-AUC | Accuracy | Precision | Recall | F1 | Brier |
| --- | --- | --- | --- | --- | --- | --- |
| logistic_regression * | 0.6944 | 0.6914 | 0.7412 | 0.8305 | 0.7833 | 0.2046 |
| random_forest | 0.6935 | 0.6757 | 0.7612 | 0.7534 | 0.7573 | 0.2104 |
| xgboost | 0.6881 | 0.6734 | 0.7558 | 0.7590 | 0.7574 | 0.2091 |

Top features: `uptime_mean_30d` (0.410), `downtime_days_90d` (0.158), `month` (0.109), `downtime_sum_30d` (0.102), `uptime_mean_7d` (0.036), `avg_resolution_hours_90d` (0.030), `utilization_mean_7d` (0.025), `downtime_sum_7d` (0.020)

## Failure risk models

Selected: **logistic_regression**

| Model | ROC-AUC | Accuracy | Precision | Recall | F1 | Brier |
| --- | --- | --- | --- | --- | --- | --- |
| logistic_regression * | 0.8626 | 0.6408 | 0.9639 | 0.5671 | 0.7141 | 0.2338 |
| random_forest | 0.8549 | 0.8183 | 0.9109 | 0.8539 | 0.8815 | 0.1311 |
| xgboost | 0.8555 | 0.7571 | 0.9364 | 0.7434 | 0.8288 | 0.1665 |

Top features: `uptime_mean_30d` (0.397), `downtime_days_90d` (0.136), `uptime_mean_7d` (0.109), `downtime_sum_7d` (0.086), `month` (0.070), `downtime_days_30d` (0.068), `downtime_sum_30d` (0.025), `utilization_mean_7d` (0.021)
