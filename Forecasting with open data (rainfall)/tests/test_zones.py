"""Checks for the zone-level step 1 (FEWS NET shapes) and step 2 (CHIRPS crops). Run: pytest -q"""
import json
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import pytest
import rasterio
from rasterio.transform import from_origin
from shapely.geometry import box

from rainfall.chirps import NODATA, _crop_to
from rainfall.zones import country_boxes

ROOT = Path(__file__).resolve().parents[1]
ZONES = ROOT / "data/processed/zones/zones.geojson"
CROPS = ROOT / "data/raw/chirps_global"


def test_country_boxes_padding():
    g = gpd.GeoDataFrame({"country_code": ["A", "A", "B"]},
                         geometry=[box(0, 0, 1, 1), box(2, 2, 3, 3), box(10, 10, 11, 11)], crs=4326)
    b = country_boxes(g, pad=0.5)
    assert b["A"] == (-0.5, -0.5, 3.5, 3.5) and b["B"] == (9.5, 9.5, 11.5, 11.5)


def test_crop_keeps_values_and_nodata(tmp_path):
    arr = np.arange(100, dtype="float32").reshape(10, 10)
    src_path = tmp_path / "src.tif"
    with rasterio.open(src_path, "w", driver="GTiff", height=10, width=10, count=1, dtype="float32",
                       crs="EPSG:4326", transform=from_origin(0, 10, 1, 1)) as dst:
        dst.write(arr, 1)
    with rasterio.open(src_path) as src:
        _crop_to(src, (2, 2, 5, 5), tmp_path / "out.tif", buffer=0)
    with rasterio.open(tmp_path / "out.tif") as out:
        assert out.nodata == NODATA and out.shape == (3, 3)
        assert (out.read(1) == arr[5:8, 2:5]).all()  # rows 5-7 = y 5..2


@pytest.mark.skipif(not ZONES.exists(), reason="run make_zones.py first")
def test_zones_one_shape_per_task_area():
    z = gpd.read_file(ZONES)
    areas = pd.read_csv(ROOT / "data/raw/fewsnet_ipc/areas.csv")
    assert not z.fnid.duplicated().any()
    assert set(z.fnid) <= set(areas.fnid)
    assert z.geometry.is_valid.mean() > 0.99 and not z.geometry.is_empty.any()
    assert (z.fnid.str[:2] == z.country_code).all()


@pytest.mark.skipif(not (CROPS / "boxes.json").exists(), reason="run download_chirps_global.py first")
def test_crops_cover_their_box():
    boxes = json.loads((CROPS / "boxes.json").read_text())
    for cc, (x0, y0, x1, y1) in boxes.items():
        f = sorted((CROPS / cc).glob("chirps_*.tif"))[0]
        with rasterio.open(f) as r:
            b = r.bounds
            assert b.left <= x0 and b.bottom <= y0 and b.right >= x1 and b.top >= y1
            v = r.read(1)
            assert (v[v != NODATA] >= 0).all()


ZR = ROOT / "data/preprocessed/zones"


@pytest.mark.skipif(not (ZR / "zone_rainfall_summary.csv").exists(), reason="run make_zone_rainfall.py first")
def test_zone_rainfall_complete_panel():
    areas = pd.read_csv(ROOT / "data/raw/fewsnet_ipc/areas.csv")
    seen = set()
    for f in sorted(ZR.glob("*_zone_chirps_monthly_*.csv")):
        t = pd.read_csv(f)
        assert not t.duplicated(["fnid", "date"]).any()
        assert len(t) == t.fnid.nunique() * t.date.nunique()          # every zone x every month
        assert t.rainfall_mm.notna().all() and (t.rainfall_mm >= 0).all()
        assert (t.n_pixels >= 1).all()
        seen |= set(t.fnid)
    assert seen == set(areas.fnid)                                     # all 3,832 benchmark zones


def test_fast_zonal_matches_rasterstats(tmp_path):
    from rainfall.zonal import build_table_fast, zonal_mean
    rng = np.random.default_rng(0)
    paths = {}
    for m in (1, 2):
        p = tmp_path / f"r{m}.tif"
        arr = rng.gamma(2, 50, (20, 20)).astype("float32"); arr[0, :] = NODATA
        with rasterio.open(p, "w", driver="GTiff", height=20, width=20, count=1, dtype="float32",
                           crs="EPSG:4326", transform=from_origin(0, 1, 0.05, 0.05)) as dst:
            dst.write(arr, 1)
        paths[(2000, m)] = p
    units = gpd.GeoDataFrame({"fnid": ["a", "b", "tiny"]},
                             geometry=[box(0, 0, 0.5, 1), box(0.5, 0.3, 1, 0.8), box(0.71, 0.71, 0.72, 0.72)], crs=4326)
    fast = build_table_fast(paths, units, ["fnid"])
    ref = np.concatenate([zonal_mean(paths[k], units) for k in sorted(paths)]).round(2)
    assert np.allclose(fast.rainfall_mm, ref, atol=0.011)
    assert fast.loc[fast.fnid == "tiny", "used_all_touched"].all()


ZF = ROOT / "data/processed/zones"


@pytest.mark.skipif(not (ZF / "cm_zone_rainfall_features.csv").exists(), reason="run make_zone_features.py first")
def test_zone_features_use_only_past_rain():
    """Feature row for month t must equal rainfall of t-1 (rain_lag1) and the sum of t-3..t-1."""
    c = pd.read_csv(ZF / "cm_zone_chirps_monthly_clean.csv")
    f = pd.read_csv(ZF / "cm_zone_rainfall_features.csv")
    assert not f.duplicated(["fnid", "year_month"]).any()
    assert len(f) == len(c)
    z = c.fnid.iloc[0]
    r = c[c.fnid == z].set_index("date").rainfall_mm
    ff = f[f.fnid == z].set_index("year_month")
    assert ff.loc["2015-07", "rain_lag1"] == pytest.approx(r["2015-06"], abs=0.01)
    assert ff.loc["2015-07", "rain_sum_3m"] == pytest.approx(r[["2015-04", "2015-05", "2015-06"]].sum(), abs=0.05)
    assert np.isnan(ff.loc["1981-01", "rain_lag1"])  # nothing before the first month


@pytest.mark.skipif(not (ZF / "zone_quality_report.json").exists(), reason="run make_zone_features.py first")
def test_zone_features_cover_all_countries():
    rep = json.loads((ZF / "zone_quality_report.json").read_text())
    assert sorted(rep) == ["AF", "CM", "ET", "GT", "HT", "KE", "MZ", "NG", "SO", "ZW"]
    assert sum(r["units"] for r in rep.values()) == 3832
    assert all(r["missing_values"] == 0 for r in rep.values())


@pytest.mark.skipif(not (ZF / "zone_ipc_summary.json").exists(), reason="run make_zone_ipc.py first")
def test_combined_table_keeps_every_ipc_label():
    truth = pd.read_csv(ROOT / "data/raw/fewsnet_ipc/truth_train.csv")
    linked = truth[truth.fnid_current.notna()]
    j = pd.read_csv(ZF / "cm_zone_rainfall_features_ipc.csv")
    f = pd.read_csv(ZF / "cm_zone_rainfall_features.csv")
    assert len(j) == len(f) and not j.duplicated(["fnid", "year_month"]).any()
    lab = j[j.ipc_phase.notna()]
    cm = linked[linked.country_code == "CM"]
    assert len(lab) == len(cm)
    m = lab.merge(cm, left_on=["fnid", "year_month"], right_on=["fnid_current", "target_month"])
    assert (m.ipc_phase == m.phase).all() and (m.ipc_crisis == (m.phase >= 3)).all()
    assert lab.rain_lag1.notna().all()
    rep = json.loads((ZF / "zone_ipc_summary.json").read_text())
    assert sum(r["rows_with_ipc"] for r in rep.values()) == len(linked)
