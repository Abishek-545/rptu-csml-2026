"""Step 3 (zone level): monthly CHIRPS rainfall averaged over every FEWS NET zone (fnid).

    python make_zone_rainfall.py --start 1981-01 --end 2026-10

Reads  data/processed/zones/zones.geojson     (step 1, make_zones.py)
       data/raw/chirps_global/{CC}/*.tif      (step 2, download_chirps_global.py)
Saves  data/preprocessed/zones/{cc}_zone_chirps_monthly_{start}_{end}.csv   one per country
       data/preprocessed/zones/zone_rainfall_summary.csv                    checks per country
Columns: country_code, fnid, geographic_unit_name, date, year, month, rainfall_mm,
         n_pixels (CHIRPS pixels in the zone), used_all_touched (zone too small for a pixel centre).
"""
import argparse
from pathlib import Path

import geopandas as gpd
import pandas as pd

from rainfall.chirps import month_range
from rainfall.zonal import build_table_fast

p = argparse.ArgumentParser()
p.add_argument("--start", default="1981-01")
p.add_argument("--end", default="2026-10")
p.add_argument("--data-dir", default="data")
a = p.parse_args()

data = Path(a.data_dir)
zones = gpd.read_file(data / "processed" / "zones" / "zones.geojson")
months = month_range(a.start, a.end)
out_dir = data / "preprocessed" / "zones"
out_dir.mkdir(parents=True, exist_ok=True)
id_cols = ["country_code", "fnid", "geographic_unit_name"]

summary = []
for cc, units in zones.groupby("country_code"):
    units = units.reset_index(drop=True)
    rasters = {(y, m): data / "raw" / "chirps_global" / cc / f"chirps_{y}_{m:02d}.tif" for y, m in months}
    missing = [k for k, f in rasters.items() if not f.exists()]
    if missing:
        raise FileNotFoundError(f"{cc}: {len(missing)} CHIRPS months missing, e.g. {missing[:3]}; run download_chirps_global.py")
    t = build_table_fast(rasters, units, id_cols)
    t.to_csv(out_dir / f"{cc.lower()}_zone_chirps_monthly_{a.start}_{a.end}.csv", index=False)
    z = t.drop_duplicates("fnid")
    summary.append({"country_code": cc, "zones": len(units), "months": len(months), "rows": len(t),
                    "missing_values": int(t.rainfall_mm.isna().sum()),
                    "zones_all_touched": int(z.used_all_touched.sum()),
                    "min_pixels": int(z.n_pixels.min()), "median_pixels": int(z.n_pixels.median()),
                    "mean_monthly_mm": round(t.rainfall_mm.mean(), 1), "max_mm": t.rainfall_mm.max()})
    print(summary[-1])

pd.DataFrame(summary).to_csv(out_dir / "zone_rainfall_summary.csv", index=False)
print(pd.DataFrame(summary).to_string(index=False))
