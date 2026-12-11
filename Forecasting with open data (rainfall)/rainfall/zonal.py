"""Aggregate gridded rainfall to admin polygons (zonal mean)."""
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from rasterstats import zonal_stats
from tqdm import tqdm

from .chirps import NODATA


def zonal_mean(raster_path: Path, units: gpd.GeoDataFrame) -> np.ndarray:
    """Mean rainfall per polygon. Polygons too small to contain a pixel centre
    fall back to all_touched=True so they never come out empty."""
    with rasterio.open(raster_path) as src:
        arr, aff = src.read(1), src.transform
    kw = dict(affine=aff, nodata=NODATA, stats=["mean"])
    means = np.array([s["mean"] for s in zonal_stats(units.geometry, arr, **kw)], dtype=float)
    missing = np.isnan(means)
    if missing.any():
        fb = zonal_stats(units.geometry[missing], arr, all_touched=True, **kw)
        means[missing] = [s["mean"] for s in fb]
    return means


def build_table(rasters: dict, units: gpd.GeoDataFrame, id_cols: list) -> pd.DataFrame:
    """rasters: {(year, month): path}. Returns a long table: one row per unit per month."""
    frames = []
    for (y, m), path in tqdm(sorted(rasters.items()), desc="Zonal stats"):
        df = units[id_cols].copy()
        df["year"], df["month"] = y, m
        df["rainfall_mm"] = zonal_mean(path, units)
        frames.append(df)
    out = pd.concat(frames, ignore_index=True)
    out.insert(len(id_cols), "date", pd.to_datetime(dict(year=out.year, month=out.month, day=1)).dt.strftime("%Y-%m"))
    out["rainfall_mm"] = out["rainfall_mm"].round(2)
    return out
