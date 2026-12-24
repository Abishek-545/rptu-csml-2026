# Training guide: rainfall to FEWS NET IPC phase

This guide uses the **zone-level data for all 10 benchmark countries**, not the earlier Cameroon department data. The goal is to forecast the FEWS NET **current-situation IPC phase (1–5)** for every zone, target month, and 1–4 month lead listed in Group 2's `tasks.csv`. Each zone's rainfall was calculated from CHIRPS pixels within its FEWS NET boundary and joined to that zone's IPC history. The data audit found 78,033 labelled zone-rounds, with no missing or duplicate phase joins. The four lead views produce 312,132 model rows; the same observed phase appears at four forecast dates, so these rows are **not 312,132 independent labels**.

The model-ready files below are gzip-compressed CSVs. Read them with `pandas.read_csv(path)`; pandas detects `.gz`. They were made from the audited zone data and share the same row identifiers. `train.csv.gz` has 221,268 rows through October 2022; `validation.csv.gz` has 90,864 rows from February 2023 through October 2024; `all_labelled.csv.gz` has both periods. Each `tasks.csv.gz` has 61,312 unlabelled benchmark rows. Training examples use only labels through October 2024. Preprocessing was fitted on the early training rows only, then applied to validation and task rows.

## 1. Linear and neural network models dataset

Folder: [`data/Model dataset/linear_neural/`](data/Model%20dataset/linear_neural/)

| File | Use |
| --- | --- |
| [`train.csv.gz`](data/Model%20dataset/linear_neural/train.csv.gz) | Fit candidate linear or neural models. |
| [`validation.csv.gz`](data/Model%20dataset/linear_neural/validation.csv.gz) | Select and tune models on later, unseen IPC rounds. |
| [`all_labelled.csv.gz`](data/Model%20dataset/linear_neural/all_labelled.csv.gz) | Refit the selected model after tuning, before producing benchmark forecasts. |
| [`tasks.csv.gz`](data/Model%20dataset/linear_neural/tasks.csv.gz) | Produce predictions for every benchmark task; has no target column. |
| [`preprocessor_fitted_through_2022.joblib`](data/Model%20dataset/linear_neural/preprocessor_fitted_through_2022.joblib) | Saved imputer, scaler, and encoder for reproducing the transformations. |

**Target for labelled files:** `ipc_phase`, the observed FEWS NET phase. Treat it as a 5-class classification target, even though phase 5 does not occur in the available training labels. The model input columns are:

- **Scaled rainfall:** `numeric__rain_lag1`, `numeric__rain_sum_3m`, `numeric__rain_sum_6m`, `numeric__rain_sum_12m`, `numeric__rain_anom_3m`, `numeric__rain_pct_normal_6m`, `numeric__rain_pct_normal_12m`, `numeric__spi_3`, `numeric__spi_6`, `numeric__spi_12`.
- **Scaled lead:** `numeric__lead_months`.
- **Scaled missing-value flags:** `numeric__missingindicator_rain_pct_normal_6m`, `numeric__missingindicator_spi_3`.
- **One-hot country:** `categories__country_code_AF`, `categories__country_code_CM`, `categories__country_code_ET`, `categories__country_code_GT`, `categories__country_code_HT`, `categories__country_code_KE`, `categories__country_code_MZ`, `categories__country_code_NG`, `categories__country_code_SO`, `categories__country_code_ZW`.
- **One-hot area type:** `categories__unit_type_fsc_admin`, `categories__unit_type_fsc_admin_lhz`.

Missing numeric values were filled using training-period medians before scaling. The raw `country_code` and `unit_type` columns remain for checking rows, but pass their one-hot columns to the model. The saved files are already transformed; do not scale or encode them again.
**Version with IPC history:** [`data/Model dataset/linear_neural/ipc_history/`](data/Model%20dataset/linear_neural/ipc_history/) has the same `train.csv.gz`, `validation.csv.gz`, `all_labelled.csv.gz`, and `tasks.csv.gz` names and row split, with six additional model inputs listed below. The four numeric history values are filled from training-period medians and standardized; the two flags remain 0/1. This version keeps all 25 rainfall, lead, and area inputs above.

## 2. Tree model dataset

Folder: [`data/Model dataset/tree/`](data/Model%20dataset/tree/)

| File | Use |
| --- | --- |
| [`train.csv.gz`](data/Model%20dataset/tree/train.csv.gz) | Fit candidate tree or boosted-tree models. |
| [`validation.csv.gz`](data/Model%20dataset/tree/validation.csv.gz) | Select and tune models on later IPC rounds. |
| [`all_labelled.csv.gz`](data/Model%20dataset/tree/all_labelled.csv.gz) | Refit the selected model after tuning. |
| [`tasks.csv.gz`](data/Model%20dataset/tree/tasks.csv.gz) | Produce predictions for every benchmark task; has no target column. |
| [`preprocessor_fitted_through_2022.joblib`](data/Model%20dataset/tree/preprocessor_fitted_through_2022.joblib) | Saved imputer and encoder. |

**Target:** the same `ipc_phase`. **Model inputs:** exactly the 25 columns listed in Section 1. Their names are identical, but here the numeric rainfall and lead values are **imputed but not scaled**. The country and area-type columns are one-hot encoded. The two missing-value flags show where imputation occurred. Use this folder consistently for training, validation, and task prediction.
**Version with IPC history:** [`data/Model dataset/tree/ipc_history/`](data/Model%20dataset/tree/ipc_history/) has the same four file names and row split, with the six additional model inputs below. Its four numeric history values are median-filled but **not scaled**; the two flags are 0/1. It also keeps the original 25 inputs.

### Six additional inputs in both IPC-history versions

- `numeric__ipc_last_phase`: the latest observed phase from a **strictly earlier** IPC reporting month for this zone.
- `numeric__ipc_age_months`: months between that report and the forecast month; this tells the model how stale the phase is.
- `numeric__ipc_mean_last_3`: mean of up to the three latest earlier observed phases (one or two if that is all the zone has).
- `numeric__ipc_delta_last_two`: latest earlier phase minus the phase before it; a positive value means deterioration.
- `numeric__ipc_history_missing`: 1 if there was no earlier phase, otherwise 0.
- `numeric__ipc_two_reports_missing`: 1 if fewer than two earlier phases existed, otherwise 0.

For example, a forecast dated 2024-10-01 cannot use an October 2024 phase; it can use a June 2024 phase. The code uses the team's harmonized zone IPC table, which ends in October 2024, and never reads the current target's label or hidden benchmark truth. Thus the task rows use only older, sometimes stale IPC history; `ipc_age_months` records how old it is. The [builder script](data/Model%20dataset/build_ipc_history_variants.py) and [manifest](data/Model%20dataset/ipc_history_manifest.json) record the rule and fitted statistics. Compare this version against the rainfall-only version on the **same chronological validation rows**. Train and predict using the matching version's files; do not mix versions.

### Which columns are not model inputs?

In all four dataset versions, `forecast_date`, `fnid`, `target_month`, raw `lead_months`, raw `country_code`, and raw `unit_type` identify or describe a row. Keep these for matching predictions back to tasks; the encoded/scaled versions above are the model inputs. `ipc_phase` is the target and must never be passed as an input. Do not use any other IPC or future-phase information as a feature.

## 3. What Issue #2 requires and how to use `tasks.csv`

[Benchmark Issue #2](https://github.com/MLGlobalHealth/rptu-csml-2026/issues/2) and the [benchmark README](https://github.com/Asim-2000/rptu-csml-2026/blob/main/Asim/README.md) define the task. Forecast every row of the benchmark `task_set/tasks.csv`: 10 countries, about 3,832 current FEWS NET areas, four target rounds (October 2025, February/June/October 2026), and 1–4 month lead times. **`tasks.csv` is the unlabelled test/task list, not a labelled test set.** Its hidden true phases are used by the benchmark organisers to score submissions. The prepared `data/Model dataset/<model family>/tasks.csv.gz` already joins rainfall features to every task row; use the corresponding family's task file as model input.

Use a chronological split. Fit/tune using information about periods no later than **31 December 2024**. For each task, inputs may only use information available before its `forecast_date`; the rainfall features here end with the preceding month. Never tune on the 2025–2026 task outcomes. Evaluate candidates on the supplied 2023–2024 validation rounds, then train the chosen model on `all_labelled.csv.gz` and predict the matching `tasks.csv.gz`. If doing additional cross-validation, split by **target month/round**, not by random row: four lead rows can share one target label, and random splitting would leak that label across folds. Refit preprocessing within any new fold; the saved preprocessor was fitted through 2022 for the supplied split.

A benchmark submission is **not a phase number**. Write `forecasts.csv` with exactly `forecast_date,fnid,target_month,p1,p2,p3,p4,p5`: one row per task, where `p1`–`p5` are probabilities for phases 1–5 and sum to 1. Preserve the three row keys from the task table. Give phase 5 a small nonzero probability even if the classifier never saw it, then renormalize; document that choice. Include `model.yaml` using Group 2's template. Run Group 2's `validate_submission.py forecasts.csv tasks.csv` before submission. The primary ranking measure is ranked probability score; log score and a Phase 3+ Brier score are also reported. Compare validation performance with simple baselines and inspect results by country and lead time.

**Data limits:** Rainfall features and joins were checked against the saved zone-level rainfall and Group 2's labels. The original CHIRPS rasters were not available for a separate, pixel-level extraction audit. Some older Ethiopian labels use Group 2's name-based mapping to current zones, so those historical boundaries may differ slightly. The supplied data intentionally keeps those mapped labels. Both points should be reported with the model.
