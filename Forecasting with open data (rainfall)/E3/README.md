# E3: task-like stale IPC experiment

## Why this experiment matters

The supplied benchmark task rows all have past IPC information: **zero of 61,312 task rows have missing IPC-history features**. The first rows are not empty. Their latest available phase is **8-23 months old**, however. In E2's normal validation rows, the median IPC age was only 3 months. E3 tests whether E2's strong validation result survives this difference.

For historical **train and validation** rows, E3 deliberately hides IPC reports newer than 8 months before each `forecast_date`. For **tasks**, it uses every genuinely available earlier report; these already have age 8-23 months. Every phase lookup is strictly before the forecast date. The new rainfall feature uses only months after the last allowed IPC report and before the forecast date. All task inputs are present after training-period imputation and explicit missing-history flags.

## Data and added features

[`data/train.csv.gz`](data/train.csv.gz), [`data/validation.csv.gz`](data/validation.csv.gz), [`data/all_labelled.csv.gz`](data/all_labelled.csv.gz), and [`data/tasks.csv.gz`](data/tasks.csv.gz) contain the same rows and `ipc_phase` target as E2. They have **38 numeric model inputs**: the 25 original rainfall/lead/country/area inputs plus 13 E3 inputs. See [`data/manifest.json`](data/manifest.json) for the exact new column names and imputation medians.

The 13 added inputs are stale-aware latest phase, age, three-phase mean, phase change, same-season prior phase, monthly rainfall anomaly since that phase, three missing-history flags, and sine/cosine of forecast and target month. The rainfall normal is calculated from 1981-2010 for each zone and calendar month. Historical rows with no eligible phase are filled using **training-only medians** and flagged; no missing values remain in any E3 file.

## Held-out stale-history validation

All rows below use the **same 2023-2024 validation labels** and task-like stale IPC information. Lower RPS is better. The original E2 score of 0.04385 used recent IPC and is therefore a different, easier validation condition.

| Model | RPS | Accuracy |
| --- | ---: | ---: |
| Existing E2 XGBoost, stale inputs | 0.04984 | 0.728 |
| E3 XGBoost, stale IPC only | 0.05247 | 0.718 |
| E3 XGBoost, added features | 0.05118 | 0.721 |
| E3 LightGBM, added features | 0.05310 | 0.713 |
| E3 Random Forest, added features | 0.05660 | 0.709 |
| E3 XGBoost, recent + stale augmentation | 0.05049 | 0.725 |

The extra E3 features improved stale-only XGBoost, but **did not beat the existing E2 model when E2 was given the same stale inputs**. E3 full minus E2 stale RPS was 0.00133; a 300-resample zone-round bootstrap 95% interval was [0.00085, 0.00178]. Keep **E2's original final model** as the current choice. Hidden benchmark truth is unavailable, so no task score can be claimed.

[`results.json`](results.json) has all metrics and settings; [`stale_validation_breakdowns.csv`](stale_validation_breakdowns.csv) breaks the comparison down by country, lead, and IPC age. Model files and validation predictions are saved here. [`final_model.joblib`](final_model.joblib) is E3's best candidate refitted on all 312,132 pre-2025 labelled lead rows, and [`forecasts.csv`](forecasts.csv) covers all 61,312 benchmark tasks. Group 2's validator returned `OK: file is valid`; this is **a candidate, not our selected official submission**.

Reproduce the data with [`build_e3_data.py`](build_e3_data.py), then models with [`train_e3.py`](train_e3.py) and the augmentation test with [`train_augmented.py`](train_augmented.py). Install the project's [`tree_requirements.txt`](../tree_requirements.txt). The original CHIRPS raster extraction was not independently rechecked in this experiment.
