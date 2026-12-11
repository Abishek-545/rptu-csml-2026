"""Build the department crosswalk to HFID and add HFID names to the clean rainfall table.

    python make_crosswalk.py --iso3 CMR
"""
import argparse
from pathlib import Path

import pandas as pd

from rainfall.crosswalk import build_crosswalk

p = argparse.ArgumentParser()
p.add_argument("--iso3", default="CMR")
p.add_argument("--hfid", default="data/raw/hfid/HFID_hv1.csv")
p.add_argument("--clean", default="data/processed/cmr_adm2_chirps_monthly_1981-01_2026-10_clean.csv")
a = p.parse_args()

hfid = pd.read_csv(a.hfid, low_memory=False, keep_default_na=False, na_values=["", "NaN", "nan"])
rain = pd.read_csv(a.clean)
cw = build_crosswalk(rain, hfid, a.iso3)
out = Path(a.clean).with_name(f"{a.iso3.lower()}_adm2_crosswalk_hfid.csv")
cw.to_csv(out, index=False)

rain = rain.merge(cw[["adm2_id", "hfid_admin1", "hfid_admin2"]], on="adm2_id", how="left")
assert rain["hfid_admin2"].notna().all()
rain.to_csv(a.clean, index=False)
print(f"{len(cw)} units matched ({(cw.match == 'manual').sum()} by manual rule) -> {out}")
print(f"Added hfid_admin1 / hfid_admin2 to {a.clean}")
