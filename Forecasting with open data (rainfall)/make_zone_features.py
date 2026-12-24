"""Step 4 (zone level): clean the zone rainfall and build the 10 rainfall features per FEWS NET zone.

    python make_zone_features.py            # all 10 countries
    python make_zone_features.py CM KE      # only some

Reads  data/preprocessed/zones/{cc}_zone_chirps_monthly_1981-01_2026-10.csv   (step 3)
Saves  data/processed/zones/{cc}_zone_chirps_monthly_clean.csv     clean rainfall + is_missing / is_outlier flags
       data/processed/zones/{cc}_zone_rainfall_features.csv        one row per zone per forecast month t
       data/processed/zones/zone_quality_report.json               cleaning report per country
       data/processed/zones/zone_rainfall_features.json            feature dictionary + timing rule
Same rules as the department pipeline: no interpolation, features at month t use months up to t-1,
normals and SPI fitted on 1981-2010 only (ends before the earliest label, Ethiopia 2011-04).
Join to the benchmark on (fnid, year_month = forecast_date[:7]).
"""
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pandas as pd

from rainfall.clean import clean
from rainfall.features import BASELINE, FEATURES, build_features

SRC = Path("data/preprocessed/zones")
OUT = Path("data/processed/zones")
LEAD = ["country_code", "fnid", "geographic_unit_name", "n_pixels", "used_all_touched"]


def run(cc: str) -> dict:
    raw = pd.read_csv(next(SRC.glob(f"{cc.lower()}_zone_chirps_monthly_*.csv")))
    df, rep = clean(raw, unit_col="fnid", name_col="geographic_unit_name", lead=LEAD)
    df.to_csv(OUT / f"{cc.lower()}_zone_chirps_monthly_clean.csv", index=False)
    feats = build_features(df, unit_col="fnid", keep=["country_code", "fnid", "geographic_unit_name"])
    feats.to_csv(OUT / f"{cc.lower()}_zone_rainfall_features.csv", index=False)
    rep["feature_rows"] = len(feats)
    rep["feature_missing_share"] = feats[list(FEATURES)].isna().mean().round(4).to_dict()
    return rep


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    countries = sys.argv[1:] or sorted(p.name[:2].upper() for p in SRC.glob("*_zone_chirps_monthly_*.csv"))
    with ProcessPoolExecutor(min(4, len(countries))) as ex:
        reports = dict(zip(countries, ex.map(run, countries)))
    rp = OUT / "zone_quality_report.json"
    old = json.loads(rp.read_text()) if rp.exists() else {}
    rp.write_text(json.dumps(old | reports, indent=2, default=str))
    (OUT / "zone_rainfall_features.json").write_text(json.dumps({
        "unit": "FEWS NET zone (fnid)", "join_key": ["fnid", "year_month"],
        "timing_rule": "Row for forecast month t uses rainfall from months up to t-1 only; "
                       "join on year_month = forecast_date[:7].",
        "baseline_years": list(BASELINE),
        "baseline_note": "Normals and SPI gamma fits use only these years, before the earliest label (ET 2011-04).",
        "features": {k: {"unit": u, "description": d} for k, (u, d) in FEATURES.items()},
    }, indent=2))
    for cc, r in reports.items():
        print(cc, {k: r[k] for k in ("units", "rows_out", "missing_values", "outliers_flagged", "feature_rows")})
