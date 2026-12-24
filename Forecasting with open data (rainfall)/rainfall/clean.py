"""Clean and validate the admin-level monthly rainfall table produced by run_pipeline.py."""
import unicodedata

import numpy as np
import pandas as pd


def _normalise_name(s: pd.Series) -> pd.Series:
    """Trim whitespace, collapse repeated spaces and normalise unicode (é stored two ways, etc.)."""
    return (s.astype("string").str.strip().str.replace(r"\s+", " ", regex=True)
             .map(lambda x: unicodedata.normalize("NFC", x) if isinstance(x, str) else x))


def clean(df: pd.DataFrame, unit_col: str = "adm2_id", name_col: str | None = None, lead: list | None = None):
    """Return (clean_df, report_dict). Never silently drops data: every change is counted in the report.

    unit_col: one row per unit per month (adm2_id for departments, fnid for FEWS NET zones).
    name_col: the unit's readable name (default: unit_col with _id -> _name).
    lead: id/name columns to keep at the front, in order (default: iso3, adm1_name, unit_col, name_col).
    Unit-level extras such as n_pixels are kept when listed in lead."""
    name_col = name_col or unit_col.replace("_id", "_name")
    rep = {"rows_in": len(df)}
    df = df.copy()

    # 1. Types and text normalisation
    for c in [c for c in df.columns if c.endswith("_name") or c.endswith("_id") or c == "iso3"]:
        df[c] = _normalise_name(df[c])
    df["date"] = pd.to_datetime(df["date"], format="%Y-%m")
    df["year"], df["month"] = df["date"].dt.year, df["date"].dt.month
    df["rainfall_mm"] = pd.to_numeric(df["rainfall_mm"], errors="coerce")

    # 2. Duplicate unit-month rows: collapse only if they agree; conflicting values stop the pipeline
    #    (Stage 1 guide: never resolve a conflict by silently keeping the first row).
    conflicts = df.groupby([unit_col, "date"])["rainfall_mm"].nunique(dropna=False)
    if (conflicts > 1).any():
        raise ValueError(f"Conflicting values for the same unit and month:\n{conflicts[conflicts > 1].head(20)}")
    dup = df.duplicated([unit_col, "date"], keep="first")
    rep["duplicates_removed"] = int(dup.sum())
    df = df[~dup]

    # 3. Physically impossible values -> missing (negative rain, leftover -9999 fill values)
    bad = df["rainfall_mm"] < 0
    rep["negative_values_set_missing"] = int(bad.sum())
    df.loc[bad, "rainfall_mm"] = np.nan

    # 4. Complete panel: every unit x every month (missing months become explicit NaN rows)
    units = df.drop(columns=["date", "year", "month", "rainfall_mm"]).drop_duplicates(unit_col)
    all_months = pd.date_range(df["date"].min(), df["date"].max(), freq="MS")
    grid = pd.MultiIndex.from_product([units[unit_col], all_months], names=[unit_col, "date"]).to_frame(index=False)
    full = grid.merge(units, on=unit_col).merge(df[[unit_col, "date", "rainfall_mm"]], on=[unit_col, "date"], how="left")
    rep["missing_unit_months_added"] = len(full) - len(df)
    full["year"], full["month"] = full["date"].dt.year, full["date"].dt.month

    # 5. Missing values are LEFT missing (never interpolated). Interpolation would use next month's
    #    rainfall to fill this month = future information = leakage under the Stage 1 rules.
    #    Any imputation must happen later, inside the model pipeline, fitted on training data only.
    full = full.sort_values([unit_col, "date"]).reset_index(drop=True)
    full["is_missing"] = full["rainfall_mm"].isna()
    rep["missing_values"] = int(full["is_missing"].sum())

    # 6. Flag (do NOT remove) statistical outliers: far from that unit's usual rain for that calendar month.
    #    Extreme rain is real and matters for forecasting, so we only mark it for inspection.
    #    NOTE: the flag uses the whole 1981-2026 record, so it is a QUALITY flag only. Never use it as a model feature.
    g = full.groupby([unit_col, "month"])["rainfall_mm"]
    med = g.transform("median")
    mad = g.transform(lambda s: (s - s.median()).abs().median())
    robust_z = (full["rainfall_mm"] - med) / (1.4826 * mad.replace(0, np.nan))
    full["is_outlier"] = (robust_z.abs() > 5) & ((full["rainfall_mm"] - med).abs() > 50)
    rep["outliers_flagged"] = int(full["is_outlier"].sum())

    full["rainfall_mm"] = full["rainfall_mm"].round(2)
    full["date"] = full["date"].dt.strftime("%Y-%m")
    if lead is None:
        lead = [c for c in ["iso3", "adm1_name", unit_col, name_col] if c in full.columns]
        order = lead[:2] + [name_col, "date"]
    else:
        order = lead[:lead.index(unit_col) + 1] + ["date"]
    full = full[lead + ["date", "year", "month", "rainfall_mm", "is_missing", "is_outlier"]]
    full = full.sort_values(order).reset_index(drop=True)

    rep.update(rows_out=len(full), units=int(full[unit_col].nunique()), months=len(all_months),
               period=f"{all_months[0]:%Y-%m} to {all_months[-1]:%Y-%m}")
    return full, rep


def to_wide(df: pd.DataFrame, name_col: str = "adm2_name") -> pd.DataFrame:
    """date x unit matrix — handy for time-series models."""
    return df.pivot(index="date", columns=name_col, values="rainfall_mm")
