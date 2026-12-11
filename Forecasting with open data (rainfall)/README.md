# Task 1 – CHIRPS monthly rainfall per Admin-2 unit (Cameroon)

Turns CHIRPS v3.0 monthly rainfall grids into a CSV with one row per admin unit per month.

## Setup
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Data folders
| Folder | Contains | Rule |
|---|---|---|
| `data/raw/` | Downloaded inputs: CHIRPS files (`chirps/CMR/`), boundaries (`boundaries/`), HFID (`hfid/`), `MANIFEST.json` | Never edited by hand or by any later step. Not committed to Git |
| `data/preprocessed/` | Rainfall extracted per department per month, before cleaning | Written only by `run_pipeline.py`; read-only input to cleaning |
| `data/processed/` | Cleaned tables, wide table, quality report, HFID crosswalk | Final outputs for analysis and modelling |

Each step reads from the folder before it and writes to the next, so raw data is never overwritten.

## Run
```bash
python run_pipeline.py --iso3 CMR --level ADM2 --start 1981-01 --end 2026-10
```
Output: `data/preprocessed/cmr_adm2_chirps_monthly_1981-01_2026-10.csv` (extracted, not yet cleaned)

For another country, change `--iso3` (e.g. `NGA`, `KEN`). Outside Africa, add `--region global`.

## Output columns
| column | meaning |
|---|---|
| iso3 | country code |
| adm1_name | region (parent unit) |
| adm2_id, adm2_name | department (geoBoundaries ID and name) |
| date, year, month | month of the observation (`YYYY-MM`) |
| rainfall_mm | mean total rainfall that month over the unit's area (mm) |

## Method
1. **Boundaries:** geoBoundaries gbOpen (CC BY 4.0). Cameroon ADM2 has 60 features; Sanaga-Maritime and Ndian are each split into two pieces, so they are merged into **58 departments**. Each department is assigned to the region it overlaps most.
2. **Rainfall:** CHIRPS v3.0 monthly Africa GeoTIFFs (0.05° ≈ 5.5 km, mm/month) from
   `https://data.chc.ucsb.edu/products/CHIRPS/v3.0/monthly/africa/tifs/`. Each file is cropped to the country's bounding box and only the crop is kept.
3. **Aggregation:** zonal mean of all pixels whose centre lies in a department. Departments too small to contain a pixel centre use every pixel they touch instead.

## Notes
- Ocean pixels are `-9999`, but the files don't declare this, so the code sets it explicitly. Without this, coastal departments get negative averages.
- The CHC server rate-limits downloads (HTTP 429). The downloader retries with backoff and uses 2 parallel downloads by default.
- Downloads are cached in `data/raw/`, so a re-run (or an interrupted run) only fetches missing months.
- The most recent months of CHIRPS can be revised. Re-download them before final modelling.

## Cleaning (`clean_data.py`)
```bash
python clean_data.py data/preprocessed/cmr_adm2_chirps_monthly_1981-01_2026-10.csv
```
Steps (each change is counted in `*_quality_report.json`):
1. Trim and standardise names and IDs, and parse dates.
2. Remove duplicate department-month rows. If the copies disagree, stop with an error instead of picking one.
3. Set negative values (leftover `-9999`) to missing.
4. Make the table complete: every department × every month. Absent months become missing rows.
5. Leave missing values missing and mark them `is_missing = True`. No interpolation: filling a gap from the next month would use future information (leakage). Any imputation happens inside the model pipeline, fitted on training data only.
6. Mark (but do not remove) outliers. This is a quality flag only, never a model feature, because it is computed from the whole record: values more than 5 robust z-scores (median/MAD based) from that department's usual rain for that calendar month, and more than 50 mm away. Marked with `is_outlier = True`.

Outputs in `data/processed/`:
- `..._clean.csv`: long format, one row per department per month (main dataset)
- `..._clean_wide.csv`: one row per month, one column per department (ready for time-series models)
- `..._quality_report.json`: cleaning counts and summary statistics

### Results for Cameroon, 1981-01 to 2026-10
- 58 departments × 550 months = 31,900 rows. No duplicates, no negative values, no missing values.
- 56 values marked as outliers. Most fall in the same months across many departments (Jan 1982: 16, Dec 1990: 12, Dec 1997: 6), which means real unusual dry-season rain events, not data errors. They are kept.
- Mean annual rainfall ranges from about 545 mm (Logone-et-Chari, far north) to about 3,430 mm (Wouri, Douala).
- 1,099 values are exactly 0 mm. These are real dry-season months in the north.

## Link to the Stage 1 target (HFID)
```bash
python make_crosswalk.py --iso3 CMR   # needs data/raw/hfid/HFID_hv1.csv from https://zenodo.org/records/15017473
python make_manifest.py               # writes data/raw/MANIFEST.json (sources, dates, checksums)
pytest -q                             # 8 data checks
```
HFID names departments in French with GADM spellings, while geoBoundaries uses English region names. `make_crosswalk.py` matches all 58 (55 automatically, 3 by a documented manual rule: Kadei = Kadey, Kupe-Manenguba = Koupé Manengouba, Nyong-et-So = Nyong et So'o) and adds `hfid_admin1` and `hfid_admin2` to the clean table, so rainfall joins to `ipc_phase_fews` on (`hfid_admin2`, month).

Rule when building rainfall features for a forecast made at month t: use only months up to t−1, and compute any "normal rainfall" baseline from years before the first label (e.g. 1981–2010).

## Plots and features (`notebooks/02_eda_and_features.ipynb`)
```bash
python make_features.py   # -> data/processed/cmr_adm2_rainfall_features.csv + rainfall_features.json
```
The notebook regenerates the 8 figures in `reports/figures/` (code in `rainfall/plots.py`) and explains each one. A plain-language companion with every plot and every feature (with worked example values) is `reports/eda_and_features_explained.pdf` (rebuild: `python reports/build_eda_pdf.py`). A 3-page overview of the whole project is `reports/project_summary.pdf`.

Features (code in `rainfall/features.py`). One row per department per forecast month t, joined to HFID on (`hfid_admin2`, `year_month`):

| Feature | Meaning |
|---|---|
| `rain_lag1` | rain in month t−1 (mm) |
| `rain_sum_3m/6m/12m` | total rain over the 3/6/12 months before t (mm) |
| `rain_anom_3m` | 3-month total minus its 1981–2010 normal (mm) |
| `rain_pct_normal_6m/12m` | 6/12-month total as % of normal |
| `spi_3/6/12` | Standardized Precipitation Index (gamma-based, fitted on 1981–2010) |

Rules: every feature uses months ≤ t−1 only (enforced by `tests/test_features.py`). Normals come from 1981–2010, before the first HFID label. Recommended starting set: `spi_3`, `spi_6`, `spi_12`, `rain_sum_6m`; the others are near-duplicates (ρ ≥ 0.95).

## IPC phases from Group 2 (`make_ipc.py`)
```bash
python make_ipc.py --iso3 CMR   # needs data/raw/fewsnet_ipc/ (copied from github.com/Asim-2000/rptu-csml-2026, Asim/)
```
Group 2's benchmark gives FEWS NET's current-situation IPC phase (1–5) per **area**. For Cameroon this means 96 areas, each one livelihood zone inside one department, with 15 rounds from 2020-02 to 2024-10 (every February, June and October). All 58 departments have 1–4 areas each. Mapping (code in `rainfall/ipc.py`):

1. **Area → department:** the area's `ADMIN2` name is matched to our department, using the same name rules as the HFID crosswalk. All 96 areas match.
2. **Spatial check:** the share of each area that lies inside the department it names. 95/96 areas fall mostly in their named department. The exception is a 42 km² zone labelled Meme (`CM2020C3090515`), which lies mostly in our Fako because the two boundary datasets disagree; FEWS NET's label is kept.
3. **Aggregate to department × round:**

| Column | Meaning |
|---|---|
| `ipc_phase_max` | worst phase of any area in the department (main target) |
| `ipc_phase_mean` | area-weighted mean phase |
| `ipc_share_p3plus` | share of the department's area in Phase 3+ |
| `ipc_crisis` | 1 if `ipc_phase_max` ≥ 3 |
| `ipc_assistance` | any area flagged "!" (aid holding the phase down) |
| `ipc_n_areas` | number of areas classified |

Outputs in `data/processed/`:
- `cmr_fewsnet_area_crosswalk.csv`: area-to-department crosswalk.
- `cmr_fewsnet_ipc_area.csv`: area-level phases, unaggregated.
- `cmr_adm2_ipc.csv`: department level, 870 rows.
- `cmr_adm2_rainfall_features_ipc.csv`: the monthly feature table plus the IPC columns. IPC values are filled only in the 870 round months and are empty in all other months.

Check against HFID: on the 754 department-rounds both sources share, `ipc_phase_max` equals HFID's `ipc_phase_fews` 99.1% of the time. All 5 differences are departments where a minority zone is in Phase 3 and HFID records Phase 2.

Leakage: the IPC columns are **targets**. A model forecasting round t may use only phases from earlier rounds, for example the previous round's phase for a persistence baseline. Group 2's rules apply: train only on data up to 2024-12, and inputs must come before each task's `forecast_date`. Group 2's benchmark scores at FEWS NET area level (`fnid`). To submit there, give each area its department's rainfall features using `cmr_fewsnet_area_crosswalk.csv`.
