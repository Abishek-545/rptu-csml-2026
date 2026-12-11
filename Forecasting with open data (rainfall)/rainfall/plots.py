"""Figures for exploring the rainfall data and its features. Each function returns a matplotlib
Figure and, when `save` is given, writes a PNG there.

Colour rules: magnitude = one blue ramp (light = little rain, dark = a lot); above/below normal =
red (drier) - grey (normal) - blue (wetter); two groups = blue and orange, always with a legend.
"""
from pathlib import Path

import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm

INK, INK2, GRID = "#191919", "#666666", "#e5e5e5"
BLUE, ORANGE, GREY, RED = "#257de0", "#f47230", "#b3b3b3", "#dc3c3d"
SEQ = LinearSegmentedColormap.from_list(
    "seq_blue", ["#eef5fe", "#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"])
DIV = LinearSegmentedColormap.from_list(
    "dry_wet", ["#a3282a", "#ec4647", "#f6b0ae", "#efefef", "#9dc8f7", "#257de0", "#0f4a96"])
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def style():
    plt.rcParams.update({
        "font.size": 10, "axes.titlesize": 12, "axes.titleweight": "bold", "axes.titlelocation": "left",
        "axes.titlecolor": INK, "axes.labelcolor": INK2, "axes.edgecolor": "#cccccc",
        "xtick.color": INK2, "ytick.color": INK2, "axes.spines.top": False, "axes.spines.right": False,
        "figure.dpi": 100, "savefig.dpi": 150, "savefig.bbox": "tight", "legend.frameon": False,
    })


def _finish(fig, save):
    if save:
        Path(save).parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(save)
    return fig


def _full_years(clean):
    n = clean.groupby("year")["month"].nunique()
    return clean[clean["year"].isin(n[n == 12].index)]


def _north_to_south(units):
    """Department order and region order from north to south (by interior-point latitude)."""
    lat = units.set_index("adm2_id").representative_point().y
    region_lat = units.assign(lat=units.representative_point().y).groupby("adm1_name")["lat"].mean()
    return lat.sort_values(ascending=False), region_lat.sort_values(ascending=False)


def map_annual_mean(clean, units, save=None):
    """Choropleth: mean annual rainfall per department."""
    ann = _full_years(clean).groupby(["adm2_id", "year"])["rainfall_mm"].sum().groupby("adm2_id").mean()
    g = units.merge(ann.rename("mm"), left_on="adm2_id", right_index=True)
    lo, hi = g.loc[g["mm"].idxmin()], g.loc[g["mm"].idxmax()]
    fig, ax = plt.subplots(figsize=(7, 8.5))
    g.plot(column="mm", cmap=SEQ, edgecolor="white", linewidth=0.5, ax=ax, legend=True,
           legend_kwds={"shrink": 0.5, "label": "mean rainfall, mm per year"})
    g.dissolve("adm1_name").boundary.plot(ax=ax, color=INK, linewidth=0.8)
    for row, dx, dy in ((lo, 1.4, 0.5), (hi, -1.6, -0.9)):
        p = row.geometry.representative_point()
        ax.annotate(f"{row.adm2_name}\n{row.mm:,.0f} mm", (p.x, p.y), (p.x + dx, p.y + dy), fontsize=9,
                    ha="left" if dx > 0 else "right",
                    color=INK, arrowprops={"arrowstyle": "-", "color": INK2, "lw": 0.8})
    yrs = _full_years(clean)["year"]
    ax.set_title(f"Rain falls from {hi.mm:,.0f} mm/yr on the coast to {lo.mm:,.0f} mm/yr in the far north")
    ax.text(0, -0.04, f"Mean annual rainfall per department, {yrs.min()}–{yrs.max()}. Black lines = regions. "
            "Source: CHIRPS v3.0", transform=ax.transAxes, fontsize=8.5, color=INK2)
    ax.set_axis_off()
    return _finish(fig, save)


def seasonal_heatmap(clean, units, save=None):
    """Department x calendar month: mean rainfall. Rows ordered north (top) to south."""
    order, _ = _north_to_south(units)
    clim = _full_years(clean).groupby(["adm2_id", "month"])["rainfall_mm"].mean().unstack().loc[order.index]
    names = clean.drop_duplicates("adm2_id").set_index("adm2_id")
    labels = [f"{names.adm2_name[i]} ({names.adm1_name[i]})" for i in clim.index]
    fig, ax = plt.subplots(figsize=(8, 12))
    im = ax.imshow(clim.values, cmap=SEQ, aspect="auto")
    ax.set_xticks(range(12), MONTHS)
    ax.set_yticks(range(len(labels)), labels, fontsize=7.5)
    ax.tick_params(length=0)
    for s in ax.spines.values():
        s.set_visible(False)
    fig.colorbar(im, ax=ax, shrink=0.4, label="mean rainfall, mm per month")
    ax.set_title("The north has one rainy season (Jun–Sep); the south has two", pad=22)
    ax.text(0, 1.006, "Mean monthly rainfall per department, departments ordered north (top) to south",
            transform=ax.transAxes, fontsize=9, color=INK2)
    return _finish(fig, save)


def annual_anomaly_heatmap(clean, units, baseline=(1981, 2010), save=None):
    """Region x year: annual rainfall as % above/below the baseline normal."""
    _, rorder = _north_to_south(units)
    full = _full_years(clean)
    ann = full.groupby(["adm1_name", "adm2_id", "year"])["rainfall_mm"].sum().groupby(["adm1_name", "year"]).mean().unstack()
    normal = ann.loc[:, baseline[0]:baseline[1]].mean(axis=1)
    pct = (ann.div(normal, axis=0) * 100 - 100).loc[rorder.index]
    fig, ax = plt.subplots(figsize=(13, 4.2))
    im = ax.imshow(pct.values, cmap=DIV, norm=TwoSlopeNorm(0, -25, 25), aspect="auto")
    ax.set_yticks(range(len(pct)), pct.index)
    years = pct.columns.to_list()
    ax.set_xticks([i for i, y in enumerate(years) if y % 5 == 0], [y for y in years if y % 5 == 0])
    ax.tick_params(length=0)
    for s in ax.spines.values():
        s.set_visible(False)
    fig.colorbar(im, ax=ax, shrink=0.8, label="% vs normal (clipped at ±25%)", extend="both")
    recent = pct.loc[:, 2011:].mean().mean()
    ax.set_title(f"Since 2011 regions average {recent:+.0f}% vs the {baseline[0]}–{baseline[1]} normal", pad=22)
    ax.text(0, 1.02, "Annual rainfall by region (mean of its departments). Red = drier, blue = wetter. "
            "Regions ordered north (top) to south", transform=ax.transAxes, fontsize=9, color=INK2)
    return _finish(fig, save)


def distribution(clean, save=None):
    """Histogram of all department-month values."""
    v = clean["rainfall_mm"].dropna()
    dry = (v < 10).mean()
    fig, ax = plt.subplots(figsize=(9, 4))
    ax.hist(v, bins=np.arange(0, v.max() + 20, 20), color=BLUE, edgecolor="white", linewidth=0.6)
    ax.axvline(v.median(), color=INK, lw=1, ls="--")
    ax.text(v.median() + 15, ax.get_ylim()[1] * 0.9, f"median {v.median():.0f} mm", color=INK, fontsize=9)
    ax.set_xlabel("rainfall in one department in one month (mm)")
    ax.set_ylabel("number of department-months")
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    ax.set_xlim(0, 800)
    n_off = int((v > 800).sum())
    ax.text(790, ax.get_ylim()[1] * 0.5, f"{n_off} months above 800 mm\nnot shown", ha="right", fontsize=8.5, color=INK2)
    ax.set_title(f"{dry:.0%} of department-months get under 10 mm: dry seasons pile up at zero")
    return _finish(fig, save)


def example_series(clean, depts=("Mayo-Sava", "Mezam", "Wouri"), save=None):
    """Small multiples: monthly rainfall, its 12-month average, and flagged outliers."""
    fig, axes = plt.subplots(len(depts), 1, figsize=(12, 2.6 * len(depts)), sharex=True)
    for ax, name in zip(np.atleast_1d(axes), depts):
        d = clean[clean.adm2_name == name].assign(t=lambda x: pd.to_datetime(x.date)).sort_values("t")
        ax.plot(d.t, d.rainfall_mm, color=GREY, lw=0.6, label="monthly")
        ax.plot(d.t, d.rainfall_mm.rolling(12).mean(), color=BLUE, lw=2, label="12-month average")
        o = d[d.is_outlier]
        ax.scatter(o.t, o.rainfall_mm, s=36, color=ORANGE, edgecolor="white", linewidth=1, zorder=3,
                   label="flagged outlier")
        ax.set_title(f"{name} ({d.adm1_name.iloc[0]})", fontsize=10.5)
        ax.set_ylabel("mm / month")
        ax.grid(axis="y", color=GRID, lw=0.8)
        ax.set_axisbelow(True)
    np.atleast_1d(axes)[0].legend(loc="upper right", ncols=3, fontsize=9)
    fig.suptitle("Three climates: Sahel north, western highlands, wet coast", x=0.125, ha="left",
                 fontweight="bold", fontsize=12, color=INK)
    fig.tight_layout()
    return _finish(fig, save)


def spi_timeline(feats, regions=("Far North", "North-West"), start="2010-01", scale=6,
                 hfid_period=("2020-02", "2024-02"), save=None):
    """SPI by month for selected regions (mean of departments). Bars: blue wet, red dry."""
    col = f"spi_{scale}"
    f = feats.copy()
    # A feature at forecast month t describes the window ending at t-1: plot it at t-1.
    f["end"] = pd.to_datetime(f["year_month"]) - pd.offsets.MonthBegin(1)
    f = f[f["end"] >= start]
    fig, axes = plt.subplots(len(regions), 1, figsize=(12, 2.8 * len(regions)), sharex=True, sharey=True)
    for ax, reg in zip(np.atleast_1d(axes), regions):
        s = f[f.adm1_name == reg].groupby("end")[col].mean()
        ax.axvspan(pd.Timestamp(hfid_period[0]), pd.Timestamp(hfid_period[1]), color="#f3f3f3", zorder=0)
        ax.bar(s.index, s.values, width=25, color=np.where(s.values < 0, RED, BLUE))
        ax.axhline(0, color=INK2, lw=0.8)
        ax.axhline(-1, color=INK2, lw=0.8, ls="--")
        ax.text(s.index.min(), -1.15, "moderate drought (SPI < −1)", fontsize=8.5, color=INK2, va="top")
        ax.set_title(reg, fontsize=10.5)
        ax.set_ylabel(f"SPI-{scale}")
    first = np.atleast_1d(axes)[0]
    first.text(pd.Timestamp(hfid_period[0]), first.get_ylim()[1] * 0.92, "  HFID assessment period",
               fontsize=8.5, color=INK2, va="top")
    fig.suptitle(f"SPI-{scale}: dry spells (red) and wet spells (blue), mean of each region's departments",
                 x=0.125, ha="left", fontweight="bold", fontsize=12, color=INK)
    fig.tight_layout()
    return _finish(fig, save)


def feature_correlation(feats, cols, save=None):
    """Spearman correlation between features (rank-based: robust to the skew)."""
    c = feats[cols].corr(method="spearman")
    fig, ax = plt.subplots(figsize=(7.5, 6.5))
    im = ax.imshow(c.values, cmap=DIV, vmin=-1, vmax=1)
    ax.set_xticks(range(len(cols)), cols, rotation=45, ha="right")
    ax.set_yticks(range(len(cols)), cols)
    ax.tick_params(length=0)
    for s in ax.spines.values():
        s.set_visible(False)
    for i in range(len(cols)):
        for j in range(len(cols)):
            v = c.values[i, j]
            ax.text(j, i, f"{v:.2f}", ha="center", va="center", fontsize=7.5,
                    color="white" if abs(v) > 0.6 else INK)
    fig.colorbar(im, ax=ax, shrink=0.7, label="Spearman correlation")
    ax.set_title("Each SPI nearly duplicates its %-of-normal twin; raw totals carry separate information", fontsize=11)
    return _finish(fig, save)


def hfid_transitions(hfid: pd.DataFrame, iso3: str = "CMR") -> pd.DataFrame:
    """FEWS NET phase at each assessment (origin t) and at the next one (target)."""
    x = hfid[hfid.iso3 == iso3].copy()
    x["phase"] = pd.to_numeric(x["ipc_phase_fews"], errors="coerce")
    x = x[x.phase.between(1, 5)].sort_values(["ADMIN2", "year_month"])
    g = x.groupby("ADMIN2")
    x["next_month"], x["next_phase"] = g["year_month"].shift(-1), g["phase"].shift(-1)
    x = x.dropna(subset=["next_phase"])
    x["target_crisis"] = (x.next_phase >= 3).astype(int)
    return x.rename(columns={"ADMIN2": "hfid_admin2"})[
        ["hfid_admin2", "year_month", "phase", "next_month", "next_phase", "target_crisis"]]


def features_vs_crisis(feats, hfid, feature="spi_6", eda_end="2022-12", save=None):
    """Feature value at forecast time, split by whether the NEXT assessment was a crisis.
    Only uses transitions whose target month is <= eda_end, so later periods stay unseen."""
    t = hfid_transitions(hfid)
    t = t[t.next_month <= eda_end]
    m = t.merge(feats, on=["hfid_admin2", "year_month"], how="left")
    ever = m.groupby("hfid_admin2")["target_crisis"].max()
    m = m[m.hfid_admin2.isin(ever[ever == 1].index)]
    groups = {"Far North": m.adm1_name == "Far North",
              "North-West + South-West": m.adm1_name.isin(["North-West", "South-West"])}
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.5), sharey=True)
    rng = np.random.default_rng(0)
    for ax, (name, mask) in zip(axes, groups.items()):
        for x, (lab, col) in enumerate([(0, BLUE), (1, ORANGE)]):
            v = m.loc[mask & (m.target_crisis == lab), feature].dropna()
            ax.scatter(x + rng.uniform(-0.18, 0.18, len(v)), v, s=22, color=col, alpha=0.75,
                       edgecolor="white", linewidth=0.6)
            if len(v):
                ax.hlines(v.median(), x - 0.28, x + 0.28, color=INK, lw=2)
                ax.text(x + 0.31, v.median(), f"median {v.median():+.2f}", va="center", fontsize=8.5, color=INK)
        n0 = int((mask & (m.target_crisis == 0)).sum()); n1 = int((mask & (m.target_crisis == 1)).sum())
        ax.set_xticks([0, 1], [f"next phase 1–2\n(n={n0})", f"next phase 3+ crisis\n(n={n1})"])
        ax.set_xlim(-0.6, 1.9)
        ax.axhline(0, color=INK2, lw=0.8)
        ax.grid(axis="y", color=GRID, lw=0.8)
        ax.set_axisbelow(True)
        ax.set_title(name, fontsize=10.5)
    axes[0].set_ylabel(f"{feature} at forecast time")
    fig.suptitle(f"{feature} at the forecast month vs crisis at the next assessment "
                 f"(departments ever in crisis; targets up to {eda_end})",
                 x=0.07, ha="left", fontweight="bold", fontsize=12, color=INK)
    fig.tight_layout()
    return _finish(fig, save)
