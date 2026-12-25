# E2 Bayesian optimization (XGBoost)

This is a **24-trial Optuna TPE search** over eight XGBoost hyperparameters, using two expanding chronological folds drawn only from the pre-2023 training data. The 2023-2024 validation period was untouched during tuning. The selected BO parameters were then fitted on all 221,268 training lead rows for validation and separately refitted on all 312,132 pre-2025 labelled lead rows for task prediction.

| Validation result | Initial E2 XGBoost | BO XGBoost |
| --- | ---: | ---: |
| RPS (Group 2's main metric; lower better) | 0.04385 | 0.04390 |
| Log score | 0.56802 | 0.56833 |
| Phase 3+ Brier score | 0.10729 | 0.10725 |
| Accuracy | 0.77134 | 0.76616 |
| Macro F1, phases 1-4 | 0.68681 | 0.67702 |

The BO candidate improved the *inner-fold* RPS, but its later validation RPS was slightly higher (worse) than the initial E2 model. The zone-round bootstrap 95% interval for BO minus initial RPS is [-0.00006, 0.00014], which includes zero. **Keep the initial E2 `final_model.joblib` as the current RPS choice.** It was already refitted on all pre-2025 labelled data. This BO folder preserves another fully trained candidate; neither has a hidden benchmark score.

- [`results.json`](results.json): best settings, folds, and overall scores. [`trials.csv`](trials.csv) and [`study.db`](study.db): all BO trials and resumable study.
- [`validation_model.joblib`](validation_model.joblib), [`validation_predictions.csv.gz`](validation_predictions.csv.gz): selected BO model trained only on early data and scored on later validation.
- [`final_model.joblib`](final_model.joblib): BO model refitted on all pre-2025 labelled rows. [`forecasts.csv`](forecasts.csv): 61,312 task forecasts. Group 2's validator returned `OK: file is valid`. [`model.yaml`](model.yaml): candidate model description.
- [`validation_breakdowns.csv`](validation_breakdowns.csv): scores by country, lead, round, and phase change. [`crisis_calibration.csv`](crisis_calibration.csv): Phase 3+ probability calibration. [`comparison.json`](comparison.json): bootstrap comparison.

Only **one** model should be submitted officially. Reproduce this search with [`bo_tune_xgboost.py`](../bo_tune_xgboost.py); see the project's [`tree_requirements.txt`](../../tree_requirements.txt). The search is bounded to 24 trials, so it is a substantial tuning run, not an exhaustive search over every possible setting.
