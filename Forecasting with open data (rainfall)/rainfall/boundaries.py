"""Download administrative boundaries from geoBoundaries (works for any ISO3 country code)."""
from pathlib import Path

import geopandas as gpd
import pandas as pd
import requests

API = "https://www.geoboundaries.org/api/current/gbOpen/{iso3}/{level}/"


def get_boundaries(iso3: str, level: str, cache_dir: Path) -> gpd.GeoDataFrame:
    """Return a GeoDataFrame of admin units (e.g. level='ADM2'), cached as GeoJSON."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    path = cache_dir / f"geoBoundaries-{iso3}-{level}.geojson"
    if not path.exists():
        meta = requests.get(API.format(iso3=iso3, level=level), timeout=60).json()
        r = requests.get(meta["gjDownloadURL"], timeout=300)
        r.raise_for_status()
        path.write_bytes(r.content)
    gdf = gpd.read_file(path).to_crs("EPSG:4326")
    return gdf.rename(columns={"shapeName": f"{level.lower()}_name", "shapeID": f"{level.lower()}_id"})


def attach_parent(child: gpd.GeoDataFrame, parent: gpd.GeoDataFrame, parent_level: str) -> gpd.GeoDataFrame:
    """Add the parent unit's name (e.g. ADM1 region) to each child unit: the parent it overlaps most.
    (More robust than a point-in-polygon test when the two layers' borders don't line up exactly.)"""
    col = f"{parent_level.lower()}_name"
    ea = "EPSG:6933"  # equal-area projection so overlap areas are comparable
    c = child.reset_index(drop=True).to_crs(ea)
    c["_cid"] = c.index
    ov = gpd.overlay(c[["_cid", "geometry"]], parent[[col, "geometry"]].to_crs(ea), how="intersection", keep_geom_type=True)
    ov["_a"] = ov.area
    best = ov.sort_values("_a").groupby("_cid")[col].last()
    if (missing := c.index.difference(best.index)).size:  # no overlap at all -> nearest parent
        near = gpd.sjoin_nearest(c.loc[missing, ["_cid", "geometry"]], parent[[col, "geometry"]].to_crs(ea))
        best = pd.concat([best, near.groupby("_cid")[col].first()])
    out = child.reset_index(drop=True)
    out[col] = best.sort_index().values
    return out


def merge_duplicate_units(gdf: gpd.GeoDataFrame, key_cols: list, id_col: str) -> gpd.GeoDataFrame:
    """Some boundary files store one unit as several features (e.g. a coastal department and its
    islands). Dissolve features sharing the same names into a single unit, keeping the first ID."""
    merged = gdf.dissolve(by=key_cols, aggfunc={id_col: "first"}, as_index=False)
    return merged[gdf.columns.intersection(merged.columns)]
