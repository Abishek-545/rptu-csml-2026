"""Step 2 (zone level): CHIRPS v3 GLOBAL monthly rainfall, cropped to the 10 benchmark countries.

    python download_chirps_global.py --start 1981-01 --end 2026-10

Each global file (~23 MB) is downloaded once, cropped to every country box and then
deleted; only the crops are kept: data/raw/chirps_global/{CC}/chirps_YYYY_MM.tif.
Re-running skips months already saved, so the download can be stopped and resumed.
Boxes: the saved data/raw/chirps_global/boxes.json if it exists (keeps every month on one grid),
else data/processed/zones/country_boxes.json, else Group 2's areas_simplified.geojson (+0.25 deg padding either way).
"""
import argparse
import json
from pathlib import Path

import geopandas as gpd

from rainfall.chirps import fetch_all_multi, month_range
from rainfall.zones import country_boxes

p = argparse.ArgumentParser()
p.add_argument("--start", default="1981-01")
p.add_argument("--end", default="2026-10")
p.add_argument("--data-dir", default="data")
p.add_argument("--workers", type=int, default=3)
a = p.parse_args()

data = Path(a.data_dir)
out_root = data / "raw" / "chirps_global"
saved = out_root / "boxes.json"  # boxes of crops already on disk: reuse them so every month has the same grid
box_file = data / "processed" / "zones" / "country_boxes.json"
if saved.exists():
    boxes = {k: tuple(v) for k, v in json.loads(saved.read_text()).items()}
elif box_file.exists():
    boxes = {k: tuple(v) for k, v in json.loads(box_file.read_text()).items()}
else:
    boxes = country_boxes(gpd.read_file(data / "raw" / "fewsnet_ipc" / "areas_simplified.geojson"))
out_root.mkdir(parents=True, exist_ok=True)
saved.write_text(json.dumps({k: list(b) for k, b in boxes.items()}, indent=2))  # full precision: rounding can shift the grid
for k, b in boxes.items():
    print(k, [round(v, 2) for v in b])

months = month_range(a.start, a.end)
fetch_all_multi(months, boxes, out_root, workers=a.workers)
n = sum(len(list((out_root / k).glob("chirps_*.tif"))) for k in boxes)
print(f"Done: {n} files ({len(months)} months x {len(boxes)} countries = {len(months) * len(boxes)} expected)")
