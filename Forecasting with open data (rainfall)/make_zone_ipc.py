"""Step 5 (zone level): join the FEWS NET phase (Group 2) to our CHIRPS features -> final combined table.

    python make_zone_ipc.py

Reads  data/raw/fewsnet_ipc/truth_train.csv                        (Group 2: IPC phase per zone per round)
       data/raw/fewsnet_ipc/areas.csv                              (Group 2: the 3,832 task zones, unit_type)
       data/processed/zones/{cc}_zone_rainfall_features.csv        (ours, step 4)
Saves  data/processed/zones/zone_ipc_phases.csv                    IPC phase per zone per round (78,033 rows)
       data/processed/zones/{cc}_zone_rainfall_features_ipc.csv    FINAL: features + IPC, one row per zone-month
       data/processed/zones/zone_ipc_summary.json                  counts per country

Join: (fnid, year_month). The feature row for month t holds rain up to t-1, so an IPC round in month t is
paired with rain from before that round. IPC columns are filled only in round months (empty otherwise)
and are TARGETS: never use them as inputs for the same round.
"""
import glob
import json
from pathlib import Path

import pandas as pd

from rainfall.ipc import IPC_COLS, zone_phases

RAW, OUT = Path("data/raw/fewsnet_ipc"), Path("data/processed/zones")
truth = pd.read_csv(RAW / "truth_train.csv")
areas = pd.read_csv(RAW / "areas.csv")[["fnid", "unit_type"]]
ipc = zone_phases(truth)
ipc.to_csv(OUT / "zone_ipc_phases.csv", index=False)

summary = {}
for f in sorted(glob.glob(str(OUT / "*_zone_rainfall_features.csv"))):
    feats = pd.read_csv(f)
    cc = feats.country_code.iloc[0]
    j = feats.merge(areas, on="fnid", how="left").merge(ipc, on=["fnid", "year_month"], how="left")
    assert len(j) == len(feats), "join must not add or drop rows"
    j["ipc_phase"] = j.ipc_phase.astype("Int64")
    j["ipc_crisis"] = j.ipc_crisis.astype("Int64")
    cols = ["country_code", "fnid", "geographic_unit_name", "unit_type", "year_month"]
    j = j[cols + [c for c in feats.columns if c not in cols] + IPC_COLS]
    j.to_csv(f.replace("_zone_rainfall_features.csv", "_zone_rainfall_features_ipc.csv"), index=False)
    lab = j[j.ipc_phase.notna()]
    summary[cc] = {"rows": len(j), "zones": int(j.fnid.nunique()), "rows_with_ipc": len(lab),
                   "zones_with_ipc": int(lab.fnid.nunique()), "rounds": int(lab.year_month.nunique()),
                   "first_round": lab.year_month.min(), "last_round": lab.year_month.max(),
                   "phase_counts": {int(k): int(v) for k, v in lab.ipc_phase.value_counts().sort_index().items()},
                   "share_crisis": round(float(lab.ipc_crisis.mean()), 3),
                   "share_assistance": round(float(lab.ipc_assistance.mean()), 3),
                   "rows_matched_by_name": int((lab.ipc_link == "matched_by_name").sum()),
                   "ipc_rows_missing_features": int(lab.rain_lag1.isna().sum())}
    print(cc, summary[cc])

(OUT / "zone_ipc_summary.json").write_text(json.dumps(summary, indent=2))
tot = sum(s["rows_with_ipc"] for s in summary.values())
print(f"\n{len(ipc):,} IPC zone-rounds; {tot:,} joined to feature rows")
