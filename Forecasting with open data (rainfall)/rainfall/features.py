"""Rainfall features for the Stage 1 food-security model.

Each output row = (department, forecast month t). Every feature uses rainfall from months
BEFORE t only (t-1 and earlier), so a forecast made at month t never sees month t or later.

"Normal" rainfall (climatology) and the SPI distributions are fitted on a fixed baseline
(default 1981-2010) that ends before the first HFID label (2020), so they carry no
information from the validation or test years.
"""
import numpy as np
import pandas as pd
from scipy import stats

BASELINE = (1981, 2010)
SCALES = (3, 6, 12)  # accumulation windows in months

# Feature dictionary: what each column means. Written to features.json by make_features.py.
FEATURES = {
    "rain_lag1": ("mm", "Rainfall in the month before t (t-1)."),
    "rain_sum_3m": ("mm", "Total rainfall over the 3 months before t (t-3 .. t-1)."),
    "rain_sum_6m": ("mm", "Total rainfall over the 6 months before t (t-6 .. t-1)."),
    "rain_sum_12m": ("mm", "Total rainfall over the 12 months before t (t-12 .. t-1)."),
    "rain_anom_3m": ("mm", "rain_sum_3m minus its baseline mean for the same calendar months. Negative = drier than normal."),
    "rain_pct_normal_6m": ("%", "rain_sum_6m as % of its baseline mean for the same calendar months. 100 = normal. Empty when normal < 10 mm."),
    "rain_pct_normal_12m": ("%", "rain_sum_12m as % of its baseline mean. 100 = normal."),
    "spi_3": ("z-score", "Standardized Precipitation Index over the 3 months before t. < -1 = moderate drought, > 1 = wet. Unreliable in dry-season months."),
    "spi_6": ("z-score", "Standardized Precipitation Index over the 6 months before t."),
    "spi_12": ("z-score", "Standardized Precipitation Index over the 12 months before t."),
}


def _spi(x: pd.Series, end_month: pd.Series, base: pd.Series, unit: pd.Series) -> pd.Series:
    """Standardized Precipitation Index (McKee et al. 1993, WMO-recommended).

    For each department and calendar end-month, fit a gamma distribution to the baseline
    k-month totals (plus the share q of exact zeros), then map every total to the matching
    point of a standard normal: SPI = Phi^-1(q + (1-q) * Gamma_cdf(x)). Clipped to [-3, 3].
    """
    out = pd.Series(np.nan, index=x.index)
    for (u, m), idx in x.groupby([unit, end_month]).groups.items():
        xb = x[idx][base[idx]].dropna()
        pos = xb[xb > 0]
        if len(pos) < 10:  # not enough baseline years to fit
            continue
        q = (xb == 0).mean()
        a, _, scale = stats.gamma.fit(pos, floc=0)
        vals = x[idx]
        p = q + (1 - q) * stats.gamma.cdf(vals.clip(lower=0), a, scale=scale)
        p = np.clip(p, stats.norm.cdf(-3), stats.norm.cdf(3))
        out[idx] = np.where(vals.notna(), stats.norm.ppf(p), np.nan)
    return out


def build_features(clean: pd.DataFrame, baseline=BASELINE, unit_col: str = "adm2_id", keep: list | None = None) -> pd.DataFrame:
    """clean: the cleaned long table (one row per unit per month; unit = department or FEWS NET zone).
    Returns one row per unit per forecast month t with the FEATURES columns.
    keep: id columns copied to the output (default: the department columns)."""
    if keep is None:
        keep = ["iso3", "adm1_name", "adm2_id", "adm2_name", "hfid_admin1", "hfid_admin2"]
    keep = [c for c in keep if c in clean.columns]
    d = clean[keep + ["date", "rainfall_mm"]].copy()
    d["date"] = pd.to_datetime(d["date"])
    d = d.sort_values([unit_col, "date"]).reset_index(drop=True)
    d["end_month"] = d["date"].dt.month
    base = d["date"].dt.year.between(*baseline)
    g = d.groupby(unit_col)["rainfall_mm"]

    # Quantities for the window ENDING at month s (inclusive). Shifted to t = s + 1 at the end.
    w = pd.DataFrame(index=d.index)
    w["rain_lag1"] = d["rainfall_mm"]
    for k in SCALES:
        w[f"rain_sum_{k}m"] = g.transform(lambda s, k=k: s.rolling(k, min_periods=k).sum())

    def normal(col):  # baseline mean per unit and calendar end-month
        clim = w.loc[base, col].groupby([d.loc[base, unit_col], d.loc[base, "end_month"]]).mean()
        return pd.MultiIndex.from_frame(d[[unit_col, "end_month"]]).map(clim).to_numpy()

    w["rain_anom_3m"] = w["rain_sum_3m"] - normal("rain_sum_3m")
    for k in (6, 12):
        n = normal(f"rain_sum_{k}m")
        w[f"rain_pct_normal_{k}m"] = np.where(n >= 10, w[f"rain_sum_{k}m"] / n * 100, np.nan)
    for k in SCALES:
        w[f"spi_{k}"] = _spi(w[f"rain_sum_{k}m"], d["end_month"], base, d[unit_col])

    # Shift by one month within each department: the row for forecast month t gets month t-1's window.
    feats = w.groupby(d[unit_col]).shift(1)
    out = d[keep].copy()
    out.insert(len(keep), "year_month", d["date"].dt.strftime("%Y-%m"))
    out = pd.concat([out, feats[list(FEATURES)].round(3)], axis=1)
    return out
