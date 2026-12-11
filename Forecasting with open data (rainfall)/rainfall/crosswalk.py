"""Match our admin units (geoBoundaries names, English) to HFID's units (GADM names, French).

Needed so rainfall features can be joined to the HFID food-security target (FEWS NET phase).
"""
import re
import unicodedata

import pandas as pd


def name_key(s: str) -> str:
    """'Nyong et Kéllé' and 'Nyong-et-Kelle' -> 'nyongetkelle' (no accents, case, spaces, punctuation)."""
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]", "", s)


# Spelling variants that the automatic key cannot match. Checked by hand: same department, same region.
MANUAL = {
    "CMR": {"Kadei": "Kadey", "Kupe-Manenguba": "Koupé Manengouba", "Nyong-et-So": "Nyong et So'o"},
}


def build_crosswalk(ours: pd.DataFrame, hfid: pd.DataFrame, iso3: str) -> pd.DataFrame:
    """ours: columns adm1_name, adm2_id, adm2_name. hfid: the raw HFID table.
    Returns one row per department: adm2_id, adm2_name, adm1_name, hfid_admin1, hfid_admin2, match."""
    h = hfid.loc[hfid["iso3"] == iso3, ["ADMIN1", "ADMIN2"]].dropna().drop_duplicates()
    h["key"] = h["ADMIN2"].map(name_key)
    o = ours[["adm1_name", "adm2_id", "adm2_name"]].drop_duplicates().copy()
    manual = MANUAL.get(iso3, {})
    o["key"] = o["adm2_name"].map(lambda n: name_key(manual.get(n, n)))
    o["match"] = o["adm2_name"].map(lambda n: "manual" if n in manual else "automatic")
    cw = o.merge(h, on="key", how="outer", indicator=True)
    unmatched = cw[cw["_merge"] != "both"]
    if len(unmatched):
        raise ValueError(f"Unmatched units, add them to MANUAL:\n{unmatched[['adm2_name', 'ADMIN2']]}")
    if cw["key"].duplicated().any():
        raise ValueError("A key matches more than one unit")
    cw = cw.rename(columns={"ADMIN1": "hfid_admin1", "ADMIN2": "hfid_admin2"})
    return cw[["adm2_id", "adm2_name", "adm1_name", "hfid_admin1", "hfid_admin2", "match"]].sort_values(
        ["adm1_name", "adm2_name"]).reset_index(drop=True)
