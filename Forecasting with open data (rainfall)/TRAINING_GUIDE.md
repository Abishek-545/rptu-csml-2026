# Training guide: rainfall forecasts of IPC phase

## Goal and data

Predict the FEWS NET **current-situation IPC phase (1–5)** for every forecast in Group 2's [benchmark `tasks.csv`](https://github.com/Asim-2000/rptu-csml-2026/blob/main/Asim/tasks.csv). The unit is a **FEWS NET zone**, across 10 countries. CHIRPS rainfall was averaged inside each zone; the training labels come from Group 2's [FEWS NET `truth_train.csv`](https://github.com/Asim-2000/rptu-csml-2026/blob/main/Asim/truth_train.csv). This is the zone-level work required by the professor, not the older Cameroon department dataset.

For the Python loading example below, install `pandas` and `numpy` (`pip install pandas numpy`); install the library for your chosen model separately.

There are **four ready-to-use dataset versions**: linear/neural or tree, each with rainfall-only or rainfall plus past IPC information. Use **one version's files together**. All files are gzip-compressed CSVs: `pandas.read_csv("file.csv.gz")` reads them directly. They are already imputed and encoded; linear/neural numeric inputs are also scaled. **Do not preprocess the supplied model columns again.**

Each version contains the same rows: 221,268 training rows (target rounds through 2022-10), 90,864 validation rows (2023-02 through 2024-10), 312,132 rows in `all_labelled` (both periods), and 61,312 unlabelled benchmark tasks. Four different lead times can share the same zone and observed target phase. Split by **target round**, never randomly by row.

## 1. Choose one version and open its files

| Version | Train | Validate | Final fit after tuning | Benchmark input |
| --- | --- | --- | --- | --- |
| **Linear/neural, rainfall only** | [`train.csv.gz`](data/Model%20dataset/linear_neural/train.csv.gz) | [`validation.csv.gz`](data/Model%20dataset/linear_neural/validation.csv.gz) | [`all_labelled.csv.gz`](data/Model%20dataset/linear_neural/all_labelled.csv.gz) | [`tasks.csv.gz`](data/Model%20dataset/linear_neural/tasks.csv.gz) |
| **Linear/neural, rainfall + IPC history** | [`train.csv.gz`](data/Model%20dataset/linear_neural/ipc_history/train.csv.gz) | [`validation.csv.gz`](data/Model%20dataset/linear_neural/ipc_history/validation.csv.gz) | [`all_labelled.csv.gz`](data/Model%20dataset/linear_neural/ipc_history/all_labelled.csv.gz) | [`tasks.csv.gz`](data/Model%20dataset/linear_neural/ipc_history/tasks.csv.gz) |
| **Tree, rainfall only** | [`train.csv.gz`](data/Model%20dataset/tree/train.csv.gz) | [`validation.csv.gz`](data/Model%20dataset/tree/validation.csv.gz) | [`all_labelled.csv.gz`](data/Model%20dataset/tree/all_labelled.csv.gz) | [`tasks.csv.gz`](data/Model%20dataset/tree/tasks.csv.gz) |
| **Tree, rainfall + IPC history** | [`train.csv.gz`](data/Model%20dataset/tree/ipc_history/train.csv.gz) | [`validation.csv.gz`](data/Model%20dataset/tree/ipc_history/validation.csv.gz) | [`all_labelled.csv.gz`](data/Model%20dataset/tree/ipc_history/all_labelled.csv.gz) | [`tasks.csv.gz`](data/Model%20dataset/tree/ipc_history/tasks.csv.gz) |

**What the three labelled files do:** Fit candidate models and try hyperparameters on `train.csv.gz` (IPC rounds through October 2022). Use `validation.csv.gz` (February 2023 to October 2024) only to score and choose among those candidates; do not fit candidates on its rows. After choosing the model and settings, fit a **new final model** on `all_labelled.csv.gz`, which combines train and validation rows. Use that final model to predict `tasks.csv.gz`. The task file has no IPC labels, so it cannot be used to fit a model or measure accuracy locally.

**Target for every labelled file:** `ipc_phase`, an integer phase. It is absent from each `tasks.csv.gz` because those outcomes are hidden for benchmarking. Observed training phases are 1–4; no phase 5 appears, but the submission still requires a probability for phase 5.

### Exact model input columns

The **25 base columns** below are the *complete* model input list for **both rainfall-only versions**. They also form the first 25 inputs for **both IPC-history versions**. Their column names are identical in all four files; numeric values are standardized in the linear/neural versions and unscaled in the tree versions.

```text
numeric__rain_lag1
numeric__rain_sum_3m
numeric__rain_sum_6m
numeric__rain_sum_12m
numeric__rain_anom_3m
numeric__rain_pct_normal_6m
numeric__rain_pct_normal_12m
numeric__spi_3
numeric__spi_6
numeric__spi_12
numeric__lead_months
numeric__missingindicator_rain_pct_normal_6m
numeric__missingindicator_spi_3
categories__country_code_AF
categories__country_code_CM
categories__country_code_ET
categories__country_code_GT
categories__country_code_HT
categories__country_code_KE
categories__country_code_MZ
categories__country_code_NG
categories__country_code_SO
categories__country_code_ZW
categories__unit_type_fsc_admin
categories__unit_type_fsc_admin_lhz
```

Rainfall columns cover the last month, recent sums, departures from normal, and standardized precipitation indices (SPI). `numeric__lead_months` tells the model whether the forecast is 1–4 months ahead. The two missing-indicator columns record where a rainfall statistic needed imputation. Country and zone type are one-hot encoded.

**Exactly which columns to pass for each version:**

| Version | Model inputs | Target |
| --- | --- | --- |
| Linear/neural, rainfall only | The 25 base columns above | `ipc_phase` |
| Tree, rainfall only | The same 25 base columns above | `ipc_phase` |
| Linear/neural, rainfall + IPC history | The 25 base columns above **plus the six columns below** (31 total) | `ipc_phase` |
| Tree, rainfall + IPC history | The same 25 base columns **plus the six columns below** (31 total) | `ipc_phase` |

The **six extra columns** in *both* IPC-history versions are:

```text
numeric__ipc_last_phase
numeric__ipc_age_months
numeric__ipc_mean_last_3
numeric__ipc_delta_last_two
numeric__ipc_history_missing
numeric__ipc_two_reports_missing
```

`ipc_last_phase` is the latest phase from an earlier reporting month; `ipc_age_months` says how many months old it is; `ipc_mean_last_3` averages up to three earlier observed phases; and `ipc_delta_last_two` is the latest minus the previous phase (positive means worsening). The two flags mark zones with no earlier phase or fewer than two earlier phases. Numeric history values are filled from training-period medians; they are also scaled in the linear/neural version. **A phase from the forecast month or later is never used.** The supplied IPC history ends in 2024-10, so task-time IPC information may be old; the age feature captures this. See the [IPC builder](data/Model%20dataset/build_ipc_history_variants.py) and [fitted-statistics manifest](data/Model%20dataset/ipc_history_manifest.json).

## 2. Train and validate

1. Pick a model family and one of its two versions. Load that version's `train.csv.gz` and `validation.csv.gz`. Fit candidates on train; use validation to choose hyperparameters and compare rainfall-only against IPC-history models. The **ranked probability score (RPS)** is the benchmark's main metric; also inspect results by country and lead time.
2. Select exactly the columns listed above for that version. Use `ipc_phase` as `y`. The short code below loads model-ready numeric arrays directly:

```python
from pathlib import Path
import pandas as pd

folder = Path("Forecasting with open data (rainfall)/data/Model dataset/tree/ipc_history")
train = pd.read_csv(folder / "train.csv.gz")
valid = pd.read_csv(folder / "validation.csv.gz")
features = [c for c in train if c.startswith(("numeric__", "categories__"))]
assert len(features) == 31  # 25 for either rainfall-only version
assert features == [c for c in valid if c.startswith(("numeric__", "categories__"))]
X_train, y_train = train[features].to_numpy(dtype="float32"), train["ipc_phase"].to_numpy()
X_valid, y_valid = valid[features].to_numpy(dtype="float32"), valid["ipc_phase"].to_numpy()
# Fit your classifier on X_train, y_train; evaluate its probabilities on X_valid, y_valid.
```

3. **Only after model selection**, fit the selected model on that same version's `all_labelled.csv.gz` and predict its `tasks.csv.gz`. Those tables use the same preprocessing fitted on the early training period, so their columns already match. If you create new time folds and refit preprocessing, do it *inside each training fold* and transform its validation rows separately.

The training cutoff in the [benchmark rules](https://github.com/Asim-2000/rptu-csml-2026/blob/main/Asim/README.md) is **31 December 2024**. A task may use inputs only from before its `forecast_date`. The rainfall inputs here use months before that date. Do not tune the model with 2025–2026 outcomes.

## 3. Complete the benchmark `tasks.csv` task

Group 2's original [`tasks.csv`](https://github.com/Asim-2000/rptu-csml-2026/blob/main/Asim/tasks.csv) is the **unlabelled test/task list**, not a labelled test set. It gives the zone, forecast date, target month, and lead time for each required prediction. The four prepared `tasks.csv.gz` files above have the model inputs for **every** one of its 61,312 rows. The benchmark organisers keep the true phases and will score your submission. You cannot calculate a test score locally.

Produce one `forecasts.csv` row for each task with **exactly** `forecast_date,fnid,target_month,p1,p2,p3,p4,p5`. `p1`–`p5` are probabilities for phases 1–5; each must be between 0 and 1 and each row must sum to 1. Preserve the three row keys from the task table. Match classifier output columns to their phase labels (`model.classes_` for scikit-learn); since phase 5 is absent in training, assign it a small nonzero probability and renormalize. Use Group 2's [`sample_submission.csv`](https://github.com/Asim-2000/rptu-csml-2026/blob/main/Asim/sample_submission.csv) for the exact layout. Add `model.yaml` from their [template](https://github.com/Asim-2000/rptu-csml-2026/blob/main/Asim/model_template.yaml). Before submission, run their [validator](https://github.com/Asim-2000/rptu-csml-2026/blob/main/Asim/validate_submission.py): `python validate_submission.py forecasts.csv tasks.csv`, using the **original** Group 2 `tasks.csv` as its second argument.

For a scikit-learn classifier, this is the final prediction pattern after you have selected its settings. Use the same `folder` and `features` as in Section 2; for a neural network, map its five output probabilities to `p1`–`p5` in the same way.

```python
import numpy as np

labelled = pd.read_csv(folder / "all_labelled.csv.gz")
tasks = pd.read_csv(folder / "tasks.csv.gz")
model.fit(labelled[features].to_numpy(dtype="float32"), labelled["ipc_phase"])
raw = model.predict_proba(tasks[features].to_numpy(dtype="float32"))
p = np.full((len(tasks), 5), 0.001)
for i, phase in enumerate(model.classes_):
    p[:, int(phase) - 1] = raw[:, i]
p = np.maximum(p, 0.001)
p /= p.sum(axis=1, keepdims=True)
submission = tasks[["forecast_date", "fnid", "target_month"]].copy()
for phase in range(1, 6):
    submission[f"p{phase}"] = p[:, phase - 1]
submission.to_csv("forecasts.csv", index=False)
```
## Data checks and limits

The [quality report](data/Model%20dataset/model_data_quality_report.json) covers all 16 model-ready files: **zero empty cells**, finite numeric inputs, unique rows, valid labels, disjoint training/validation rounds, and an exact match to the current Group 2 task keys. The 10 engineered rainfall features and zone-to-IPC joins were checked independently against the saved source tables. Original CHIRPS rasters were unavailable for a separate pixel-level extraction check. Some old Ethiopian IPC labels use Group 2's name-based mapping to current zones, whose historical boundaries may differ slightly. Record these limits in `model.yaml`.