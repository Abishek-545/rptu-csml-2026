"""Build rainfall features for every department and forecast month.

    python make_features.py
Reads  data/processed/cmr_adm2_chirps_monthly_1981-01_2026-10_clean.csv
Writes data/processed/cmr_adm2_rainfall_features.csv   (one row per department per forecast month t)
       data/processed/rainfall_features.json           (feature dictionary)
Join to HFID on (hfid_admin2, year_month).
"""
import argparse
import json
from pathlib import Path

import pandas as pd

from rainfall.features import BASELINE, FEATURES, build_features

p = argparse.ArgumentParser()
p.add_argument("--clean", default="data/processed/cmr_adm2_chirps_monthly_1981-01_2026-10_clean.csv")
p.add_argument("--out", default="data/processed/cmr_adm2_rainfall_features.csv")
a = p.parse_args()

clean = pd.read_csv(a.clean)
feats = build_features(clean)
feats.to_csv(a.out, index=False)

meta = {
    "rows": len(feats), "join_key": ["hfid_admin2", "year_month"],
    "timing_rule": "Row for forecast month t uses rainfall from months up to t-1 only.",
    "baseline_years": list(BASELINE),
    "baseline_note": "Normals and SPI gamma fits use only these years, which end before the first HFID label (2020).",
    "features": {k: {"unit": u, "description": d} for k, (u, d) in FEATURES.items()},
}
Path(a.out).with_name("rainfall_features.json").write_text(json.dumps(meta, indent=2))
print(f"{len(feats):,} rows x {len(FEATURES)} features -> {a.out}")
print(feats[list(FEATURES)].describe().T.round(2)[["count", "mean", "min", "max"]])
