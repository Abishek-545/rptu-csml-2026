# Tree model experiments

[E1](E1/README.md) uses rainfall-only tree features (25 inputs). [E2](E2/README.md) uses rainfall plus historical IPC tree features (31 inputs). Both use the same zone rows, chronological splits, Random Forest and XGBoost search settings, and scoring.

| Experiment | Best model | Validation RPS | Validation accuracy | Validation macro F1 (phases 1-4) |
| --- | --- | ---: | ---: | ---: |
| E1 | xgboost | 0.0785 | 0.5829 | 0.4301 |
| E2 | xgboost | 0.0438 | 0.7713 | 0.6868 |

RPS is Group 2's main ranking metric; lower is better. Accuracy, precision, recall and F1 are supporting classification metrics. Group 2's hidden test phases are unavailable, so these are **2023-2024 validation scores**, not official benchmark scores. Both candidate `forecasts.csv` files passed Group 2's submission validator on the current 61,312-row `tasks.csv`. Select only one model for the official team submission.

To reproduce: install [`tree_requirements.txt`](tree_requirements.txt) with `pip install -r tree_requirements.txt`, then run `python train_tree_models.py` from this folder. The script writes E1 and E2 results.

## E2 Bayesian optimization

The [E2 BO follow-up](E2/BO/README.md) ran 24 Optuna TPE trials on two expanding time folds. It produced another fully refitted model and validated 61,312 task forecasts. Its held-out RPS was 0.04390, just above the initial E2 XGBoost result of 0.04385, so the initial E2 model remains the current choice on Group 2's main metric. The difference was not clear in a zone-round bootstrap interval.

## E3 stale-history check

[E3](E3/README.md) addresses the mismatch between recent IPC in normal validation (median age 3 months) and task-time IPC (8-23 months old). All 61,312 task rows have past IPC features; none are blank. E3 adds seasonality and rainfall-since-last-IPC features and tests XGBoost, LightGBM, Random Forest and mixed-history training. Its best new-feature model did **not** beat the original E2 model on the same stale-history validation rows (0.05118 vs 0.04984 RPS). Keep E2 as the current preferred model.
