"""Map FEWS NET IPC phases (Group 2 task set) to our departments and join them to the rainfall features.

    python make_ipc.py --iso3 CMR

Inputs : data/raw/fewsnet_ipc/{areas.csv, areas_simplified.geojson, truth_train.csv}  (from Group 2)
         data/raw/boundaries/geoBoundaries-{ISO3}-ADM*.geojson
         data/processed/{iso3}_adm2_rainfall_features.csv
Outputs: data/processed/{iso3}_fewsnet_area_crosswalk.csv  fnid -> department (+ spatial check)
         data/processed/{iso3}_fewsnet_ipc_area.csv        phases per FEWS NET area x round
         data/processed/{iso3}_adm2_ipc.csv                phases per department x round
         data/processed/{iso3}_adm2_rainfall_features_ipc.csv  monthly features + IPC columns
"""
import argparse
from pathlib import Path

import geopandas as gpd
import pandas as pd

from rainfall.boundaries import attach_parent, get_boundaries, merge_duplicate_units
from rainfall.ipc import area_crosswalk, area_phases, department_phases

p = argparse.ArgumentParser()
p.add_argument("--iso3", default="CMR")
p.add_argument("--ipc-dir", default="data/raw/fewsnet_ipc")
p.add_argument("--data-dir", default="data")
a = p.parse_args()
iso, raw, out = a.iso3, Path(a.ipc_dir), Path(a.data_dir) / "processed"

# our departments, built exactly as in run_pipeline.py so adm2_id matches
bdir = Path(a.data_dir) / "raw" / "boundaries"
ours = attach_parent(get_boundaries(iso, "ADM2", bdir), get_boundaries(iso, "ADM1", bdir), "ADM1")
ours = merge_duplicate_units(ours, ["adm1_name", "adm2_name"], "adm2_id")

xw = area_crosswalk(pd.read_csv(raw / "areas.csv"), gpd.read_file(raw / "areas_simplified.geojson"), ours, iso)
area = area_phases(pd.read_csv(raw / "truth_train.csv", dtype={"fnid_current": str}), xw, iso)
dept = department_phases(area)

feats = pd.read_csv(out / f"{iso.lower()}_adm2_rainfall_features.csv")
joined = feats.merge(dept, on=["adm2_id", "year_month"], how="left")
assert len(joined) == len(feats)
assert joined["ipc_phase_max"].notna().sum() == len(dept), "some IPC rows found no rainfall row"

xw.to_csv(out / f"{iso.lower()}_fewsnet_area_crosswalk.csv", index=False)
area.to_csv(out / f"{iso.lower()}_fewsnet_ipc_area.csv", index=False)
dept.to_csv(out / f"{iso.lower()}_adm2_ipc.csv", index=False)
joined.to_csv(out / f"{iso.lower()}_adm2_rainfall_features_ipc.csv", index=False)

print(f"{len(xw)} FEWS NET areas -> {xw.adm2_id.nunique()} departments; "
      f"spatial check passed for {xw.spatial_check.sum()}/{len(xw)}")
print(f"{len(area)} area-rounds -> {len(dept)} department-rounds "
      f"({dept.year_month.nunique()} rounds {dept.year_month.min()}..{dept.year_month.max()})")
print(f"{len(joined):,} monthly rows, {joined.ipc_phase_max.notna().sum()} carry IPC values")
