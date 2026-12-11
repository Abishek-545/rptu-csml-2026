"""Data checks for the Task 1 rainfall table. Run: pytest -q"""
import json
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
CLEAN = ROOT / "data/processed/cmr_adm2_chirps_monthly_1981-01_2026-10_clean.csv"
CW = ROOT / "data/processed/cmr_adm2_crosswalk_hfid.csv"


@pytest.fixture(scope="module")
def df():
    return pd.read_csv(CLEAN)


def test_schema(df):
    need = {"iso3", "adm1_name", "adm2_id", "adm2_name", "date", "year", "month", "rainfall_mm",
            "is_missing", "is_outlier", "hfid_admin1", "hfid_admin2"}
    assert need <= set(df.columns)
    assert pd.to_datetime(df["date"], format="%Y-%m", errors="coerce").notna().all()
    assert df["month"].between(1, 12).all()


def test_one_row_per_department_month(df):
    assert not df.duplicated(["adm2_id", "date"]).any()


def test_complete_panel(df):
    n_units, n_months = df["adm2_id"].nunique(), df["date"].nunique()
    assert n_units == 58
    assert len(df) == n_units * n_months
    months = pd.period_range(df["date"].min(), df["date"].max(), freq="M").strftime("%Y-%m")
    assert set(df["date"]) == set(months)  # no month skipped


def test_values_physically_valid(df):
    v = df["rainfall_mm"].dropna()
    assert (v >= 0).all()
    assert v.max() < 2000  # no leftover fill values; wettest Cameroon month on record is far below this


def test_missing_values_are_flagged_not_filled(df):
    assert (df["rainfall_mm"].isna() == df["is_missing"]).all()


def test_each_department_in_one_region(df):
    assert (df.groupby("adm2_id")["adm1_name"].nunique() == 1).all()


def test_crosswalk_to_hfid_is_one_to_one():
    cw = pd.read_csv(CW)
    assert len(cw) == 58
    assert cw["adm2_id"].is_unique and cw["hfid_admin2"].is_unique


def test_raw_lineage_recorded():
    m = json.loads((ROOT / "data/raw/MANIFEST.json").read_text())
    assert m["chirps"]["n_files"] == 550
    if "hfid" in m:
        assert m["hfid"]["md5"] == m["hfid"]["md5_published_on_zenodo"]
