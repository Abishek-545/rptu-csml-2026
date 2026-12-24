"""Figures for the zone-level (FEWS NET fnid) rainfall data, all 10 benchmark countries.

Same colour rules as plots.py: magnitude = one blue ramp; above/below normal = red (drier) -
grey (normal) - blue (wetter); phases = one ramp from light (Phase 1) to dark (Phase 4).
Every function returns a matplotlib Figure and writes a PNG when `save` is given.
"""
import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import BoundaryNorm, TwoSlopeNorm

from .plots import BLUE, DIV, GREY, GRID, INK, INK2, MONTHS, ORANGE, RED, SEQ, _finish

COUNTRIES = {"AF": "Afghanistan", "CM": "Cameroon", "ET": "Ethiopia", "GT": "Guatemala", "HT": "Haiti",
             "KE": "Kenya", "MZ": "Mozambique", "NG": "Nigeria", "SO": "Somalia", "ZW": "Zimbabwe"}
PHASE_COL = {1: "#cce3fd", 2: "#6aabf1", 3: "#2370cd", 4: "#0e3d7e"}


def _full_years(clean):
    n = clean.groupby("year")["month"].nunique()
    return clean[clean["year"].isin(n[n == 12].index)]


def annual_mean(clean) -> pd.Series:
    """Mean yearly rainfall per zone (complete years only)."""
    return _full_years(clean).groupby(["fnid", "year"])["rainfall_mm"].sum().groupby("fnid").mean()


def check_table(clean: pd.DataFrame, report: dict) -> pd.DataFrame:
    """One row per country: size of the panel and what cleaning found."""
    z = clean.drop_duplicates("fnid")
    t = pd.DataFrame({
        "country": z.groupby("country_code").size().index.map(COUNTRIES),
        "zones": z.groupby("country_code").size(),
        "months": clean.groupby("country_code").date.nunique(),
        "rows": clean.groupby("country_code").size(),
        "missing": clean.groupby("country_code").is_missing.sum(),
        "outliers": clean.groupby("country_code").is_outlier.sum(),
        "tiny zones (all-touched)": z.groupby("country_code").used_all_touched.sum(),
        "median pixels per zone": z.groupby("country_code").n_pixels.median(),
        "mean annual mm": annual_mean(clean).groupby(z.set_index("fnid").country_code).mean().round(0),
    })
    t["outliers per 1,000"] = (t.outliers / t.rows * 1000).round(2)
    assert all(report[c]["duplicates_removed"] == 0 for c in t.index)
    return t


def map_annual_mean(clean, zones, save=None):
    """Small multiples: mean annual rainfall per zone, one shared colour scale."""
    ann = annual_mean(clean)
    g = zones.merge(ann.rename("mm"), left_on="fnid", right_index=True)
    bins = [0, 100, 250, 500, 750, 1000, 1500, 2000, 3000, 5000]
    norm = BoundaryNorm(bins, SEQ.N)
    fig, axes = plt.subplots(2, 5, figsize=(16, 7.4))
    for ax, cc in zip(axes.flat, COUNTRIES):
        s = g[g.country_code == cc]
        s.plot(column="mm", cmap=SEQ, norm=norm, edgecolor="white", linewidth=0.15, ax=ax)
        ax.set_title(f"{COUNTRIES[cc]}  ({len(s)} zones)", fontsize=10.5)
        ax.text(0, -0.04, f"{s.mm.min():,.0f} – {s.mm.max():,.0f} mm", transform=ax.transAxes,
                fontsize=8.5, color=INK2, va="top")
        ax.set_axis_off()
    sm = plt.cm.ScalarMappable(cmap=SEQ, norm=norm)
    cb = fig.colorbar(sm, ax=axes, orientation="horizontal", fraction=0.035, pad=0.06, aspect=50)
    cb.set_label("mean rainfall, mm per year (1981–2025)")
    fig.suptitle("Mean yearly rainfall per FEWS NET zone", x=0.125, ha="left", fontweight="bold", fontsize=13)
    return _finish(fig, save)


def seasonal_heatmap(clean, save=None):
    """Country x calendar month: share of the yearly rain that falls in each month."""
    m = _full_years(clean).groupby(["country_code", "month"])["rainfall_mm"].mean().unstack()
    share = m.div(m.sum(axis=1), axis=0) * 100
    share.index = share.index.map(COUNTRIES)
    fig, ax = plt.subplots(figsize=(9, 4.6))
    im = ax.imshow(share.values, cmap=SEQ, aspect="auto", vmin=0)
    ax.set_xticks(range(12), MONTHS)
    ax.set_yticks(range(len(share)), share.index)
    for i in range(share.shape[0]):
        for j in range(12):
            v = share.values[i, j]
            ax.text(j, i, f"{v:.0f}", ha="center", va="center", fontsize=8, color="white" if v > 14 else INK)
    ax.tick_params(length=0)
    for s in ax.spines.values():
        s.set_visible(False)
    fig.colorbar(im, ax=ax, shrink=0.8, label="% of the yearly rain")
    ax.set_title("When it rains: % of yearly rainfall in each month (zone average)")
    return _finish(fig, save)


def annual_anomaly_heatmap(clean, baseline=(1981, 2010), labels_from=None, save=None):
    """Country x year: yearly rainfall as % above/below the 1981-2010 normal."""
    y = _full_years(clean).groupby(["country_code", "fnid", "year"])["rainfall_mm"].sum()
    y = y.groupby(["country_code", "year"]).mean().unstack()
    normal = y.loc[:, baseline[0]:baseline[1]].mean(axis=1)
    pct = y.sub(normal, axis=0).div(normal, axis=0) * 100
    fig, ax = plt.subplots(figsize=(13, 4.4))
    im = ax.imshow(pct.values, cmap=DIV, norm=TwoSlopeNorm(0, -30, 30), aspect="auto")
    years = pct.columns.to_numpy()
    step = 5
    ax.set_xticks(np.arange(len(years))[::step], years[::step])
    ax.set_yticks(range(len(pct)), pct.index.map(COUNTRIES))
    if labels_from:
        for i, cc in enumerate(pct.index):
            if cc in labels_from:
                x0 = np.searchsorted(years, int(labels_from[cc][:4])) - 0.5
                ax.plot([x0, x0], [i - 0.45, i + 0.45], color=INK, lw=1.6)
    ax.tick_params(length=0)
    for s in ax.spines.values():
        s.set_visible(False)
    fig.colorbar(im, ax=ax, shrink=0.85, label="% vs 1981–2010 normal (clipped at ±30%)", extend="both")
    ax.set_title("Wet and dry years per country (red = drier, blue = wetter)")
    ax.text(0, -0.13, "Black tick = first IPC label for that country. Complete years only (1981–2025).",
            transform=ax.transAxes, fontsize=8.5, color=INK2)
    return _finish(fig, save)


def distribution(clean, save=None):
    """Monthly rainfall per country: box plots on a log scale plus the share of near-dry months."""
    order = list(COUNTRIES)
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(13, 4.6), gridspec_kw={"width_ratios": [2.2, 1]}, sharey=True)
    data = [clean.loc[clean.country_code == c, "rainfall_mm"].clip(lower=0.1).to_numpy() for c in order]
    bp = a1.boxplot(data, vert=False, whis=(1, 99), showfliers=False, widths=0.6, patch_artist=True,
                    medianprops={"color": INK, "lw": 1.6})
    for b in bp["boxes"]:
        b.set(facecolor="#cce3fd", edgecolor=BLUE)
    a1.set_xscale("log")
    a1.set_yticks(range(1, len(order) + 1), [COUNTRIES[c] for c in order])
    a1.invert_yaxis()
    a1.set_xlabel("rainfall in one zone-month, mm (log scale; whiskers 1st–99th percentile)")
    a1.grid(axis="x", color=GRID, lw=0.8)
    a1.set_title("Monthly rainfall per zone")
    dry = [(clean.loc[clean.country_code == c, "rainfall_mm"] < 10).mean() * 100 for c in order]
    a2.barh(range(1, len(order) + 1), dry, color=BLUE, height=0.6)
    for i, v in enumerate(dry, 1):
        a2.text(v + 1, i, f"{v:.0f}%", va="center", fontsize=8.5, color=INK)
    a2.set_xlim(0, max(dry) * 1.25)
    a2.set_xlabel("% of zone-months under 10 mm")
    a2.grid(axis="x", color=GRID, lw=0.8)
    a2.set_title("Near-dry months")
    return _finish(fig, save)


def zone_size(clean, save=None):
    """CHIRPS pixels per zone: small zones get noisier averages."""
    z = clean.drop_duplicates("fnid")
    order = list(COUNTRIES)
    fig, ax = plt.subplots(figsize=(10, 4.2))
    data = [z.loc[z.country_code == c, "n_pixels"].to_numpy() for c in order]
    bp = ax.boxplot(data, vert=False, whis=(0, 100), widths=0.6, patch_artist=True, showfliers=False,
                    medianprops={"color": INK, "lw": 1.6})
    for b in bp["boxes"]:
        b.set(facecolor="#cce3fd", edgecolor=BLUE)
    for i, c in enumerate(order, 1):
        n = int(z.loc[z.country_code == c, "used_all_touched"].sum())
        if n:
            ax.text(1.05, i, f"{n} tiny", va="center", fontsize=8.5, color=ORANGE, transform=ax.get_yaxis_transform())
    ax.set_xscale("log")
    ax.set_yticks(range(1, len(order) + 1), [COUNTRIES[c] for c in order])
    ax.invert_yaxis()
    ax.axvline(4, color=ORANGE, lw=1, ls="--")
    ax.set_xlabel("CHIRPS pixels (~5.5 km) inside the zone, log scale (whiskers = min / max)")
    ax.grid(axis="x", color=GRID, lw=0.8)
    ax.set_title("How many rainfall pixels each zone averages over")
    ax.text(0, -0.2, "Dashed line = 4 pixels. 'Tiny' = no pixel centre inside, so every touched pixel is used.",
            transform=ax.transAxes, fontsize=8.5, color=INK2)
    return _finish(fig, save)


def example_series(clean, fnids, save=None):
    """Monthly rainfall and its 12-month average for a few zones; flagged outliers in orange."""
    fig, axes = plt.subplots(len(fnids), 1, figsize=(12, 2.5 * len(fnids)), sharex=True)
    for ax, f in zip(np.atleast_1d(axes), fnids):
        d = clean[clean.fnid == f].assign(t=lambda x: pd.to_datetime(x.date))
        ax.plot(d.t, d.rainfall_mm, color=GREY, lw=0.6, label="monthly")
        ax.plot(d.t, d.rainfall_mm.rolling(12).mean(), color=BLUE, lw=2, label="12-month average")
        o = d[d.is_outlier]
        ax.scatter(o.t, o.rainfall_mm, s=30, color=ORANGE, edgecolor="white", lw=0.8, zorder=3,
                   label=f"flagged outlier ({len(o)})")
        name = d.geographic_unit_name.iloc[0]
        ax.set_title(f"{COUNTRIES[d.country_code.iloc[0]]} · {name[:70]} ({f})", fontsize=10.5)
        ax.set_ylabel("mm / month")
        ax.grid(axis="y", color=GRID, lw=0.8)
        ax.legend(loc="upper left", ncol=3, fontsize=8.5)
    return _finish(fig, save)


def spi_baseline_check(feats, baseline=(1981, 2010)) -> pd.DataFrame:
    """Over the baseline years a correct SPI has mean ~0 and SD ~1."""
    y = feats.year_month.str[:4].astype(int)
    b = feats[(y > baseline[0]) & (y <= baseline[1])]
    out = b.groupby("country_code")[["spi_3", "spi_6", "spi_12"]].agg(["mean", "std"]).round(2)
    out.index = out.index.map(COUNTRIES)
    return out


def spi_timeline(feats, labels_from, scale=6, start="2005-01", save=None):
    """Country-average SPI per month; red bars = drier than normal. Grey band = IPC label period."""
    f = feats[feats.year_month >= start]
    s = f.groupby(["country_code", "year_month"])[f"spi_{scale}"].mean().unstack(0)
    s.index = pd.to_datetime(s.index) - pd.DateOffset(months=1)  # feature at t describes the window ending t-1
    fig, axes = plt.subplots(len(COUNTRIES), 1, figsize=(12, 1.25 * len(COUNTRIES)), sharex=True, sharey=True)
    for ax, cc in zip(axes, COUNTRIES):
        v = s[cc].dropna()
        ax.axvspan(pd.Timestamp(labels_from[cc]), v.index.max(), color="#f3f3f3", zorder=0)
        ax.bar(v.index, v.values, width=25, color=np.where(v.values < 0, RED, BLUE))
        ax.axhline(0, color=INK2, lw=0.6)
        ax.set_ylim(-2.2, 2.2)
        ax.set_yticks([-1, 0, 1])
        ax.text(0.005, 0.85, COUNTRIES[cc], transform=ax.transAxes, fontsize=9.5, fontweight="bold", color=INK)
        ax.grid(axis="y", color=GRID, lw=0.6)
    fig.suptitle(f"SPI-{scale}, average of all zones in each country (grey = months with IPC labels)",
                 x=0.125, ha="left", fontweight="bold", fontsize=12, y=0.995)
    fig.subplots_adjust(hspace=0.15, top=0.965)
    return _finish(fig, save)


def feature_vs_phase(rows, feature="spi_6", save=None):
    """Box plot of a feature by the IPC phase observed at that round, per country."""
    fig, axes = plt.subplots(2, 5, figsize=(16, 7.4), sharey=True)
    fig.subplots_adjust(hspace=0.45)
    for ax, cc in zip(axes.flat, COUNTRIES):
        d = rows[rows.country_code == cc]
        ph = [p for p in (1, 2, 3, 4) if (d.phase == p).sum() >= 10]
        bp = ax.boxplot([d.loc[d.phase == p, feature].dropna() for p in ph], positions=ph, widths=0.6,
                        showfliers=False, patch_artist=True, medianprops={"color": INK, "lw": 1.6})
        for b, p in zip(bp["boxes"], ph):
            b.set(facecolor=PHASE_COL[p], edgecolor=INK2)
        ax.axhline(0, color=INK2, lw=0.8)
        n = {p: int((d.phase == p).sum()) for p in (1, 2, 3, 4)}
        ax.set_xticks([1, 2, 3, 4], [f"P{p}\n{n[p]:,}" if p in ph else f"P{p}\n–" for p in (1, 2, 3, 4)],
                      fontsize=8.5)
        ax.set_xlim(0.4, 4.6)
        ax.set_ylim(-3, 3)
        ax.grid(axis="y", color=GRID, lw=0.8)
        ax.set_title(COUNTRIES[cc], fontsize=10.5)
    axes[0, 0].set_ylabel(feature)
    axes[1, 0].set_ylabel(feature)
    fig.suptitle(f"{feature} before each IPC round, split by the phase at that round (rounds to 2022-10; number = zone-rounds; "
                 "phases with < 10 cases hidden)", x=0.125, ha="left", fontweight="bold", fontsize=12)
    return _finish(fig, save)


def crisis_rate_by_bin(rows, feature="spi_6", bins=(-np.inf, -1.5, -1, -0.5, 0.5, 1, 1.5, np.inf), save=None):
    """Share of zone-rounds in Phase 3+ for each feature bin, per country (dot = bin, line = country)."""
    r = rows.dropna(subset=[feature]).copy()
    r["bin"] = pd.cut(r[feature], list(bins))
    t = r.groupby(["country_code", "bin"], observed=True).agg(p3=("phase", lambda s: (s >= 3).mean() * 100),
                                                               n=("phase", "size")).reset_index()
    t = t[t.n >= 20]
    labels = ["< −1.5", "−1.5 to −1", "−1 to −0.5", "−0.5 to 0.5", "0.5 to 1", "1 to 1.5", "> 1.5"]
    fig, axes = plt.subplots(2, 5, figsize=(16, 6), sharex=True, sharey=True)
    for ax, cc in zip(axes.flat, COUNTRIES):
        d = t[t.country_code == cc]
        x = d.bin.cat.codes
        base = (rows.loc[rows.country_code == cc, "phase"] >= 3).mean() * 100
        ax.axhline(base, color=INK2, lw=0.8, ls="--")
        ax.plot(x, d.p3, color=BLUE, lw=2, marker="o", ms=6, markeredgecolor="white")
        ax.set_title(COUNTRIES[cc], fontsize=10.5)
        ax.grid(axis="y", color=GRID, lw=0.8)
        ax.set_xticks(range(len(labels)), labels, rotation=60, fontsize=8)
    axes[0, 0].set_ylabel("% of zone-rounds in Phase 3+")
    axes[1, 0].set_ylabel("% of zone-rounds in Phase 3+")
    fig.suptitle(f"Share in crisis (Phase 3+) by {feature} bin (dashed = country average; bins with < 20 cases hidden)",
                 x=0.125, ha="left", fontweight="bold", fontsize=12)
    return _finish(fig, save)
