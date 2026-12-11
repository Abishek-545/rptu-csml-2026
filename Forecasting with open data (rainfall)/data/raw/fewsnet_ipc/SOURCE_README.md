# Famine Forecast Benchmark: Task Set

This benchmark compares every group's famine forecasts on the same tasks, against the same ground truth, with the same scoring. You can use any data and any method: satellite imagery, climate, prices, news, or anything else. What is fixed is **what you predict** and **the format you submit it in**.

---

## 1. What you are predicting

For each area and target month in `tasks.csv`, predict the **IPC phase (1–5) that FEWS NET will record** as the current situation (CS) for that area in that month.

- **Phases:** 1 Minimal, 2 Stressed, 3 Crisis, 4 Emergency, 5 Famine.
- **Ground truth:** FEWS NET's current-situation classification ([FEWS NET Data Warehouse](https://fdw.fews.net/api/)).
- **Countries (10):** Afghanistan (AF), Cameroon (CM), Ethiopia (ET), Guatemala (GT), Haiti (HT), Kenya (KE), Mozambique (MZ), Nigeria (NG), Somalia (SO), Zimbabwe (ZW). See section 7 for how they were chosen.
- **Areas:** about 3,800 FEWS NET areas. In Ethiopia these are districts; elsewhere mostly livelihood zones within districts. The exact list is in `areas.csv`.
- **Target months (4):** October 2025, February 2026, June 2026, October 2026.
- **Lead times:** each target is forecast 1, 2, 3 and 4 months ahead. For October 2025, the forecast dates are 1 September, 1 August, 1 July and 1 June 2025.
- **Total:** about 61,000 forecasts (the exact number is the row count of `tasks.csv`).

**Why only February, June and October?** FEWS NET records the current situation only in those months. A forecast for any other month could never be checked. You may model monthly internally, but submit only the rows in `tasks.csv`.

**You submit probabilities, not a single phase.** For example "60% Phase 3, 20% Phase 4, …". This shows how certain your model is, and lets the scoring reward honest uncertainty (Murphy, 1993, _What is a good forecast?_).

---

## 2. Information cutoffs: the same for every group

Two fixed rules apply to everyone, whatever data you use.

| Rule                   | Date                                 | Applies to                                                                                                   |
| ---------------------- | ------------------------------------ | ------------------------------------------------------------------------------------------------------------ |
| **1. Training cutoff** | **31 December 2024**                 | Everything used to **train or tune** your model: phases and input data. Your model is frozen after this date |
| **2. Input cutoff**    | **The `forecast_date` of each task** | The input data your frozen model **reads** to make that forecast                                             |

**Rule 1:** fit, tune and select your model using only data about periods up to 31 December 2024. Nothing from 2025 or 2026 may influence the model itself: not its parameters, features, thresholds or model choice.

**Rule 2:** for a task with `forecast_date` 2025-07-01, you may feed your frozen model data about any period up to **30 June 2025**: satellite images, rainfall, prices, news, or FEWS NET data. Nothing about July 2025 or later. The rule is the same for every source, regardless of when that source actually publishes.

**Use data as it was at the time.** Some datasets are revised or re-estimated later (for example, imputed price series). Where possible, use values that existed at the time. Where that is not possible, mention it under `notes` in `model.yaml`.

FEWS NET current situations newer than `truth_train.csv` may be used as **inputs** under rule 2, but not for training under rule 1.

---

## 3. What you are given

All files are in the `task_set/` folder.

### `tasks.csv`: what to forecast (one row per forecast)

| Column          | Meaning                                                | Example          |
| --------------- | ------------------------------------------------------ | ---------------- |
| `forecast_date` | The date your forecast is made: the information cutoff | `2025-07-01`     |
| `fnid`          | FEWS NET area code                                     | `SO2016C3190309` |
| `target_month`  | The month you are forecasting                          | `2025-10`        |
| `lead_months`   | Months between forecast date and target month (1–4)    | `3`              |
| `country_code`  | Country                                                | `SO`             |

### `truth_train.csv`: training labels (FEWS NET current situations to October 2024)

Your own data (satellite, prices, climate, news) provides the model's **inputs**. This file provides the **phases your model learns to predict**. Everyone trains against the same cleaned labels. FEWS NET published nothing between October 2024 and October 2025, so this file ends in October 2024 although the training cutoff is 31 December 2024.

| Column                 | Meaning                                                                                                                                                                 |
| ---------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `country_code`         | Country                                                                                                                                                                 |
| `fnid`                 | FEWS NET area code **as it was at the time** (boundaries have changed over the years)                                                                                   |
| `geographic_unit_name` | Area name                                                                                                                                                               |
| `unit_type`            | `fsc_admin_lhz` (livelihood zone × district) or `fsc_admin` (district)                                                                                                  |
| `target_month`         | Month the phase applies to                                                                                                                                              |
| `phase`                | Observed IPC phase (1–5)                                                                                                                                                |
| `assistance`           | `True` if FEWS NET judged the phase would be at least one phase worse without humanitarian aid (the "!" on FEWS NET maps)                                               |
| `reporting_date`       | Date of the FEWS NET report                                                                                                                                             |
| `area_in_test_set`     | `True` if this `fnid` is one of the current task areas                                                                                                                  |
| `fnid_current`         | The **current** area this row belongs to. Use this column to link history to the task areas. Empty if the old area cannot be linked                                     |
| `link`                 | How `fnid_current` was set: `same_fnid` (same area code), `matched_by_name` (Ethiopia: older district linked by its name; boundaries may differ slightly), `not_linked` |

**For training on the current areas, use rows where `fnid_current` is filled.** Leave out `matched_by_name` rows if you want only exact matches.

### `areas.csv`: the task areas

| Column                                                      | Meaning                                                       |
| ----------------------------------------------------------- | ------------------------------------------------------------- |
| `country_code`, `fnid`, `geographic_unit_name`, `unit_type` | As above                                                      |
| `ADMIN1`, `ADMIN2`, `ADMIN3`                                | Region, district and sub-district names, where available      |
| `LZCODE`, `LZNAME`                                          | Livelihood-zone code and name, where available                |
| `has_shape`                                                 | `True` if the area has an outline in `areas.geojson` (all do) |

### `areas.geojson` and `areas_simplified.geojson`: area outlines

Polygons for every task area, keyed by `fnid`, in WGS84 (EPSG:4326). Use `areas.geojson` (large, roughly 100 MB) to aggregate gridded data such as satellite imagery or rainfall to each area. `areas_simplified.geojson` is a lighter version for maps only.

### Helper files

| File                     | Use                                                                                                                                                                      |
| ------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `sample_submission.csv`  | Exactly the rows and columns your `forecasts.csv` must have, with equal probabilities (0.2 each). A format example, not a forecast: replace the probabilities with yours |
| `model_template.yaml`    | Copy, rename to `model.yaml`, and fill in                                                                                                                                |
| `validate_submission.py` | Checks your file before you submit: `python validate_submission.py forecasts.csv tasks.csv`. It prints `OK: file is valid` or the errors to fix                          |

### `fewsnet_projections.csv` (optional): FEWS NET's own forecasts

| Column                               | Meaning                                                        |
| ------------------------------------ | -------------------------------------------------------------- |
| `country_code`, `fnid`               | As above                                                       |
| `scenario`                           | `ML1` (near-term projection) or `ML2` (medium-term projection) |
| `reporting_date`                     | When the projection was published                              |
| `projection_start`, `projection_end` | The period the projected phase applies to                      |
| `phase`                              | Projected IPC phase                                            |
| `assistance`                         | As above                                                       |

You may use these as inputs, but only rows with `reporting_date` before your `forecast_date`. If you do, say so in `model.yaml`: results built on FEWS NET's projections are reported separately from fully independent ones.

---

## 4. What you submit

Each group submits **one model**. Put two files in `submissions/<team>/`, for example `submissions/3A-climate/`.

### `forecasts.csv`: one row per task

**Template:** the first three rows of a submission might look like this:

```csv
forecast_date,fnid,target_month,p1,p2,p3,p4,p5
2025-06-01,SO2016C3190309,2025-10,0.02,0.28,0.50,0.17,0.03
2025-07-01,SO2016C3190309,2025-10,0.01,0.20,0.57,0.19,0.03
2025-08-01,SO2016C3190309,2025-10,0.01,0.12,0.62,0.22,0.03
```

The same rows as a table:

| forecast_date | fnid           | target_month | p1   | p2   | p3   | p4   | p5   | How to read it                                                                          |
| ------------- | -------------- | ------------ | ---- | ---- | ---- | ---- | ---- | --------------------------------------------------------------------------------------- |
| 2025-06-01    | SO2016C3190309 | 2025-10      | 0.02 | 0.28 | 0.50 | 0.17 | 0.03 | Made on 1 June 2025, 4 months ahead: 50% chance this area is in Phase 3 in October 2025 |
| 2025-07-01    | SO2016C3190309 | 2025-10      | 0.01 | 0.20 | 0.57 | 0.19 | 0.03 | Same area and target, 3 months ahead, using data up to June: more confident in Phase 3  |
| 2025-08-01    | SO2016C3190309 | 2025-10      | 0.01 | 0.12 | 0.62 | 0.22 | 0.03 | 2 months ahead: Phase 2 now less likely                                                 |

`SO2016C3190309` is the Addun Pastoral area in Somalia. The probabilities are made-up examples. Each row's five probabilities sum to 1. A full submission has one such row for every row in `tasks.csv`, in any order.

| Column                                  | Meaning                                                                   |
| --------------------------------------- | ------------------------------------------------------------------------- |
| `forecast_date`, `fnid`, `target_month` | Copied from `tasks.csv`                                                   |
| `p1` … `p5`                             | Your probability for each phase. Each between 0 and 1; each row sums to 1 |

Rules:

- Exactly these 8 columns.
- One row for **every** task in `tasks.csv`. If your data cannot cover a country, tell us early; you will then be compared on the tasks you cover.
- Avoid a probability of exactly 0 for any phase. If that phase occurs, the log score becomes infinite. Probabilities are floored at 0.001 for scoring.
- If your model only predicts a single phase, convert it to probabilities and mention it under `notes` in `model.yaml`. It will be marked as converted.

### `model.yaml`: a short description

```yaml
team: 3A-climate
data_sources: CHIRPS rainfall, MODIS vegetation index
method: gradient boosting on lagged rainfall and vegetation features
uses_fewsnet_projections: no
notes: # optional: anything we should know, e.g. probabilities converted from a single phase, or data revised after the fact
```

---

## 5. How we benchmark

### Step 1: validation

Every submission is checked automatically: columns, every task present, probabilities valid and summing to 1. Files that fail are returned with the error.

### Step 2: matching to the truth

Each forecast row is matched to FEWS NET's current situation for the same `fnid` and `target_month`. The test truth (October 2025 to October 2026) is not shared. Everyone is scored on the same truth rows.

### Step 3: baselines

Built by us in the same format and scored the same way:

| Baseline        | How it forecasts                                                                                                                 |
| --------------- | -------------------------------------------------------------------------------------------------------------------------------- |
| **Persistence** | The latest phase published before the forecast date ("nothing changes"), as 0.8 on that phase and 0.1 on each neighbouring phase |
| **Climatology** | Each area's historical share of each phase in `truth_train.csv`                                                                  |
| **FEWS NET**    | FEWS NET's ML2 projection published before the forecast date whose window contains the target month, converted like persistence  |

### Step 4: scores

All three are lower-is-better and reward honest probabilities:

| Metric                             | What it measures                                                                                                                                             |
| ---------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| **Ranked probability score (RPS)** | How far your probabilities were from the true phase, counting near misses (Phase 3 vs 4) as less bad than far misses (Phase 1 vs 4). **Main ranking metric** |
| **Log score**                      | How much probability you put on the phase that occurred                                                                                                      |
| **Brier score, Phase 3+**          | How well you called crisis (Phase 3 or worse) versus no crisis                                                                                               |

We also report **skill vs persistence** = 1 − (your score ÷ persistence's score). Above 0 means better than assuming nothing changes.

### Step 5: breakdowns

Results are reported by **country**, **lead time** (1–4 months), **round**, and separately for areas where the **phase changed** versus stayed the same, which is what early warning is for. We also report **calibration**: when you say 70%, does it happen 70% of the time? Areas flagged "!" (aid holding the phase down) are scored as published and also reported separately.

### Step 6: uncertainty

Differences between groups are tested with a bootstrap over areas and rounds, and reported with 95% confidence intervals. Small differences may not be meaningful.

---

## 6. Things to know about the data

- **No FEWS NET data from November 2024 to September 2025.** FEWS NET went offline in late January 2025 during the US foreign-aid freeze and resumed mid-2025. That is why the test starts in October 2025, and why the latest information available for October 2025 forecasts is a year old.
- **Area boundaries have changed.** Kenya switched from districts to livelihood zones in 2016, Mozambique in 2017, and Ethiopia redrew its districts several times (latest in 2023). Use `fnid_current` to link history to today's areas.
- **Phase 5 is very rare** and Phase 4 is uncommon in most countries. Still give every phase a small probability.
- **Countries differ a lot.** Haiti and Somalia are the most severe (most area-rounds at Phase 3 or worse in the test period); Mozambique is the mildest. Zimbabwe changes phase most often. Expect results to vary by country; scores are reported per country.
- **Three countries are outside Africa** (Afghanistan, Guatemala, Haiti). Check early that your data source covers them; if it cannot, tell us and you will be compared on the countries you cover.
- **Training history per current area** (median rounds, approximate): Kenya 26, Somalia 25, Haiti 19, Afghanistan 17, Ethiopia 16 (after name linking), Guatemala 16, Cameroon 15, Zimbabwe 12, Mozambique 11, Nigeria 11.

---

## 7. How the countries were chosen

All 49 countries FEWS NET has ever covered were screened against six criteria fixed in advance. Countries passing all six were selected.

| #   | Criterion         | Threshold                                                                                       |
| --- | ----------------- | ----------------------------------------------------------------------------------------------- |
| C1  | Test coverage     | Truth in all 4 test rounds for at least 95% of area-rounds                                      |
| C2  | Training depth    | Median of at least 10 past rounds per current area                                              |
| C3  | Crisis cases      | Phase 3+ in at least 10% of area-rounds, since 2016 and in the test period                      |
| C4  | Variation         | Phase changes in at least 10% of consecutive rounds, and at most 90% of area-rounds at Phase 3+ |
| C5  | Data quality      | At most 5% of current-situation rows with an empty phase                                        |
| C6  | FEWS NET baseline | FEWS NET's ML2 forecast available for at least 50% of test rows                                 |

Ethiopia is a documented exception: it fails C2 only because its districts were redrawn in 2023, and passes once older districts are linked by name. Well-known crisis countries such as Sudan, South Sudan, Yemen and DR Congo were excluded by these criteria: missing test rounds, boundary changes during the test period, almost no phase variation, or too many unclassified areas.

---

## 8. Questions

Comment on the Project 2 issue on the main course repository or contact m.asimkhaskheli@gmail.com. Please report data problems early: a fix applied to the task set benefits every group.
