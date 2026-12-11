"""Leakage and correctness checks for rainfall features. Run: pytest -q"""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from rainfall.features import BASELINE, FEATURES, build_features

ROOT = Path(__file__).resolve().parents[1]
CLEAN = ROOT / "data/processed/cmr_adm2_chirps_monthly_1981-01_2026-10_clean.csv"
FEATS = ROOT / "data/processed/cmr_adm2_rainfall_features.csv"


@pytest.fixture(scope="module")
def clean():
    return pd.read_csv(CLEAN)


@pytest.fixture(scope="module")
def feats():
    return pd.read_csv(FEATS)


def test_one_row_per_department_month(feats, clean):
    assert len(feats) == len(clean)
    assert not feats.duplicated(["adm2_id", "year_month"]).any()


def test_lag_and_sums_use_previous_months_only(feats, clean):
    r = clean.pivot(index="date", columns="adm2_id", values="rainfall_mm").sort_index()
    f = feats.set_index(["year_month", "adm2_id"])
    rng = np.random.default_rng(0)
    for _ in range(200):
        i = int(rng.integers(12, len(r)))
        u = r.columns[int(rng.integers(len(r.columns)))]
        t = r.index[i]
        assert f.loc[(t, u), "rain_lag1"] == pytest.approx(r[u].iloc[i - 1], abs=1e-3)
        assert f.loc[(t, u), "rain_sum_3m"] == pytest.approx(r[u].iloc[i - 3:i].sum(), abs=1e-2)
        assert f.loc[(t, u), "rain_sum_12m"] == pytest.approx(r[u].iloc[i - 12:i].sum(), abs=1e-2)


def test_changing_month_t_never_changes_features_at_t_or_before(clean):
    """The core leakage test: corrupt all rainfall from June 2024 on; features up to June 2024 must not move."""
    cut = "2024-06"
    before = build_features(clean)
    tampered = clean.copy()
    tampered.loc[tampered["date"] >= cut, "rainfall_mm"] *= 10
    after = build_features(tampered)
    keep = before["year_month"] <= cut
    pd.testing.assert_frame_equal(before[keep].reset_index(drop=True), after[keep].reset_index(drop=True))
    # sanity: the tampering does reach later months
    assert not before[~keep]["rain_lag1"].equals(after[~keep]["rain_lag1"])


def test_baseline_ends_before_first_hfid_label():
    assert BASELINE[1] < 2020


def test_spi_is_standardised_on_baseline(feats):
    y = feats["year_month"].str[:4].astype(int)
    b = feats[y.between(BASELINE[0] + 1, BASELINE[1])]
    for k in ("spi_3", "spi_6", "spi_12"):
        assert abs(b[k].mean()) < 0.1 and abs(b[k].std() - 1) < 0.1
        assert feats[k].dropna().between(-3, 3).all()


def test_feature_dictionary_complete():
    meta = json.loads((ROOT / "data/processed/rainfall_features.json").read_text())
    assert set(meta["features"]) == set(FEATURES)
