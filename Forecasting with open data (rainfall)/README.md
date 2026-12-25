# Forecasting with open data (rainfall)

Monthly CHIRPS rainfall for **every FEWS NET zone in the 10 benchmark countries** (3,832 zones, 1981-01 to 2026-10), cleaned, turned into forecasting features and joined to the FEWS NET food-security phase (IPC) from Group 2's benchmark. Following the instructor's feedback, rainfall is computed per zone (the unit the benchmark scores) instead of per department, and for all 10 countries instead of Cameroon only.

The earlier Cameroon department pipeline (58 departments) is kept unchanged further down.

**E3 stale-history experiment:** [`E3/README.md`](E3/README.md) checks task-time IPC age, adds targeted features, and compares more tree models.

**Tree experiments:** [`TREE_MODEL_EXPERIMENTS.md`](TREE_MODEL_EXPERIMENTS.md) compares E1 (rainfall only) and E2 (rainfall plus past IPC), with saved models and validated candidate forecasts.

**Model training:** [`TRAINING_GUIDE.md`](TRAINING_GUIDE.md) ([PDF](TRAINING_GUIDE.pdf)) explains the four model-ready versions, target, exact features, validation split, and Issue #2 submission.

**Start here:**
- [`reports/zone_data_reference.pdf`](reports/zone_data_reference.pdf): **the main guide**. It covers:
  - how the dataset is built, and how the rainfall is linked to the IPC zones (Group 3A's border script);
  - every column with a real example, and how each one is calculated;
  - the features and the target for training;
  - every file.
- [`notebooks/03_zone_eda_and_features.ipynb`](notebooks/03_zone_eda_and_features.ipynb): data checks, 10 plots, the features and their link to the IPC phase, for all 10 countries.
- **Final dataset:** `data/processed/zones/{cc}_zone_rainfall_features_ipc.csv` (one file per country, e.g. [`so_zone_rainfall_features_ipc.csv`](data/processed/zones/so_zone_rainfall_features_ipc.csv)).

## Zone level, all 10 countries

### How the final dataset is built
| Table | What it is | File (one per country `{cc}`) | Rows |
|---|---|---|---|
| **A. CHIRPS rainfall** (ours) | Clean rain + 10 features per zone per month | `data/processed/zones/{cc}_zone_chirps_monthly_clean.csv`, `{cc}_zone_rainfall_features.csv` | 2,107,600 |
| **B. FEWS NET phase** (Group 2) | IPC phase per zone per round, 2011-04 to 2024-10 | `data/raw/fewsnet_ipc/truth_train.csv` → `data/processed/zones/zone_ipc_phases.csv` | 78,033 kept |
| **C. Final combined** | A + B joined on `fnid` and `year_month` | `data/processed/zones/{cc}_zone_rainfall_features_ipc.csv` | 2,107,600 (78,033 with a phase) |

**How the rainfall is linked to the IPC data:**
- CHIRPS is a grid of pixels, while FEWS NET gives a phase per zone code (`fnid`), so the link needs the exact border of every zone.
- `make_zones.py` builds those borders from FEWS NET's own boundary packages, using the method of Group 3A's [`data/build_areas.py`](https://github.com/Michel-Ange-just/rptu-csml-2026/blob/main/data/build_areas.py) (download the package, read the polygons, keep one shape per `fnid`, match them to `areas.csv`). All 3,832 task zones have a border.
- The pixels inside each border are averaged into that zone's rainfall.
- The phase of round T is then joined to the feature row `year_month = T`, which holds rain up to the month before T.
- Past labels with old zone codes are mapped to today's zones through Group 2's `fnid_current`:
  - `same_fnid`: the code never changed;
  - `matched_by_name`: an older Ethiopian district linked by its name, flagged in `ipc_link`;
  - `not_linked`: rows that can't be matched are left out.

| Country | Zones | IPC rounds | IPC rows | Country | Zones | IPC rounds | IPC rows |
|---|---|---|---|---|---|---|---|
| Afghanistan (AF) | 509 | 17 | 8,653 | Kenya (KE) | 640 | 26 | 16,640 |
| Cameroon (CM) | 96 | 15 | 1,440 | Mozambique (MZ) | 233 | 11 | 2,563 |
| Ethiopia (ET) | 1,141 | 46 | 29,248 | Nigeria (NG) | 284 | 11 | 3,124 |
| Guatemala (GT) | 353 | 16 | 5,648 | Somalia (SO) | 199 | 25 | 4,975 |
| Haiti (HT) | 174 | 19 | 3,306 | Zimbabwe (ZW) | 203 | 12 | 2,436 |

### Pipeline
| Step | Command | Output |
|---|---|---|
| 1. Zone borders | `python make_zones.py` | `data/processed/zones/zones.geojson` (+ simplified copy, crop boxes) |
| 2. Rainfall download | `python download_chirps_global.py` | `data/raw/chirps_global/{CC}/chirps_YYYY_MM.tif` (5,500 files; ~30 min, resumable) |
| 3. Rainfall per zone | `python make_zone_rainfall.py` | `data/preprocessed/zones/{cc}_zone_chirps_monthly_1981-01_2026-10.csv` |
| 4. Clean + features | `python make_zone_features.py` | `data/processed/zones/{cc}_zone_chirps_monthly_clean.csv`, `{cc}_zone_rainfall_features.csv` |
| 5. Add IPC phases | `python make_zone_ipc.py` | `data/processed/zones/{cc}_zone_rainfall_features_ipc.csv`, `zone_ipc_phases.csv` |
| Check | `pytest -q` | 26 tests (17 department + 9 zone: borders, crops, averaging, no leakage, IPC join) |

Everything except `data/processed/zones/zones.geojson` (118 MB, over GitHub's limit) is in the repository. Run step 1 to rebuild it; steps 3–5 take about a minute. Notes:
- **Rainfall product:** CHIRPS v3.0 **global**, because the Africa file misses Afghanistan, Guatemala and Haiti. For Cameroon both are pixel-for-pixel identical.
- **Small zones:** 214 zones are too small to contain a pixel centre, so they use every pixel they touch (`used_all_touched`).
- **Broken borders:** 149 FEWS NET borders that crossed themselves (148 in Ethiopia, 1 in Kenya) are repaired without changing their area.
- **FEWS NET packages:** `data/raw/fewsnet_packages/*.zip` are the packages our borders were built from. FEWS NET only serves the latest package, so keep these copies.

### Training data: features and target
- **Example:** one zone in one IPC round, i.e. the rows of table C with `ipc_phase` filled. That is 78,033 examples, all before the training cutoff (31 Dec 2024).
- **Target:** `ipc_phase` (phases 1–4 occur, phase 5 never). `ipc_crisis` (Phase 3+) is an alternative.
- **Inputs:**
  - the 10 rainfall features; the recommended start is `spi_3`, `spi_6`, `spi_12`, `rain_sum_6m`;
  - `country_code` and `unit_type`.
- **Never inputs:** the other `ipc_*` columns and `is_outlier`.
- **Forecasting L months ahead:** use the features from the row `year_month = forecast_date[:7]`.
- **Suggested split by time:** train on rounds up to 2022-10 (55,317 examples) and validate on 2023-02 to 2024-10 (22,716).

### What the EDA found (notebook 3)
- 0 missing, 0 duplicate and 0 negative values. 18,066 outliers (0.9%) are flagged and kept.
- Yearly rain varies about 6x between countries, from about 340 mm (Afghanistan) to about 2,000 mm (Cameroon, Guatemala), and the countries follow four different rainfall calendars.
- The SPI is computed correctly: over 1981–2010 its mean is about 0 and its standard deviation about 1 in every country.
- **Drier = worse phase** in Somalia, Kenya and Ethiopia. The link is reversed in Zimbabwe, Guatemala and Haiti, and near 0 elsewhere. The rainfall effect differs by country.

## Cameroon departments (earlier work, unchanged)

Monthly rainfall for Cameroon's 58 departments, cleaned, with features and the IPC phase combined per department. Guides:
- [`reports/data_reference.pdf`](reports/data_reference.pdf): every column and file;
- [`reports/project_summary.pdf`](reports/project_summary.pdf): overview;
- [`reports/eda_and_features_explained.pdf`](reports/eda_and_features_explained.pdf): plots and features;
- [`reports/dataset_overview.pdf`](reports/dataset_overview.pdf): dataset overview.

### Main CSV files (all in `data/`)
| File | Rows | Use it for |
|---|---|---|
| [`data/processed/cmr_adm2_rainfall_features_ipc.csv`](data/processed/cmr_adm2_rainfall_features_ipc.csv) | 31,900 | **Main file for modelling**: department × month with rainfall features and IPC phases |
| [`data/processed/cmr_adm2_chirps_monthly_1981-01_2026-10_clean.csv`](data/processed/cmr_adm2_chirps_monthly_1981-01_2026-10_clean.csv) | 31,900 | **Main clean rainfall data**: monthly rainfall per department, with quality flags |
| [`data/processed/cmr_adm2_rainfall_features.csv`](data/processed/cmr_adm2_rainfall_features.csv) | 31,900 | Rainfall features only, without IPC |
| [`data/processed/cmr_adm2_ipc.csv`](data/processed/cmr_adm2_ipc.csv) | 870 | IPC phase per department per round |
| [`data/preprocessed/cmr_adm2_chirps_monthly_1981-01_2026-10.csv`](data/preprocessed/cmr_adm2_chirps_monthly_1981-01_2026-10.csv) | 31,900 | Rainfall straight from the satellite maps, before cleaning |

Raw inputs (satellite maps, borders, HFID, Group 2's IPC files) are in `data/raw/`. Every file is described in [`reports/data_reference.pdf`](reports/data_reference.pdf).

### Scope and geography (departments)
The department work is **Cameroon only** (ISO3 `CMR`).

| Level | Count | Role |
|---|---|---|
| Admin 1 (regions) | 10 | Each contains several departments; used for plots and regional analysis (`adm1_name`) |
| **Admin 2 (departments)** | **58** | **Main level**: all rainfall data, features and the modelling table (`adm2_id`, `adm2_name`) |
| FEWS NET zones | 96 | Livelihood-zone areas inside the departments (1–4 each). FEWS NET reports the IPC phase per zone; we combine zones back up to Admin 2 |

Group 2's IPC data covers 10 countries. `make_ipc.py` keeps only Cameroon's rows (code `CM`).

### Department pipeline at a glance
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
  raw/            downloaded inputs, never edited: chirps/CMR (Africa, Cameroon), chirps_global/{CC} (10 countries),
                  fewsnet_packages (FEWS NET borders), boundaries, hfid, fewsnet_ipc (Group 2), MANIFEST.json
  preprocessed/   rainfall per department (cmr_*) and per zone (zones/), before cleaning
  processed/      department tables (cmr_*) and zone tables (zones/): clean rain, features, IPC, final datasets
rainfall/         reusable code: chirps, boundaries, zones, zonal, clean, crosswalk, features, ipc, plots, zone_plots
notebooks/        explore_data.ipynb, 02_eda_and_features.ipynb (Cameroon departments),
                  03_zone_eda_and_features.ipynb (zones, 10 countries)
reports/          PDFs and the scripts that build them; figures/ (departments), figures/zones/ (zones)
tests/            test_rainfall.py, test_features.py, test_ipc.py, test_zones.py
make_zones.py, download_chirps_global.py, make_zone_rainfall.py, make_zone_features.py, make_zone_ipc.py   (zones)
run_pipeline.py, clean_data.py, make_crosswalk.py, make_features.py, make_ipc.py, make_manifest.py         (departments)
```
Data flows in one direction, raw → preprocessed → processed, and no step writes back to an earlier folder. See [`data/README.md`](data/README.md).

## Cameroon department pipeline in detail

### 1. Rainfall extraction (`run_pipeline.py`)
1. **Boundaries:** geoBoundaries gbOpen (CC BY 4.0). Cameroon ADM2 has 60 shapes, because Sanaga-Maritime and Ndian are each split in two. These are merged into **58 departments**, and each department is assigned the region it overlaps most.
2. **Rainfall:** CHIRPS v3.0 monthly Africa GeoTIFFs (0.05° ≈ 5.5 km, mm/month) from `https://data.chc.ucsb.edu/products/CHIRPS/v3.0/monthly/africa/tifs/`. Each file is cropped to the country (+0.1°); values are unchanged.
3. **Aggregation:** the mean of all pixels whose centre lies inside the department. Every department has at least 9 pixels.

Notes:
- Ocean pixels are `-9999` but not declared in the files, so the code sets this explicitly.
- The server rate-limits downloads (HTTP 429), so the downloader retries with backoff and uses 2 parallel downloads.
- The latest CHIRPS months can be revised; re-download them before final modelling.
- For another country, change `--iso3` (e.g. `NGA`); outside Africa, add `--region global`.

### 2. Cleaning (`clean_data.py`, code in `rainfall/clean.py`)
1. Standardise names and IDs, and parse dates.
2. Stop with an error if one department-month has two different values; never silently pick one.
3. Negative values (leftover `-9999`) become missing.
4. Make the panel complete: every department × every month.
5. Flag gaps with `is_missing`. Gaps are **not** interpolated, because that would use next month's rain (leakage).
6. Flag outliers with `is_outlier`: robust z-score above 5 **and** more than 50 mm from the median for that department and calendar month. This is a quality flag only, never a model input.

**Result:** 31,900 rows (58 × 550 months), no duplicates, no negative values, no missing values. 56 outliers were flagged and kept, because they are real unusual months: Jan 1982 alone accounts for 16 of them. Mean annual rainfall ranges from about 545 mm (Logone-et-Chari) to about 3,430 mm (Wouri).

### 3. Link to HFID (`make_crosswalk.py`)
HFID (https://zenodo.org/records/15017473, v1.1.1) uses French GADM names. All 58 departments match: 55 automatically and 3 by a manual rule (Kadei = Kadey, Kupe-Manenguba = Koupé Manengouba, Nyong-et-So = Nyong et So'o). The crosswalk adds `hfid_admin1` and `hfid_admin2` to the clean table.

### 4. Plots and features (`notebooks/02_eda_and_features.ipynb`, `make_features.py`)
The notebook makes 8 figures in `reports/figures/` (code in `rainfall/plots.py`). Features are built in `rainfall/features.py`, with one row per department per month t:

| Feature | Meaning |
|---|---|
| `rain_lag1` | rain in month t−1 (mm) |
| `rain_sum_3m/6m/12m` | total rain over the 3/6/12 months before t (mm) |
| `rain_anom_3m` | 3-month total minus its 1981–2010 normal (mm) |
| `rain_pct_normal_6m/12m` | 6/12-month total as % of normal |
| `spi_3/6/12` | Standardized Precipitation Index (gamma-based, fitted on 1981–2010) |

Every feature uses months ≤ t−1 only (enforced by `tests/test_features.py`). Normals come from 1981–2010, before the first label. Recommended starting set: `spi_3`, `spi_6`, `spi_12`, `rain_sum_6m`; the others are near-duplicates (ρ ≥ 0.95).

### 5. IPC phases from Group 2 (`make_ipc.py`, code in `rainfall/ipc.py`)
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
- Features use only past months (t−1 and earlier). Normals and SPI come from 1981–2010, before any IPC label.
- IPC columns are **targets**, never inputs for the same round. To forecast a later round, pair the features at the forecast month with that round's phase.
- Benchmark join: `fnid` and `year_month = forecast_date[:7]`. For example, the row for 2025-07 holds rain up to June 2025, which matches Group 2's input cutoff.
- Train only on data up to 2024-12 (Group 2, rule 1). `is_outlier` is a quality flag, never a model input.
