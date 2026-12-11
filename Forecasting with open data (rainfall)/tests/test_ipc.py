"""Checks for mapping FEWS NET IPC areas to departments (rainfall/ipc.py)."""
from pathlib import Path

import pandas as pd
import pytest

from rainfall.ipc import area_phases, department_phases

XW = pd.DataFrame({"fnid": ["A1", "A2", "B1"], "adm2_id": ["a", "a", "b"], "adm2_name": ["A", "A", "B"],
                   "adm1_name": ["R", "R", "R"], "area_km2": [300.0, 100.0, 50.0]})


def truth(rows):
    return pd.DataFrame([{"country_code": "CM", "fnid": f, "fnid_current": f, "geographic_unit_name": f,
                          "target_month": m, "phase": p, "assistance": False, "reporting_date": m + "-01",
                          "link": "same_fnid"} for f, m, p in rows])


def test_department_aggregation():
    d = department_phases(area_phases(truth([("A1", "2022-06", 1), ("A2", "2022-06", 3), ("B1", "2022-06", 2)]),
                                      XW, "CMR")).set_index("adm2_id")
    assert d.loc["a", "ipc_phase_max"] == 3 and d.loc["a", "ipc_crisis"] == 1
    assert d.loc["a", "ipc_phase_mean"] == pytest.approx((300 * 1 + 100 * 3) / 400)
    assert d.loc["a", "ipc_share_p3plus"] == pytest.approx(0.25)
    assert d.loc["a", "ipc_n_areas"] == 2 and d.loc["b", "ipc_crisis"] == 0


def test_unlinked_rows_dropped_and_duplicates_rejected():
    t = truth([("A1", "2022-06", 1)])
    t.loc[len(t)] = t.iloc[0].to_dict() | {"fnid": "OLD", "fnid_current": None}
    assert len(area_phases(t, XW, "CMR")) == 1
    with pytest.raises(ValueError):
        area_phases(truth([("A1", "2022-06", 1), ("A1", "2022-06", 2)]), XW, "CMR")


OUT = Path("data/processed/cmr_adm2_rainfall_features_ipc.csv")


@pytest.mark.skipif(not OUT.exists(), reason="run make_ipc.py first")
def test_real_output():
    j = pd.read_csv(OUT)
    ipc = j.dropna(subset=["ipc_phase_max"])
    assert len(j) == 31900 and len(ipc) == 58 * 15
    assert set(ipc["year_month"].str[5:]) == {"02", "06", "10"}  # FEWS NET rounds only
    assert ipc["ipc_phase_max"].between(1, 5).all()
    xw = pd.read_csv("data/processed/cmr_fewsnet_area_crosswalk.csv")
    assert xw["adm2_id"].nunique() == 58 and xw["spatial_check"].sum() >= 95
