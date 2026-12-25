# E2: tree rainfall plus past IPC

This experiment uses the [model-ready tree rainfall plus past IPC data](../../../data/Model%20dataset/tree/ipc_history/) with `ipc_phase` as target. Training uses target rounds through 2022-10. Candidate settings were compared on the training-only 2021-02 to 2022-10 time holdout; the selected settings were then fitted on all train rows and evaluated once on the 2023-02 to 2024-10 validation rows.

| Validation metric | Random Forest | XGBoost |
| --- | ---: | ---: |
| RPS (lower is better; main benchmark metric) | 0.0489 | 0.0438 |
| Log score (lower is better) | 0.6337 | 0.5680 |
| Phase 3+ Brier score (lower is better) | 0.1158 | 0.1073 |
| Accuracy | 0.7360 | 0.7713 |
| Macro precision, phases 1-4 | 0.6308 | 0.6878 |
| Macro recall, phases 1-4 | 0.6897 | 0.6945 |
| Macro F1, phases 1-4 | 0.6432 | 0.6868 |

The simple global phase-frequency baseline has validation RPS **0.1156**. This is an internal check, not Group 2's official baseline. **XGBoost** had the lower validation RPS in this experiment.

Files: `results.json` contains the tried settings and all scores; `random_forest_train_model.joblib` and `xgboost_train_model.joblib` are the validation-stage fitted models; `*_validation_predictions.csv.gz` contain their validation probabilities and truth. `final_model.joblib` is the winning model refitted on all pre-2025 labelled rows. `forecasts.csv` contains one five-probability forecast for every benchmark task; Group 2's validator returned `OK: file is valid`. `model.yaml` is the benchmark description template filled for this candidate.

**Only one final model should be submitted** for the team. E1 and E2 are alternative experiments; their `forecasts.csv` files are candidate submissions, not hidden-test scores. The training script is [`train_tree_models.py`](../train_tree_models.py). Do not use any 2025-2026 outcome to choose between them.

## Bayesian optimization follow-up

A [24-trial Optuna TPE search](BO/README.md) tested a wider XGBoost space on two chronological folds. Its held-out RPS was 0.04390 versus this initial model's 0.04385. The difference is tiny and the bootstrap interval includes zero, so this folder's `final_model.joblib` remains our current RPS choice. Both final models were refitted on all pre-2025 labelled rows.
