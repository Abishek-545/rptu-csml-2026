# E1: tree rainfall-only

This experiment uses the [model-ready tree rainfall-only data](../../../data/Model%20dataset/tree/) with `ipc_phase` as target. Training uses target rounds through 2022-10. Candidate settings were compared on the training-only 2021-02 to 2022-10 time holdout; the selected settings were then fitted on all train rows and evaluated once on the 2023-02 to 2024-10 validation rows.

| Validation metric | Random Forest | XGBoost |
| --- | ---: | ---: |
| RPS (lower is better; main benchmark metric) | 0.0798 | 0.0785 |
| Log score (lower is better) | 0.9040 | 0.8891 |
| Phase 3+ Brier score (lower is better) | 0.1733 | 0.1789 |
| Accuracy | 0.5791 | 0.5829 |
| Macro precision, phases 1-4 | 0.4980 | 0.5488 |
| Macro recall, phases 1-4 | 0.5570 | 0.4423 |
| Macro F1, phases 1-4 | 0.5093 | 0.4301 |

The simple global phase-frequency baseline has validation RPS **0.1156**. This is an internal check, not Group 2's official baseline. **XGBoost** had the lower validation RPS in this experiment.

Files: `results.json` contains the tried settings and all scores; `random_forest_train_model.joblib` and `xgboost_train_model.joblib` are the validation-stage fitted models; `*_validation_predictions.csv.gz` contain their validation probabilities and truth. `final_model.joblib` is the winning model refitted on all pre-2025 labelled rows. `forecasts.csv` contains one five-probability forecast for every benchmark task; Group 2's validator returned `OK: file is valid`. `model.yaml` is the benchmark description template filled for this candidate.

**Only one final model should be submitted** for the team. E1 and E2 are alternative experiments; their `forecasts.csv` files are candidate submissions, not hidden-test scores. The training script is [`train_tree_models.py`](../train_tree_models.py). Do not use any 2025-2026 outcome to choose between them.
