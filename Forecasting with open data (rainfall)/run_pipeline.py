"""Task 1: monthly CHIRPS rainfall per admin unit -> CSV.

Example (Cameroon, Admin 2, full record):
    python run_pipeline.py --iso3 CMR --level ADM2 --start 1981-01 --end 2026-10
Another country just needs a different ISO3 code (and --region global outside Africa).
"""
import argparse
from pathlib import Path

from rainfall.boundaries import attach_parent, get_boundaries, merge_duplicate_units
from rainfall.chirps import fetch_all, month_range
from rainfall.zonal import build_table

p = argparse.ArgumentParser()
p.add_argument("--iso3", default="CMR")
p.add_argument("--level", default="ADM2")
p.add_argument("--start", default="1981-01")
p.add_argument("--end", default="2026-10")
p.add_argument("--region", default="africa", choices=["africa", "global"])
p.add_argument("--data-dir", default="data")
p.add_argument("--workers", type=int, default=2)
a = p.parse_args()

data = Path(a.data_dir)
units = get_boundaries(a.iso3, a.level, data / "raw" / "boundaries")
id_cols = [f"{a.level.lower()}_id", f"{a.level.lower()}_name"]
if a.level != "ADM1":  # add the parent region name for readability
    units = attach_parent(units, get_boundaries(a.iso3, "ADM1", data / "raw" / "boundaries"), "ADM1")
    id_cols.insert(0, "adm1_name")
units = merge_duplicate_units(units, [c for c in id_cols if c.endswith("_name")], id_cols[-2])
print(f"{len(units)} {a.level} units for {a.iso3}")

months = month_range(a.start, a.end)
paths = fetch_all(months, units.total_bounds, data / "raw" / "chirps" / a.iso3, a.region, a.workers)
table = build_table(dict(zip(months, paths)), units, id_cols)
table.insert(0, "iso3", a.iso3)

out = data / "preprocessed" / f"{a.iso3.lower()}_{a.level.lower()}_chirps_monthly_{a.start}_{a.end}.csv"
out.parent.mkdir(parents=True, exist_ok=True)
table.to_csv(out, index=False)

print(f"Saved {len(table):,} rows -> {out}")
print(f"Missing values: {table.rainfall_mm.isna().sum()}")
print(table.head())
