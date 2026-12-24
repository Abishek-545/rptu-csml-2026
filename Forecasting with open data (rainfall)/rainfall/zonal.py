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


def zone_pixels(units: gpd.GeoDataFrame, transform, shape) -> tuple[list, np.ndarray]:
    """Flat pixel indices inside each polygon (pixel-centre rule, same as rasterstats).
    Polygons too small to contain a pixel centre use every pixel they touch."""
    from rasterio.features import geometry_mask
    idx, touched = [], np.zeros(len(units), dtype=bool)
    for i, geom in enumerate(units.geometry):
        m = ~geometry_mask([geom], out_shape=shape, transform=transform, all_touched=False)
        if not m.any():
            m = ~geometry_mask([geom], out_shape=shape, transform=transform, all_touched=True)
            touched[i] = True
        idx.append(np.flatnonzero(m))
    return idx, touched


def build_table_fast(rasters: dict, units: gpd.GeoDataFrame, id_cols: list) -> pd.DataFrame:
    """Same output as build_table, for many months on ONE fixed grid (e.g. one country's crops):
    pixel sets are found once, then every month is averaged at once. Adds n_pixels and
    used_all_touched columns so tiny zones can be spotted."""
    keys = sorted(rasters)
    with rasterio.open(rasters[keys[0]]) as src:
        transform, shape = src.transform, src.shape
    stack = np.empty((len(keys), shape[0] * shape[1]), dtype="float32")
    for k, key in enumerate(keys):
        with rasterio.open(rasters[key]) as src:
            assert src.shape == shape and src.transform == transform, f"grid changed at {key}"
            stack[k] = src.read(1).ravel()
    stack[stack == NODATA] = np.nan
    idx, touched = zone_pixels(units, transform, shape)
    with np.errstate(invalid="ignore"), __import__("warnings").catch_warnings():
        __import__("warnings").simplefilter("ignore", RuntimeWarning)  # all-nodata zone -> NaN, kept as missing
        means = np.column_stack([np.nanmean(stack[:, ix], axis=1) if len(ix) else np.full(len(keys), np.nan)
                                 for ix in idx])  # (months, zones)
    n = len(units)
    out = pd.concat([units[id_cols]] * len(keys), ignore_index=True)
    out["year"] = np.repeat([y for y, _ in keys], n)
    out["month"] = np.repeat([m for _, m in keys], n)
    out.insert(len(id_cols), "date", [f"{y}-{m:02d}" for y, m in zip(out.year, out.month)])
    out["rainfall_mm"] = means.ravel().round(2)
    out["n_pixels"] = np.tile([len(ix) for ix in idx], len(keys))
    out["used_all_touched"] = np.tile(touched, len(keys))
    return out
