"""FEWS NET zone (fnid) boundaries for the benchmark task areas.

Same approach as Group 3A's data/build_areas.py
(github.com/Michel-Ange-just/rptu-csml-2026): download each country's FEWS NET
IPC boundary package, keep polygon layers, take the first shape per fnid and
keep only the fnids listed in the benchmark's areas.csv.
"""
import time
import zipfile
from pathlib import Path

import geopandas as gpd
import pandas as pd
import requests
import shapely.ops

PKG_URL = "https://fdw.fews.net/api/ipcpackage/?country_code={cc}"


def fetch_package(cc: str, pkg_dir: Path) -> Path | None:
    """Download (once) and unzip one country's boundary package. None if FEWS has none."""
    pkg_dir.mkdir(parents=True, exist_ok=True)
    zpath, folder = pkg_dir / f"{cc}.zip", pkg_dir / cc
    if not zpath.exists():
        for attempt in range(5):  # the FEWS NET server sometimes drops the connection mid-download
            try:
                r = requests.get(PKG_URL.format(cc=cc), timeout=600)
                r.raise_for_status()
                break
            except requests.RequestException:
                if attempt == 4:
                    raise
                time.sleep(10 * 2**attempt)
        if len(r.content) < 100:  # empty response = no package for this country
            return None
        part = zpath.with_suffix(".part")
        part.write_bytes(r.content)
        part.rename(zpath)
    if not folder.exists():
        with zipfile.ZipFile(zpath) as z:
            z.extractall(folder)
    return folder


def read_package(folder: Path) -> gpd.GeoDataFrame:
    """All polygon layers of one package, EPSG:4326, one row per fnid (first shape wins)."""
    layers = []
    for shp in sorted(folder.rglob("*.shp")):
        g = gpd.read_file(shp)
        g = g[g.geom_type.isin(["Polygon", "MultiPolygon"])]
        if g.empty:
            continue
        g = g.rename(columns={c: c.lower() for c in g.columns if c != "geometry"})
        if "fnid" not in g:
            continue
        layers.append(g.to_crs(4326)[["fnid", "geometry"]])
    if not layers:
        return gpd.GeoDataFrame(columns=["fnid", "geometry"], geometry="geometry", crs=4326)
    return pd.concat(layers, ignore_index=True).drop_duplicates("fnid")


def build_zones(areas: pd.DataFrame, pkg_dir: Path) -> tuple[gpd.GeoDataFrame, pd.DataFrame]:
    """Exact shapes for every task area. Returns (zones, per-country coverage report)."""
    shapes, report = [], []
    for cc, grp in areas.groupby("country_code"):
        folder = fetch_package(cc, pkg_dir)
        g = read_package(folder) if folder else gpd.GeoDataFrame(columns=["fnid", "geometry"], geometry="geometry", crs=4326)
        g = g[g.fnid.isin(grp.fnid)]
        shapes.append(g)
        report.append({"country_code": cc, "task_areas": len(grp), "with_shape": len(g),
                       "missing": len(grp) - len(g)})
    shp = pd.concat(shapes, ignore_index=True)
    keep = [c for c in ["country_code", "fnid", "geographic_unit_name", "unit_type", "ADMIN1", "ADMIN2"] if c in areas]
    zones = gpd.GeoDataFrame(areas[keep].merge(shp, on="fnid", how="inner"), geometry="geometry", crs=4326)
    zones["geometry"] = fix_geometry(zones.geometry)
    return zones, pd.DataFrame(report)


def fix_geometry(geoms: gpd.GeoSeries) -> gpd.GeoSeries:
    """Repair self-crossing borders (common in FEWS NET Ethiopia files); keep only polygon parts."""
    bad = ~geoms.is_valid
    fixed = geoms.copy()
    fixed[bad] = geoms[bad].make_valid().apply(
        lambda g: g if g.geom_type in ("Polygon", "MultiPolygon")
        else shapely.ops.unary_union([p for p in getattr(g, "geoms", []) if p.geom_type in ("Polygon", "MultiPolygon")]))
    return fixed


def country_boxes(zones: gpd.GeoDataFrame, pad: float = 0.25) -> dict[str, tuple]:
    """Bounding box (minx, miny, maxx, maxy) per country, padded, for cropping CHIRPS."""
    out = {}
    for cc, g in zones.groupby("country_code"):
        x0, y0, x1, y1 = g.total_bounds
        out[cc] = (x0 - pad, y0 - pad, x1 + pad, y1 + pad)
    return out
