# Forecasting with open data (rainfall)

Monthly CHIRPS rainfall for Cameroon's 58 departments (1981-01 to 2026-10), cleaned, turned into forecasting features and joined to the FEWS NET food-security phase (IPC) that the project forecasts. The code is modular: another country needs only a different ISO3 code.

**Start here:**
- [`reports/project_summary.pdf`](reports/project_summary.pdf): 3-page overview of everything done.
- [`reports/data_reference.pdf`](reports/data_reference.pdf): every column with an example value, how each derived column is calculated, and what every file is.
- [`reports/eda_and_features_explained.pdf`](reports/eda_and_features_explained.pdf): every plot and feature explained.
- **Final modelling table:** [`data/processed/cmr_adm2_rainfall_features_ipc.csv`](data/processed/cmr_adm2_rainfall_features_ipc.csv).

## Main CSV files (all in `data/`)
| File | Rows | Use it for |
|---|---|---|
| [`data/processed/cmr_adm2_rainfall_features_ipc.csv`](data/processed/cmr_adm2_rainfall_features_ipc.csv) | 31,900 | **Main file for modelling**: department × month with rainfall features and IPC phases |
| [`data/processed/cmr_adm2_chirps_monthly_1981-01_2026-10_clean.csv`](data/processed/cmr_adm2_chirps_monthly_1981-01_2026-10_clean.csv) | 31,900 | **Main clean rainfall data**: monthly rainfall per department, with quality flags |
| [`data/processed/cmr_adm2_rainfall_features.csv`](data/processed/cmr_adm2_rainfall_features.csv) | 31,900 | Rainfall features only, without IPC |
| [`data/processed/cmr_adm2_ipc.csv`](data/processed/cmr_adm2_ipc.csv) | 870 | IPC phase per department per round |
| [`data/preprocessed/cmr_adm2_chirps_monthly_1981-01_2026-10.csv`](data/preprocessed/cmr_adm2_chirps_monthly_1981-01_2026-10.csv) | 31,900 | Rainfall straight from the satellite maps, before cleaning |

Raw inputs (satellite maps, borders, HFID, Group 2's IPC files) are in `data/raw/`. Every file is described in [`reports/data_reference.pdf`](reports/data_reference.pdf).

## Scope and geography
Everything is **Cameroon only** (ISO3 `CMR`).

| Level | Count | Role |
|---|---|---|
| Admin 1 (regions) | 10 | Each contains several departments; used for plots and regional analysis (`adm1_name`) |
| **Admin 2 (departments)** | **58** | **Main level**: all rainfall data, features and the modelling table (`adm2_id`, `adm2_name`) |
| FEWS NET zones | 96 | Livelihood-zone areas inside the departments (1–4 each). FEWS NET reports the IPC phase per zone; we combine zones back up to Admin 2 |

Group 2's IPC data covers 10 countries. `make_ipc.py` keeps only Cameroon's rows (code `CM`).

## Pipeline at a glance
| Step | Command | Output |
|---|---|---|
| 1. Download + extract rainfall per department | `python run_pipeline.py --iso3 CMR --level ADM2 --start 1981-01 --end 2026-10` | `data/preprocessed/cmr_adm2_chirps_monthly_1981-01_2026-10.csv` |
| 2. Clean | `python clean_data.py data/preprocessed/cmr_adm2_chirps_monthly_1981-01_2026-10.csv` | `data/processed/..._clean.csv`, `_clean_wide.csv`, `_quality_report.json` |
| 3. Match names to HFID | `python make_crosswalk.py --iso3 CMR` | `data/processed/cmr_adm2_crosswalk_hfid.csv` |
| 4. Build features | `python make_features.py` | `data/processed/cmr_adm2_rainfall_features.csv` |
| 5. Add IPC phases | `python make_ipc.py --iso3 CMR` | `data/processed/cmr_adm2_rainfall_features_ipc.csv` and 3 IPC tables |
| 6. Record sources | `python make_manifest.py` | `data/raw/MANIFEST.json` |
| Check | `pytest -q` | 17 tests (data checks, a no-leakage test, IPC mapping) |

All data, raw inputs included, is already in this folder, so you can start straight from the notebooks or the CSVs. Step 1 re-downloads only missing months.

## Setup
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pip install pytest ipykernel   # for tests and notebooks
```

## Project layout
```
data/
  raw/            downloaded inputs, never edited (CHIRPS, boundaries, HFID, Group 2 IPC, MANIFEST.json)
  preprocessed/   rainfall per department x month, before cleaning
  processed/      clean tables, features, IPC tables, final modelling table
rainfall/         reusable code: chirps, boundaries, zonal, clean, crosswalk, features, ipc, plots
notebooks/        explore_data.ipynb (check the data), 02_eda_and_features.ipynb (plots + features)
reports/          figures/ (8 PNGs), 3 explanation PDFs and the scripts that build them
tests/            test_rainfall.py, test_features.py, test_ipc.py
run_pipeline.py, clean_data.py, make_crosswalk.py, make_features.py, make_ipc.py, make_manifest.py
```
Data flows in one direction, raw → preprocessed → processed, and no step writes back to an earlier folder. See [`data/README.md`](data/README.md).

## 1. Rainfall extraction (`run_pipeline.py`)
1. **Boundaries:** geoBoundaries gbOpen (CC BY 4.0). Cameroon ADM2 has 60 shapes, because Sanaga-Maritime and Ndian are each split in two. These are merged into **58 departments**, and each department is assigned the region it overlaps most.
2. **Rainfall:** CHIRPS v3.0 monthly Africa GeoTIFFs (0.05° ≈ 5.5 km, mm/month) from `https://data.chc.ucsb.edu/products/CHIRPS/v3.0/monthly/africa/tifs/`. Each file is cropped to the country (+0.1°); values are unchanged.
3. **Aggregation:** the mean of all pixels whose centre lies inside the department. Every department has at least 9 pixels.

Notes:
- Ocean pixels are `-9999` but not declared in the files, so the code sets this explicitly.
- The server rate-limits downloads (HTTP 429), so the downloader retries with backoff and uses 2 parallel downloads.
- The latest CHIRPS months can be revised; re-download them before final modelling.
- For another country, change `--iso3` (e.g. `NGA`); outside Africa, add `--region global`.

## 2. Cleaning (`clean_data.py`, code in `rainfall/clean.py`)
1. Standardise names and IDs, and parse dates.
2. Stop with an error if one department-month has two different values; never silently pick one.
3. Negative values (leftover `-9999`) become missing.
4. Make the panel complete: every department × every month.
5. Flag gaps with `is_missing`. Gaps are **not** interpolated, because that would use next month's rain (leakage).
6. Flag outliers with `is_outlier`: robust z-score above 5 **and** more than 50 mm from the median for that department and calendar month. This is a quality flag only, never a model input.

**Result:** 31,900 rows (58 × 550 months), no duplicates, no negative values, no missing values. 56 outliers were flagged and kept, because they are real unusual months: Jan 1982 alone accounts for 16 of them. Mean annual rainfall ranges from about 545 mm (Logone-et-Chari) to about 3,430 mm (Wouri).

## 3. Link to HFID (`make_crosswalk.py`)
HFID (https://zenodo.org/records/15017473, v1.1.1) uses French GADM names. All 58 departments match: 55 automatically and 3 by a manual rule (Kadei = Kadey, Kupe-Manenguba = Koupé Manengouba, Nyong-et-So = Nyong et So'o). The crosswalk adds `hfid_admin1` and `hfid_admin2` to the clean table.

## 4. Plots and features (`notebooks/02_eda_and_features.ipynb`, `make_features.py`)
The notebook makes 8 figures in `reports/figures/` (code in `rainfall/plots.py`). Features are built in `rainfall/features.py`, with one row per department per month t:

| Feature | Meaning |
|---|---|
| `rain_lag1` | rain in month t−1 (mm) |
| `rain_sum_3m/6m/12m` | total rain over the 3/6/12 months before t (mm) |
| `rain_anom_3m` | 3-month total minus its 1981–2010 normal (mm) |
| `rain_pct_normal_6m/12m` | 6/12-month total as % of normal |
| `spi_3/6/12` | Standardized Precipitation Index (gamma-based, fitted on 1981–2010) |

Every feature uses months ≤ t−1 only (enforced by `tests/test_features.py`). Normals come from 1981–2010, before the first label. Recommended starting set: `spi_3`, `spi_6`, `spi_12`, `rain_sum_6m`; the others are near-duplicates (ρ ≥ 0.95).

## 5. IPC phases from Group 2 (`make_ipc.py`, code in `rainfall/ipc.py`)
Source: Group 2's benchmark task set (github.com/Asim-2000/rptu-csml-2026, folder `Asim/`, commit `c949fd3`). For Cameroon it gives 96 zones and 15 rounds, 2020-02 to 2024-10 (every Feb, Jun and Oct).

1. **Zone → department** by name: all 96 match.
2. **Map check:** 95/96 zones lie mostly in their named department. The exception is a 42 km² zone labelled Meme that lies mostly in our Fako, because the two border datasets disagree; FEWS NET's label is kept.
3. **Combine per department × round:**

| Column | Meaning |
|---|---|
| `ipc_phase_max` | worst phase of any zone (main target) |
| `ipc_phase_mean` | area-weighted mean phase |
| `ipc_share_p3plus` | share of area in Phase 3+ |
| `ipc_crisis` | 1 if `ipc_phase_max` ≥ 3 |
| `ipc_assistance` | any zone flagged "!" (aid holding the phase down) |
| `ipc_n_areas` | number of zones classified |

Outputs:
- `cmr_fewsnet_area_crosswalk.csv`: zone → department.
- `cmr_fewsnet_ipc_area.csv`: per zone, 1,440 rows.
- `cmr_adm2_ipc.csv`: per department, 870 rows.
- `cmr_adm2_rainfall_features_ipc.csv`: features + IPC. IPC values are filled only in the 870 round months.

**Check:** `ipc_phase_max` matches HFID's FEWS NET phase in 99.1% of the 754 department-rounds both sources cover.

## Rules (no leakage)
- Features use only past months; normals come from 1981–2010.
- IPC columns are **targets**, never inputs for the same round. To forecast the next round, pair features at month t with a later round's phase.
- Group 2's benchmark: train only on data up to 2024-12. It scores per FEWS NET zone, so give each zone its department's features through `cmr_fewsnet_area_crosswalk.csv`.
