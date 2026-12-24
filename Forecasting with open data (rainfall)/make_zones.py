"""Step 1 (zone level): exact FEWS NET borders for all benchmark task areas.

    python make_zones.py

Reads  data/raw/fewsnet_ipc/areas.csv (Group 2 benchmark, 10 countries, 3,832 fnids)
Saves  data/raw/fewsnet_packages/{CC}.zip            (FEWS NET downloads, cached)
       data/processed/zones/zones.geojson             (exact shapes, one row per fnid)
       data/processed/zones/zones_simplified.geojson  (simplify 0.001, for plots)
       data/processed/zones/zones_coverage.csv        (task areas vs shapes found)
       data/processed/zones/country_boxes.json        (crop boxes for CHIRPS)
"""
import json
from pathlib import Path

import pandas as pd

from rainfall.zones import build_zones, country_boxes

data = Path("data")
areas = pd.read_csv(data / "raw" / "fewsnet_ipc" / "areas.csv")
zones, report = build_zones(areas, data / "raw" / "fewsnet_packages")

out = data / "processed" / "zones"
out.mkdir(parents=True, exist_ok=True)
zones.to_file(out / "zones.geojson", driver="GeoJSON")
simple = zones.copy()
simple["geometry"] = simple.geometry.simplify(0.001)
simple.to_file(out / "zones_simplified.geojson", driver="GeoJSON")
report.to_csv(out / "zones_coverage.csv", index=False)
boxes = country_boxes(zones)
(out / "country_boxes.json").write_text(json.dumps({k: [round(v, 3) for v in b] for k, b in boxes.items()}, indent=2))

print(report.to_string(index=False))
print(f"\n{len(zones)} / {len(areas)} task areas have an exact shape")
print(json.dumps(boxes, indent=1))
