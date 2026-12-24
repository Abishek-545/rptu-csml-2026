"""Map FEWS NET IPC phases (Group 2's benchmark task set) onto our Admin 2 departments.

FEWS NET classifies *areas* (fnid): a livelihood zone inside a department. A department can hold
several areas with different phases, so we keep both levels:

* area level      - one row per fnid x round, plus the department it belongs to (lossless)
* department level - one row per department x round, aggregated:
    ipc_phase_max       worst phase of any area in the department (the usual "is anyone in crisis" view)
    ipc_phase_mean      area-weighted mean phase
    ipc_share_p3plus    share of the department's FEWS NET area that is Phase 3 or worse
    ipc_crisis          1 if ipc_phase_max >= 3 else 0
    ipc_assistance      True if any area carries the "!" (phase held down by aid)
    ipc_n_areas         number of areas classified that round

Areas are linked by department name (ADMIN2) with the same name rules as the HFID crosswalk, and the
link is checked spatially: each area's interior point must fall inside the matched department polygon.
"""
import geopandas as gpd
import pandas as pd

from rainfall.crosswalk import MANUAL, name_key

EQUAL_AREA = "EPSG:6933"
FEWS_CODE = {"CMR": "CM"}  # ISO3 -> FEWS NET 2-letter code; extend for other countries


def area_crosswalk(areas: pd.DataFrame, shapes: gpd.GeoDataFrame, ours: gpd.GeoDataFrame,
                   iso3: str) -> pd.DataFrame:
    """areas: Group 2 areas.csv. shapes: areas geojson (fnid polygons). ours: our ADM2 GeoDataFrame
    with adm2_id, adm2_name, adm1_name. Returns one row per fnid with its adm2_id and area weight."""
    cc = FEWS_CODE[iso3]
    a = areas.loc[areas["country_code"] == cc,
                  ["fnid", "geographic_unit_name", "ADMIN1", "ADMIN2", "LZCODE", "LZNAME"]].copy()
    manual = MANUAL.get(iso3, {})
    lookup = {name_key(n): i for n, i in zip(ours["adm2_name"], ours["adm2_id"])}
    lookup.update({name_key(manual[n]): i for n, i in zip(ours["adm2_name"], ours["adm2_id"]) if n in manual})
    a["adm2_id"] = a["ADMIN2"].map(lambda n: lookup.get(name_key(n)))
    if a["adm2_id"].isna().any():
        raise ValueError(f"Unmatched FEWS NET departments, add to MANUAL:\n{a[a.adm2_id.isna()][['ADMIN1', 'ADMIN2']]}")

    # spatial check + area weights: how much of each FEWS NET area lies inside the department it names
    s = shapes.loc[shapes["fnid"].isin(a["fnid"]), ["fnid", "geometry"]].to_crs(EQUAL_AREA)
    s["area_km2"] = s.area / 1e6
    ov = gpd.overlay(s, ours[["adm2_id", "geometry"]].to_crs(EQUAL_AREA), how="intersection", keep_geom_type=True)
    ov["share"] = ov.area / 1e6 / ov["area_km2"]
    best = ov.sort_values("share").drop_duplicates("fnid", keep="last").set_index("fnid")["adm2_id"]
    a = a.merge(s[["fnid", "area_km2"]], on="fnid", how="left")
    named = ov.set_index(["fnid", "adm2_id"])["share"]
    a["overlap_share"] = [round(named.get((f, i), 0.0), 3) for f, i in zip(a["fnid"], a["adm2_id"])]
    a["spatial_check"] = a["fnid"].map(best) == a["adm2_id"]  # False = boundaries disagree; name is kept
    a = a.merge(ours[["adm2_id", "adm2_name", "adm1_name"]], on="adm2_id", how="left")
    return a.sort_values(["adm1_name", "adm2_name", "fnid"]).reset_index(drop=True)


def area_phases(truth: pd.DataFrame, xwalk: pd.DataFrame, iso3: str) -> pd.DataFrame:
    """Area-level phases for current task areas (fnid_current filled), with department attached."""
    t = truth[(truth["country_code"] == FEWS_CODE[iso3]) & truth["fnid_current"].notna()].copy()
    t = t.drop(columns="fnid").rename(columns={"fnid_current": "fnid"})
    if t.duplicated(["fnid", "target_month"]).any():
        raise ValueError("More than one phase for the same area and round")
    t = t.merge(xwalk[["fnid", "adm2_id", "adm2_name", "adm1_name", "area_km2"]], on="fnid", how="left")
    if t["adm2_id"].isna().any():
        raise ValueError("Phase rows for areas not in the crosswalk")
    return t[["adm1_name", "adm2_id", "adm2_name", "fnid", "geographic_unit_name", "area_km2",
              "target_month", "phase", "assistance", "reporting_date", "link"]]


def department_phases(area: pd.DataFrame) -> pd.DataFrame:
    """Aggregate area phases to one row per department x round."""
    a = area.assign(w=area["area_km2"], wp=area["area_km2"] * area["phase"],
                    w3=area["area_km2"] * (area["phase"] >= 3))
    g = a.groupby(["adm2_id", "target_month"])
    d = pd.DataFrame({
        "ipc_phase_max": g["phase"].max(),
        "ipc_phase_mean": g["wp"].sum() / g["w"].sum(),
        "ipc_share_p3plus": g["w3"].sum() / g["w"].sum(),
        "ipc_assistance": g["assistance"].any(),
        "ipc_n_areas": g.size(),
    }).reset_index()
    d["ipc_crisis"] = (d["ipc_phase_max"] >= 3).astype(int)
    d[["ipc_phase_mean", "ipc_share_p3plus"]] = d[["ipc_phase_mean", "ipc_share_p3plus"]].round(3)
    return d.rename(columns={"target_month": "year_month"})


IPC_COLS = ["ipc_phase", "ipc_crisis", "ipc_assistance", "ipc_link", "ipc_fnid_original"]


def zone_phases(truth: pd.DataFrame) -> pd.DataFrame:
    """Group 2's truth_train.csv -> one row per CURRENT task zone (fnid) and IPC round (year_month).

    Keeps only rows linked to a current zone (fnid_current filled): 'same_fnid' (same code) or
    'matched_by_name' (older Ethiopian district linked by its name; kept, flagged in ipc_link).
    'not_linked' rows (old borders that cannot be matched to today's zones) are left out."""
    t = truth[truth.fnid_current.notna()]
    out = pd.DataFrame({
        "fnid": t.fnid_current, "year_month": t.target_month,
        "ipc_phase": t.phase.astype(int), "ipc_crisis": (t.phase >= 3).astype(int),
        "ipc_assistance": t.assistance.astype(bool), "ipc_link": t.link, "ipc_fnid_original": t.fnid,
    })
    if out.duplicated(["fnid", "year_month"]).any():
        raise ValueError("more than one IPC phase for the same zone and round")
    return out.sort_values(["fnid", "year_month"]).reset_index(drop=True)
