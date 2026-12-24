# Data folders

Data flows in one direction: raw -> preprocessed -> processed. No step writes back to an earlier folder.

| Folder | What is in it | Written by |
|---|---|---|
| `raw/` | Files as downloaded. `chirps/CMR/`: CHIRPS v3.0 monthly GeoTIFFs, cropped to Cameroon with values unchanged. `boundaries/`: geoBoundaries ADM1/ADM2 GeoJSON. `hfid/`: HFID_hv1.csv v1.1.1 (read-only). `fewsnet_ipc/`: FEWS NET IPC phases per livelihood-zone area (`truth_train.csv`, `areas.csv`, `areas_simplified.geojson`), copied unchanged from Group 2's task set (see `SOURCE.txt`). `MANIFEST.json`: source URL, download date and checksum of every file | `run_pipeline.py` (downloads), `make_manifest.py` |
| `preprocessed/` | `cmr_adm2_chirps_monthly_1981-01_2026-10.csv`: department x month rainfall extracted from the rasters, before cleaning | `run_pipeline.py` |
| `raw/` (zones) | `chirps_global/{CC}/`: CHIRPS v3.0 **global** monthly GeoTIFFs for the 10 benchmark countries, cropped per country (`boxes.json` = crop boxes). `fewsnet_packages/{CC}.zip`: FEWS NET boundary packages the zone borders are built from | `download_chirps_global.py`, `make_zones.py` |
| `preprocessed/zones/` | `{cc}_zone_chirps_monthly_1981-01_2026-10.csv`: rainfall per FEWS NET zone per month, before cleaning; `zone_rainfall_summary.csv` | `make_zone_rainfall.py` |
| `processed/zones/` | `zones.geojson` (exact borders, not in git), `zones_simplified.geojson`, `{cc}_zone_chirps_monthly_clean.csv`, `{cc}_zone_rainfall_features.csv`, `zone_ipc_phases.csv`, `{cc}_zone_rainfall_features_ipc.csv` (**final combined dataset**), quality / feature / IPC summaries | `make_zones.py`, `make_zone_features.py`, `make_zone_ipc.py` |
| `processed/` | `*_clean.csv` (main dataset), `*_clean_wide.csv`, `*_quality_report.json`, `cmr_adm2_crosswalk_hfid.csv`, `cmr_adm2_rainfall_features.csv`, `rainfall_features.json`, `cmr_fewsnet_area_crosswalk.csv`, `cmr_fewsnet_ipc_area.csv`, `cmr_adm2_ipc.csv`, `cmr_adm2_rainfall_features_ipc.csv` | `clean_data.py`, `make_crosswalk.py`, `make_features.py`, `make_ipc.py` |

`raw/` is included in the repository (Cameroon files about 146 MB; zone-level rainfall crops 741 MB; FEWS NET packages 124 MB) so the work can be checked without re-downloading. Cameroon files can be re-downloaded from the sources in `MANIFEST.json`; zone-level files from the URLs in `download_chirps_global.py` and `rainfall/zones.py`.
