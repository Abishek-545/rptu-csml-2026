"""Task 1b: clean + validate the raw admin-level rainfall CSV and write a data-quality report.

    python clean_data.py data/preprocessed/cmr_adm2_chirps_monthly_1981-01_2026-10.csv

Reads from data/preprocessed/ and writes to data/processed/ (the input file is never modified).
"""
import json
import sys
from pathlib import Path

import pandas as pd

from rainfall.clean import clean, to_wide

src = Path(sys.argv[1])
out_dir = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("data/processed")
out_dir.mkdir(parents=True, exist_ok=True)
raw = pd.read_csv(src)
df, rep = clean(raw)

stem = src.stem
out_long = out_dir / (f"{stem}_clean.csv")
out_wide = out_dir / (f"{stem}_clean_wide.csv")
df.to_csv(out_long, index=False)
to_wide(df).to_csv(out_wide)

# Summary statistics for the report
annual = df.groupby(["adm2_name", "year"])["rainfall_mm"].sum()
full_years = df.groupby("year")["month"].nunique().loc[lambda s: s == 12].index
annual = annual[annual.index.get_level_values("year").isin(full_years)]
clim = df.groupby("month")["rainfall_mm"].mean().round(1)
rep["annual_total_mm_by_unit"] = {
    "min_mean": annual.groupby(level=0).mean().round(0).idxmin(),
    "max_mean": annual.groupby(level=0).mean().round(0).idxmax(),
    "range_of_unit_means": [round(annual.groupby(level=0).mean().min()), round(annual.groupby(level=0).mean().max())],
}
rep["national_monthly_climatology_mm"] = clim.to_dict()
rep["outlier_examples"] = (df[df.is_outlier].nlargest(10, "rainfall_mm")
                           [["adm1_name", "adm2_name", "date", "rainfall_mm"]].to_dict("records"))

(out_dir / f"{stem}_quality_report.json").write_text(json.dumps(rep, indent=2, default=str))
print(json.dumps(rep, indent=2, default=str))
print(f"\nWrote:\n  {out_long}\n  {out_wide}")
