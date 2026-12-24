"""Build reports/zone_data_reference.pdf: reference for the zone-level rainfall + IPC data (10 countries).

    python reports/build_zone_reference_pdf.py
"""
from pathlib import Path

import pandas as pd
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / "zone_data_reference.pdf"
INK, GREY, BLUE, LIGHT = (colors.HexColor(h) for h in ("#191919", "#666666", "#257de0", "#eef4fc"))

ss = getSampleStyleSheet()
H1 = ParagraphStyle("h1", parent=ss["Title"], fontSize=18, leading=22, textColor=INK, spaceAfter=2)
SUB = ParagraphStyle("sub", parent=ss["Normal"], fontSize=9.5, textColor=GREY, alignment=TA_CENTER, spaceAfter=8)
H2 = ParagraphStyle("h2", parent=ss["Heading2"], fontSize=13, leading=16, textColor=BLUE, spaceBefore=9, spaceAfter=3)
H3 = ParagraphStyle("h3", parent=ss["Heading3"], fontSize=10, leading=12, textColor=INK, spaceBefore=5, spaceAfter=2)
P = ParagraphStyle("p", parent=ss["Normal"], fontSize=9.3, leading=12.6, textColor=INK, spaceAfter=3)
B = ParagraphStyle("b", parent=P, leftIndent=11, bulletIndent=2, spaceAfter=1.5)
C = ParagraphStyle("c", parent=P, fontSize=8, leading=10, spaceAfter=0)
CH = ParagraphStyle("ch", parent=C, fontName="Helvetica-Bold", textColor=colors.white)
BOX = ParagraphStyle("box", parent=C, alignment=TA_CENTER, fontSize=8.3, leading=10.5)


def bullets(items):
    return [Paragraph(t, B, bulletText="•") for t in items]


def table(rows, widths, section_rows=()):
    data = [[Paragraph(c, CH) for c in rows[0]]] + [[Paragraph(str(c), C) for c in r] for r in rows[1:]]
    t = Table(data, colWidths=[w * mm for w in widths], repeatRows=1)
    st = [("BACKGROUND", (0, 0), (-1, 0), BLUE), ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT]),
          ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#c8d3e0")), ("VALIGN", (0, 0), (-1, -1), "TOP"),
          ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]
    for r in section_rows:  # a full-width group label row
        st += [("SPAN", (0, r), (-1, r)), ("BACKGROUND", (0, r), (-1, r), colors.HexColor("#d6e5f8"))]
    t.setStyle(TableStyle(st))
    return t



import glob
import json


def boxes(items, widths, main=None, arrow="&#8594;"):
    cells, cw = [], []
    for i, (b, w) in enumerate(zip(items, widths)):
        cells.append(Paragraph(b, BOX)); cw.append(w * mm)
        if i < len(items) - 1:
            a = arrow[i] if isinstance(arrow, list) else arrow
            cells.append(Paragraph(f"<font color='#257de0' size='14'><b>{a}</b></font>", BOX)); cw.append(8 * mm)
    t = Table([cells], colWidths=cw)
    st = [("VALIGN", (0, 0), (-1, -1), "MIDDLE")]
    for i in range(0, len(cells), 2):
        st += [("BOX", (i, 0), (i, 0), 0.8, BLUE), ("BACKGROUND", (i, 0), (i, 0), LIGHT)]
    if main is not None:
        st += [("BOX", (2 * main, 0), (2 * main, 0), 1.8, BLUE)]
    t.setStyle(TableStyle(st))
    return t


# ---- real numbers ---------------------------------------------------------------------------------
Zd = ROOT / "data/processed/zones"
NAMES = {"AF": "Afghanistan", "CM": "Cameroon", "ET": "Ethiopia", "GT": "Guatemala", "HT": "Haiti",
         "KE": "Kenya", "MZ": "Mozambique", "NG": "Nigeria", "SO": "Somalia", "ZW": "Zimbabwe"}
clean = pd.concat([pd.read_csv(f) for f in sorted(glob.glob(str(Zd / "*_zone_chirps_monthly_clean.csv")))])
rep = json.loads((Zd / "zone_quality_report.json").read_text())
isum = json.loads((Zd / "zone_ipc_summary.json").read_text())
areas = pd.read_csv(ROOT / "data/raw/fewsnet_ipc/areas.csv")
truth = pd.read_csv(ROOT / "data/raw/fewsnet_ipc/truth_train.csv")
full = clean[clean.year.isin(clean.groupby("year").month.nunique().loc[lambda s: s == 12].index)]
ann = full.groupby(["country_code", "fnid", "year"]).rainfall_mm.sum().groupby(["country_code", "fnid"]).mean()
zone1 = clean.drop_duplicates("fnid")
N_ROWS, N_OUT, N_TINY = len(clean), int(clean.is_outlier.sum()), int(zone1.used_all_touched.sum())
N_TRUTH = len(truth)
LINK = truth.link.value_counts()
N_IPC = int(truth.fnid_current.notna().sum())
N_CRISIS = sum(round(s["share_crisis"] * s["rows_with_ipc"]) for s in isum.values())

ZF = "SO2016C3190309"
j = pd.read_csv(Zd / "so_zone_rainfall_features_ipc.csv")
r = j[(j.fnid == ZF) & (j.year_month == "2022-10")].iloc[0]
c = clean[(clean.fnid == ZF) & (clean.date == "2022-09")].iloc[0]
tr = truth[(truth.fnid == ZF) & (truth.target_month == "2022-10")].iloc[0]
ar = areas[areas.fnid == ZF].iloc[0]
rain = clean[clean.fnid == ZF].set_index("date").rainfall_mm
n3 = r.rain_sum_3m - r.rain_anom_3m
n6 = r.rain_sum_6m / r.rain_pct_normal_6m * 100
n12 = r.rain_sum_12m / r.rain_pct_normal_12m * 100
v = lambda k, d=2: f"{r[k]:.{d}f}"
EX = "Addun Pastoral, Somalia (fnid SO2016C3190309), October 2022"

s = [Paragraph("Zone-Level Rainfall + IPC Dataset: Reference Guide", H1),
     Paragraph("10 countries, 3,832 FEWS NET zones: how the final dataset is built, every column, every file", SUB)]

# ---- 0. the big picture ---------------------------------------------------------------------------
s += [Paragraph("1. How the final dataset is built (three tables)", H2),
      Paragraph("Two source tables, one join. Both are per <b>FEWS NET zone</b> (<i>fnid</i>), the unit the benchmark "
                "scores, for all <b>10 benchmark countries</b> (instructor feedback).", P),
      boxes([f"<b>A. CHIRPS rainfall</b> (ours)<br/>clean rain + 10 features<br/>per zone per month<br/>{N_ROWS:,} rows",
             f"<b>B. FEWS NET phase</b> (Group 2)<br/>IPC phase per zone<br/>per round<br/>{N_IPC:,} linked rows",
             f"<b>C. Final combined</b><br/>A + B joined on<br/>fnid + year_month<br/>{N_ROWS:,} rows"],
            [52, 52, 52], main=2, arrow=["+", "="]),
      Spacer(1, 5),
      *bullets([
          "<b>A. CHIRPS rainfall (sections 4-5).</b> Satellite rain maps averaged over each zone, cleaned, then turned into "
          "10 features. Steps 1-4: zone borders -> download -> averaging -> cleaning + features.",
          "<b>B. FEWS NET phase (section 6).</b> Group 2's <i>truth_train.csv</i>: the IPC phase FEWS NET gave each zone in "
          f"each round (2011-04 to 2024-10). Of its {N_TRUTH:,} rows, the {N_IPC:,} linked to a current zone are kept.",
          "<b>C. Final combined table (section 7).</b> A with B's phase added in the round months (step 5). One file per "
          "country. IPC columns are empty in months without a round; they are the targets, never inputs. Section 2 shows exactly how A and B are linked; section 8 lists the features and the target for training.",
          "Every rainfall feature in row t uses only months up to t-1, so each IPC round is paired with rain from before it."])]


# ---- 2. linking --------------------------------------------------------------------------------
GT_DIFF = "https://github.com/Michel-Ange-just/rptu-csml-2026/blob/main/data/build_areas.py"
s += [Paragraph("2. How the rainfall is linked to the IPC data", H2),
      Paragraph("The two sources do not share a key by themselves. CHIRPS is a <b>grid of pixels</b> (latitude, longitude); "
                "FEWS NET gives a phase per <b>zone code</b> (fnid). To link them we need the exact <b>border of every zone</b>: "
                "then the pixels inside a border become that zone's rainfall, and the rainfall carries the same fnid as the "
                "phase. Group 2 only shared simplified borders, so the professor pointed us to Group 3A's border script.", P),
      KeepTogether([Paragraph("2a. Group 3A's script: build_areas.py", H3),
      table([
          ["Step", "What build_areas.py does (high level)"],
          ["1. Download", "For each country code in areas.csv, downloads FEWS NET's official boundary package (zip of "
           "shapefiles) from fdw.fews.net/api/ipcpackage/?country_code=XX; packages already on disk are reused"],
          ["2. Read", "Reads every polygon layer in the package, drops point layers, converts to longitude/latitude "
           "(EPSG:4326) and lowercases the fnid column"],
          ["3. One shape per zone", "Puts the layers together and keeps the first shape for each fnid"],
          ["4. Match to the task list", "Joins the shapes onto areas.csv by fnid, reports zones without a shape per "
           "country, keeps the ones with a shape"],
          ["5. Save", "Writes areas.geojson (exact borders, ~100 MB) and a simplified copy (simplify 0.001) for "
           "comparison with Group 2's file"],
      ], [36, 134]),
      Spacer(1, 3),
      Paragraph(f"Source: <link href='{GT_DIFF}' color='#1f3b5c'><u>github.com/Michel-Ange-just/rptu-csml-2026, "
                "data/build_areas.py</u></link>. <b>How we use it:</b> <i>make_zones.py</i> + <i>rainfall/zones.py</i> follow "
                "exactly these five steps (Group 3A credited in the code), and add two things we needed: 149 borders that "
                "cross themselves (148 Ethiopia, 1 Kenya) are repaired without changing their area, and a crop box per "
                "country is saved for CHIRPS. Result: <b>3,832 of 3,832 task zones have an exact border</b> (0 missing).", P)]),
      KeepTogether([Paragraph("2b. The link, step by step (example: Addun Pastoral, Somalia)", H3),
      table([
          ["Step", "Key", "What is linked", "Example"],
          ["1. Task list", "fnid", "areas.csv (Group 2) says which zones exist: 3,832 fnids", ZF],
          ["2. Border", "fnid", "FEWS NET package polygon with the same fnid (Group 3A method, step 1)",
           "polygon from the Somalia package"],
          ["3. Rain per zone", "fnid + month", "CHIRPS pixels whose centre lies inside the polygon are averaged (step 3)",
           f"{c.n_pixels} pixels; Sep 2022 = {c.rainfall_mm:.2f} mm"],
          ["4. Features", "fnid + year_month", "Row t gets features from rain up to t-1 (step 4)",
           f"row 2022-10: spi_12 = {r.spi_12:+.2f}"],
          ["5. Phase", "fnid_current + target_month", "truth_train row whose fnid_current = our fnid and target_month = "
           "our year_month (step 5)", f"2022-10: phase {tr.phase}, \"!\" = {tr.assistance}"],
          ["6. Combined", "fnid + year_month", "One row of Table C holds both", "rain to Sep 2022 + phase of Oct 2022"],
      ], [24, 32, 70, 44])]),
      Spacer(1, 3),
      Paragraph("<b>Old borders (fnid_current).</b> FEWS NET has redrawn zones over the years, so a past label can carry an old "
                "code. Group 2's <i>fnid_current</i> maps each past row to today's zone, and our rainfall is always computed "
                "on <b>today's</b> border:", P),
      *bullets([
          f"<b>same_fnid</b> ({LINK['same_fnid']:,} rows): the code never changed, e.g. Addun SO2016C3190309.",
          f"<b>matched_by_name</b> ({LINK['matched_by_name']:,} rows, Ethiopia only, 2011-04 to 2023-06): an older district "
          "linked by its name, e.g. Bako Tibe <i>ET2010C1040504</i> (April 2011) -> today's <i>ET2023C1040506</i>. 2,838 old "
          "codes map to 1,007 current zones. The old border may differ slightly from today's, so these rows are flagged "
          "in <i>ipc_link</i> and can be dropped.",
          f"<b>not_linked</b> ({LINK['not_linked']:,} rows, all countries except Cameroon): old zones that cannot be matched "
          "to a current one. Left out, because no rainfall exists for a zone that is not in today's list."]),
      Paragraph("<b>Timing of the link.</b> The phase of round T is joined to feature row year_month = T, which holds rain "
                "up to the month before T. So rainfall never comes from the round's own month or later.", P)]

# ---- 1. scope --------------------------------------------------------------------------------------
s += [Paragraph("3. Scope: countries and zones", H2),
      Paragraph("Rain: 1981-01 to 2026-10 (550 months) for every zone. Zone borders: FEWS NET's own boundary files, built "
                "the way Group 3A's <i>build_areas.py</i> does it. Rain maps: CHIRPS v3.0 <b>global</b> (the Africa file misses "
                "Afghanistan, Guatemala and Haiti; for Cameroon both are pixel-for-pixel identical).", P)]
rows = [["Country", "Zones", "Zone type", "Median pixels", "Mean mm / year", "Outliers", "IPC rounds", "IPC rows", "% Phase 3+"]]
for cc in NAMES:
    z = zone1[zone1.country_code == cc]
    ut = areas[areas.country_code == cc].unit_type.value_counts()
    i = isum[cc]
    rows.append([f"{NAMES[cc]} ({cc})", f"{len(z):,}", ", ".join(ut.index.str.replace("fsc_", "")),
                 f"{z.n_pixels.median():.0f}", f"{ann.loc[cc].mean():,.0f}", f"{rep[cc]['outliers_flagged']:,}",
                 f"{i['rounds']} ({i['first_round'][:4]}-{i['last_round'][2:4]})", f"{i['rows_with_ipc']:,}",
                 f"{i['share_crisis']:.0%}"])
rows.append(["<b>Total</b>", f"<b>{len(zone1):,}</b>", "", f"{zone1.n_pixels.median():.0f}", "", f"<b>{N_OUT:,}</b>", "",
             f"<b>{N_IPC:,}</b>", f"{N_CRISIS / N_IPC:.0%}"])
s += [table(rows, [30, 13, 21, 17, 18, 17, 22, 16, 16]),
      Spacer(1, 3),
      Paragraph("<i>admin</i> = district (Ethiopia); <i>admin_lhz</i> = livelihood zone inside a district. Pixel = one CHIRPS "
                f"cell, about 5.5 km; {N_TINY} zones are smaller than one pixel centre and use every pixel they touch. "
                "No zone has a Phase 5 label.", P)]

# ---- A. columns ------------------------------------------------------------------------------------
s += [Paragraph("4. Table A - CHIRPS rainfall: every column", H2),
      Paragraph(f"Two files per country. Example values are real: <b>{EX}</b> (feature row) and September 2022 (clean row), "
                "during the 2020-22 drought.", P),
      table([
          ["Column", "Example value", "Short explanation"],
          ["<b>A1. Clean rainfall</b> - data/processed/zones/{cc}_zone_chirps_monthly_clean.csv (11 columns)", "", ""],
          ["country_code", c.country_code, "Two-letter benchmark country code"],
          ["fnid", c.fnid, "FEWS NET zone ID - the join key to everything from Group 2"],
          ["geographic_unit_name", c.geographic_unit_name, "Zone name from FEWS NET"],
          ["n_pixels", f"{c.n_pixels}", "CHIRPS pixels averaged for this zone (fewer pixels = noisier value)"],
          ["used_all_touched", str(c.used_all_touched), "True if the zone has no pixel centre inside, so every touched pixel is used"],
          ["date", c.date, "Month of the value (YYYY-MM)"],
          ["year, month", f"{c.year}, {c.month}", "Same month as numbers"],
          ["rainfall_mm", f"{c.rainfall_mm:.2f} mm", "Mean CHIRPS rain over the zone in that month - the only measured value"],
          ["is_missing", str(c.is_missing), "True if rainfall_mm is empty (0 cases in all 10 countries)"],
          ["is_outlier", str(c.is_outlier), "Quality flag for extreme values (kept in the data; never a model input)"],
          ["<b>A2. Rainfall features</b> - data/processed/zones/{cc}_zone_rainfall_features.csv (14 columns)", "", ""],
          ["country_code, fnid, geographic_unit_name", "SO, SO2016C3190309, Addun Pastoral", "Same identifiers as A1"],
          ["year_month", r.year_month, "The month t of the row. Its features use rain up to t-1 only"],
          ["rain_lag1", v("rain_lag1") + " mm", "Rain in the previous month (September 2022)"],
          ["rain_sum_3m", v("rain_sum_3m") + " mm", "Total rain over the last 3 months (Jul-Sep)"],
          ["rain_sum_6m", v("rain_sum_6m") + " mm", "Total rain over the last 6 months (Apr-Sep)"],
          ["rain_sum_12m", v("rain_sum_12m") + " mm", "Total rain over the last 12 months"],
          ["rain_anom_3m", f"{r.rain_anom_3m:+.2f} mm", "3-month total minus its normal. Below 0 = drier than usual"],
          ["rain_pct_normal_6m", v("rain_pct_normal_6m", 0) + " %", "6-month total as % of normal (100 = normal). Empty if the normal is under 10 mm"],
          ["rain_pct_normal_12m", v("rain_pct_normal_12m", 0) + " %", "12-month total as % of normal"],
          ["spi_3", f"{r.spi_3:+.2f}", "Drought index over 3 months: 0 normal, below -1 dry, above +1 wet. Positive here only "
           "because Jul-Sep is normally almost dry (dry-season weakness)"],
          ["spi_6", f"{r.spi_6:+.2f}", "Same over 6 months (drier than normal)"],
          ["spi_12", f"{r.spi_12:+.2f}", "Same over 12 months (moderate drought, below -1)"],
      ], [40, 42, 88], section_rows=(1, 12))]

# ---- A. derived ------------------------------------------------------------------------------------
s += [Paragraph("5. Table A - how each new column was made", H2),
      Paragraph("<i>t</i> = the row's month; <i>normal</i> = 1981-2010 mean of the same window for the same zone and calendar "
                "months (ends before the earliest IPC label, Ethiopia 2011-04).", P),
      table([
          ["Old column(s) used", "New column", "Formula / explanation"],
          ["<b>Zone averaging</b> (rainfall/zonal.py, make_zone_rainfall.py)", "", ""],
          ["CHIRPS pixels, zone border", "rainfall_mm", "mean of the pixels whose centre is in the zone (nodata -9999 ignored); "
           "if none, mean of every pixel the zone touches"],
          ["zone border", "n_pixels, used_all_touched", f"count of pixels used; True for the {N_TINY} zones that needed the "
           "touched-pixel rule (153 of them in Ethiopia)"],
          ["<b>Cleaning</b> (rainfall/clean.py, make_zone_features.py)", "", ""],
          ["rainfall_mm", "is_missing", "True if rainfall_mm is empty (0 cases). Gaps are never filled in"],
          ["rainfall_mm", "is_outlier", "True if |robust z| &gt; 5 <b>and</b> more than 50 mm from the median; median and MAD "
           "over all years for the same zone and calendar month; robust z = (x - median) / (1.4826 x MAD). "
           f"{N_OUT:,} cases ({N_OUT / N_ROWS:.1%})"],
          ["<b>Rainfall features</b> (rainfall/features.py, make_zone_features.py)", "", ""],
          ["rainfall_mm", "rain_lag1", f"rain(t-1). Example: rain(Sep 2022) = {rain['2022-09']:.2f}"],
          ["rainfall_mm", "rain_sum_3m", f"rain(t-3) + rain(t-2) + rain(t-1). Example: {rain['2022-07']:.2f} + "
           f"{rain['2022-08']:.2f} + {rain['2022-09']:.2f} = {r.rain_sum_3m:.2f}"],
          ["rainfall_mm", "rain_sum_6m", "sum of rain(t-6) ... rain(t-1)"],
          ["rainfall_mm", "rain_sum_12m", "sum of rain(t-12) ... rain(t-1)"],
          ["rain_sum_3m", "rain_anom_3m", f"rain_sum_3m - normal_3m. Example: {r.rain_sum_3m:.2f} - {n3:.2f} = {r.rain_anom_3m:+.2f} mm"],
          ["rain_sum_6m", "rain_pct_normal_6m", f"100 x rain_sum_6m / normal_6m (empty if normal_6m &lt; 10 mm). "
           f"Example: 100 x {r.rain_sum_6m:.2f} / {n6:.1f} = {r.rain_pct_normal_6m:.0f}%"],
          ["rain_sum_12m", "rain_pct_normal_12m", f"100 x rain_sum_12m / normal_12m. Example: 100 x {r.rain_sum_12m:.2f} / "
           f"{n12:.1f} = {r.rain_pct_normal_12m:.0f}%"],
          ["rain_sum_3m / 6m / 12m", "spi_3 / spi_6 / spi_12", "Standardized Precipitation Index: fit a gamma distribution "
           "to the 1981-2010 totals (per zone and calendar month, allowing zeros), take the probability of this total, "
           "convert it to a standard-normal z-score; capped at +/-3. Check: mean ~0, SD ~1 over 1981-2010 in every country"],
      ], [38, 36, 96], section_rows=(1, 4, 7)),
      Spacer(1, 4),
      Paragraph("Feature overlap (Spearman): spi_6 / rain_pct_normal_6m 0.96, spi_12 / rain_pct_normal_12m 0.97, "
                "spi_3 / rain_anom_3m 0.92. Recommended starting set: <b>spi_3, spi_6, spi_12, rain_sum_6m</b>.", P)]

# ---- B. FEWS NET --------------------------------------------------------------------------------
s += [Paragraph("6. Table B - FEWS NET phase from Group 2: every column", H2),
      Paragraph("Source: github.com/Asim-2000/rptu-csml-2026 (folder Asim/, commit c949fd3), copied unchanged to "
                f"<i>data/raw/fewsnet_ipc/</i>. Example: the real row for <b>{EX}</b>.", P),
      table([
          ["Column", "Example value", "Short explanation"],
          [f"<b>B1. truth_train.csv</b> - IPC phase per zone per round ({N_TRUTH:,} rows, 11 columns)", "", ""],
          ["country_code", tr.country_code, "Country"],
          ["fnid", tr.fnid, "Zone code <b>as it was at the time</b> (borders changed over the years)"],
          ["geographic_unit_name", tr.geographic_unit_name, "Zone name"],
          ["unit_type", tr.unit_type, "fsc_admin_lhz = livelihood zone x district; fsc_admin = district"],
          ["target_month", tr.target_month, "Month the phase applies to (the IPC round). Feb, Jun, Oct in recent years"],
          ["phase", f"{tr.phase}", "Observed IPC phase: 1 Minimal, 2 Stressed, 3 Crisis, 4 Emergency, 5 Famine"],
          ["assistance", str(tr.assistance), "True = the \"!\" on FEWS NET maps: the phase would be at least one worse without aid"],
          ["reporting_date", tr.reporting_date, "Date of the FEWS NET report (always the 1st of target_month here)"],
          ["area_in_test_set", str(tr.area_in_test_set), "True if this fnid is one of today's 3,832 task zones"],
          ["fnid_current", tr.fnid_current, "The <b>current</b> zone this row belongs to; empty if it cannot be linked"],
          ["link", tr.link, f"How fnid_current was set: same_fnid ({LINK['same_fnid']:,} rows), matched_by_name "
           f"(Ethiopia, older district linked by name; {LINK['matched_by_name']:,}), not_linked ({LINK['not_linked']:,})"],
          ["<b>B2. areas.csv</b> - the 3,832 task zones (10 columns)", "", ""],
          ["country_code, fnid, geographic_unit_name, unit_type", f"{ar.country_code}, {ar.fnid}, ...", "As above; one row per task zone"],
          ["ADMIN1, ADMIN2, ADMIN3", f"{ar.ADMIN1}, {ar.ADMIN2}, -", "Region / district / sub-district names the zone lies in"],
          ["LZCODE, LZNAME", f"{ar.LZCODE}, {ar.LZNAME}", "Livelihood-zone code and name"],
          ["has_shape", str(ar.has_shape), "True if Group 2's simplified border file has the zone"],
          ["<b>B3.</b> areas_simplified.geojson", "(map file)", "Simplified zone borders (Group 2). Our exact borders come from FEWS NET instead (step 1)"],
      ], [44, 40, 86], section_rows=(1, 13)),
      Spacer(1, 4),
      Paragraph(f"<b>What we keep:</b> rows with fnid_current filled ({N_IPC:,} = same_fnid + matched_by_name), so every "
                "label belongs to a current task zone. matched_by_name rows (all in Ethiopia) are kept and flagged in "
                "<i>ipc_link</i>, so they can be dropped later. not_linked rows (old borders) are left out. "
                "No zone has two phases in the same round.", P)]

# ---- C. combined -------------------------------------------------------------------------------
s += [KeepTogether([Paragraph("7. Table C - final combined dataset: every column", H2),
      Paragraph("File: <i>data/processed/zones/{cc}_zone_rainfall_features_ipc.csv</i> - one file per country, one row per "
                f"zone per month ({N_ROWS:,} rows, 20 columns). Built by <i>make_zone_ipc.py</i>: Table A2 + unit_type "
                "(from B2) + the IPC columns (from B1), joined on <b>fnid = fnid_current</b> and <b>year_month = "
                f"target_month</b>. IPC columns are filled in {N_IPC:,} rows (round months) and empty otherwise. "
                f"Example: <b>{EX}</b>.", P),
      table([
          ["Column", "Example value", "Short explanation"],
          ["<b>Identifiers</b>", "", ""],
          ["country_code", r.country_code, "Country"],
          ["fnid", r.fnid, "Current FEWS NET zone - the benchmark's area code"],
          ["geographic_unit_name", r.geographic_unit_name, "Zone name"],
          ["unit_type", r.unit_type, "Zone type (from areas.csv)"],
          ["year_month", r.year_month, "Month t of the row"],
          ["<b>Rainfall features (inputs)</b> - from Table A2, rain up to t-1", "", ""],
          ["rain_lag1, rain_sum_3m, rain_sum_6m, rain_sum_12m",
           f"{r.rain_lag1:.2f}, {r.rain_sum_3m:.2f}, {r.rain_sum_6m:.2f}, {r.rain_sum_12m:.2f} mm",
           "Rain last month; totals over the last 3, 6, 12 months"],
          ["rain_anom_3m, rain_pct_normal_6m, rain_pct_normal_12m",
           f"{r.rain_anom_3m:+.2f} mm, {r.rain_pct_normal_6m:.0f}%, {r.rain_pct_normal_12m:.0f}%",
           "Compared with the 1981-2010 normal"],
          ["spi_3, spi_6, spi_12", f"{r.spi_3:+.2f}, {r.spi_6:+.2f}, {r.spi_12:+.2f}", "Drought index over 3, 6, 12 months"],
          ["<b>IPC columns (targets - never inputs)</b> - from Table B1; empty in months without a round", "", ""],
          ["ipc_phase", f"{r.ipc_phase:.0f}", "IPC phase of this zone in this round (= phase). <b>Main target</b>"],
          ["ipc_crisis", f"{r.ipc_crisis:.0f}", "1 if ipc_phase is 3 or more (Crisis or worse), else 0"],
          ["ipc_assistance", str(r.ipc_assistance), "= assistance: the \"!\" flag (aid holding the phase down)"],
          ["ipc_link", r.ipc_link, "= link: same_fnid, or matched_by_name (Ethiopia only)"],
          ["ipc_fnid_original", r.ipc_fnid_original, "= fnid in truth_train: the zone code used at the time of the round"],
      ], [46, 50, 74], section_rows=(1, 7, 11))]),
      Spacer(1, 4),
      Paragraph("The example reads: Addun was in <b>Phase 3 (Crisis) with the \"!\" flag</b> in October 2022, after six months "
                "at 67% and twelve months at 55% of normal rain.", P)]


# ---- 8. training dataset -------------------------------------------------------------------------
cnt = pd.read_csv(Zd / "zone_ipc_phases.csv")
PH = cnt.ipc_phase.value_counts().sort_index()
N_TR = int((cnt.year_month <= "2022-10").sum()); N_VA = int((cnt.year_month > "2022-10").sum())
lead = j[(j.fnid == ZF) & (j.year_month.isin(["2022-06", "2022-09"]))].set_index("year_month")
s += [KeepTogether([Paragraph("8. Training dataset: features and target", H2),
      Paragraph(f"<b>One training example = one zone in one IPC round</b>: the rows of Table C where ipc_phase is filled. "
                f"That gives <b>{N_IPC:,} examples</b> from 3,832 zones in 10 countries, all from rounds 2011-04 to 2024-10, so "
                "all before Group 2's training cutoff (31 Dec 2024).", P),
      table([
          ["Role", "Columns", "Notes"],
          ["<b>Target (y)</b>", "ipc_phase", "Classes 1-5. Seen: phase 1 = {:,}, 2 = {:,}, 3 = {:,}, 4 = {:,}, 5 = 0. The "
           "benchmark wants a probability for each phase (p1-p5), so a multi-class model fits; give phase 5 a small "
           "probability (floor 0.001)".format(PH[1], PH[2], PH[3], PH[4])],
          ["Alternative target", "ipc_crisis", f"1 = Phase 3+ ({N_CRISIS / N_IPC:.0%} of examples); for a simpler yes/no model "
           "and for the benchmark's Phase 3+ Brier score"],
          ["<b>Inputs (X): rainfall</b>", "rain_lag1, rain_sum_3m, rain_sum_6m, rain_sum_12m, rain_anom_3m, "
           "rain_pct_normal_6m, rain_pct_normal_12m, spi_3, spi_6, spi_12", "All 10 are allowed. Recommended start: "
           "spi_3, spi_6, spi_12, rain_sum_6m (the others overlap 0.92-0.97)"],
          ["<b>Inputs (X): context</b>", "country_code, unit_type", "Categories. The EDA shows the rain effect differs by "
           "country, so the model must know the country"],
          ["Keys (not inputs)", "fnid, geographic_unit_name, year_month", "For joining, grouping and splitting by time"],
          ["<b>Never inputs</b>", "ipc_assistance, ipc_crisis (when ipc_phase is the target), ipc_link, ipc_fnid_original, "
           "is_outlier", "Same-round IPC information or quality flags. ipc_link is used only to filter rows"],
      ], [32, 64, 74]),
      Spacer(1, 4),
      Paragraph("<b>Forecasting ahead (the benchmark asks for 1-4 months).</b> Table C already pairs each round with rain up to "
                "the month before it. For a forecast made L months earlier, take the features from the row "
                "<b>year_month = forecast_date[:7]</b> of the same zone; every month has features, so no new file is needed. "
                f"Example, target Addun October 2022 (phase {tr.phase}): lead 1 uses row 2022-09 (rain to August, spi_12 "
                f"{lead.loc['2022-09', 'spi_12']:+.2f}); lead 4 uses row 2022-06 (rain to May, spi_12 "
                f"{lead.loc['2022-06', 'spi_12']:+.2f}).", P),
      Paragraph(f"<b>Suggested split by time</b> (never random, zones repeat every round): train on rounds up to 2022-10 "
                f"({N_TR:,} examples), validate on the 6 rounds 2023-02 to 2024-10 ({N_VA:,}), then refit on all "
                f"{N_IPC:,} before forecasting. Optionally drop ipc_link = matched_by_name and compare.", P),
      Paragraph("<b>Not in this dataset:</b> the zone's own past phases (the strongest predictor in Group 2's persistence "
                "baseline). They can be added in the modelling stage from Table B, using only rounds before the forecast date.", P)])]

# ---- findings ------------------------------------------------------------------------------------
s += [KeepTogether([Paragraph("9. What the checks and EDA found (notebook 3)", H2), table([
    ["Topic", "Finding"],
    ["Completeness (A)", f"3,832 zones x 550 months = {N_ROWS:,} rows; 0 missing, 0 duplicates, 0 negative values"],
    ["Outliers (A)", f"{N_OUT:,} flagged ({N_OUT / N_ROWS:.1%}), kept. Some are real events (Guatemala hurricanes Nov 2020); "
     "some are early-record CHIRPS errors (Ethiopia 1981-83, inside the baseline years only)"],
    ["Rain amounts (A)", "About 6x between countries: ~340-380 mm/year (Afghanistan, Somalia) to ~2,000 mm (Cameroon, "
     "Guatemala); 47-48% of zone-months near-dry (&lt; 10 mm) in Somalia and Afghanistan"],
    ["Seasons (A)", "Four calendars: Jun-Sep (NG, CM, ET, GT, HT), Nov-Mar (ZW, MZ), two seasons Mar-May + Oct-Dec (KE, SO), "
     "Dec-Apr (AF). Features compare each window only with the same calendar months"],
    ["Join (C)", f"All {N_IPC:,} kept IPC rows found their feature row; none has a missing rain_lag1; no zone has two phases in one round"],
    ["Phases (B)", f"{N_CRISIS / N_IPC:.0%} of zone-rounds in Phase 3+, from 11% (Mozambique) to 55% (Haiti); "
     "Phase 4 is rare and Phase 5 never appears"],
    ["Rain vs phase", "Rounds to 2022-10 only. Drier = worse phase in Somalia, Kenya, Ethiopia (Somalia: ~12% in Phase 3+ "
     "after very wet periods, ~63% after very dry ones). Reversed in Zimbabwe, Guatemala, Haiti; near 0 elsewhere. "
     "The rainfall effect differs by country"],
], [30, 140])])]

# ---- files ---------------------------------------------------------------------------------------
s += [KeepTogether([Paragraph("10. Data files", H2), table([
    ["File / folder", "Table", "What it is"],
    ["data/raw/fewsnet_packages/{CC}.zip", "-", "FEWS NET boundary packages, one per country (not in git; make_zones.py)"],
    ["data/raw/chirps_global/{CC}/chirps_YYYY_MM.tif", "A raw", "5,500 CHIRPS v3.0 global maps (550 months x 10 countries), "
     "cropped per country, 741 MB"],
    ["data/raw/chirps_global/boxes.json", "A raw", "Crop box per country (keeps every month on the same grid)"],
    ["data/raw/fewsnet_ipc/truth_train.csv, areas.csv, areas_simplified.geojson, SOURCE.txt", "B raw",
     "Group 2's files, unchanged (B1, B2, B3) and where they came from"],
    ["data/processed/zones/zones.geojson", "-", "Exact border of every zone, 118 MB (not in git; make_zones.py)"],
    ["data/processed/zones/zones_simplified.geojson", "-", "Simplified borders for maps (21 MB)"],
    ["data/processed/zones/zones_coverage.csv, country_boxes.json", "-", "Zones with a shape per country (all 3,832); box per country"],
    ["data/preprocessed/zones/{cc}_zone_chirps_monthly_1981-01_2026-10.csv", "A", "Rain per zone per month, straight from the maps"],
    ["data/preprocessed/zones/zone_rainfall_summary.csv", "A", "Checks per country after averaging"],
    ["data/processed/zones/{cc}_zone_chirps_monthly_clean.csv", "A1", "<b>Clean rainfall table</b>"],
    ["data/processed/zones/{cc}_zone_rainfall_features.csv", "A2", "<b>10 rainfall features per zone-month</b>"],
    ["data/processed/zones/zone_quality_report.json, zone_rainfall_features.json", "A", "What cleaning found; feature dictionary"],
    ["data/processed/zones/zone_ipc_phases.csv", "B", f"Kept IPC rows in our column names ({N_IPC:,} rows)"],
    ["data/processed/zones/{cc}_zone_rainfall_features_ipc.csv", "C", "<b>Final combined dataset</b>: features + IPC"],
    ["data/processed/zones/zone_ipc_summary.json", "C", "Rows, rounds and phase counts per country"],
    ["reports/figures/zones/z01-z10_*.png", "-", "The 10 zone EDA / feature figures"],
    ["reports/zone_data_reference.pdf", "-", "This guide"],
], [80, 14, 76])])]

s += [KeepTogether([Paragraph("11. Code files (run in this order)", H2), table([
    ["File", "What it does"],
    ["1. make_zones.py", "Download FEWS NET boundary packages, build exact borders for all 3,832 task zones"],
    ["2. download_chirps_global.py", "Download each CHIRPS global month once, crop it to all 10 countries (resumable, ~30 min)"],
    ["3. make_zone_rainfall.py", "Average the pixels inside each zone, one CSV per country"],
    ["4. make_zone_features.py", "Clean the zone rainfall and build the 10 features (Table A)"],
    ["5. make_zone_ipc.py", "Keep the linked FEWS NET rows (Table B) and join them to the features (Table C)"],
    ["rainfall/zones.py", "Fetch and read FEWS NET packages, repair broken borders, country crop boxes"],
    ["rainfall/chirps.py", "Download and crop CHIRPS (retries); fetch_month_multi crops one file to many boxes"],
    ["rainfall/zonal.py", "build_table_fast: pixel sets found once per zone, all months averaged at once"],
    ["rainfall/clean.py, rainfall/features.py", "Same cleaning and features as for departments; take any unit column (fnid)"],
    ["rainfall/ipc.py", "zone_phases: truth_train -> one IPC row per current zone and round"],
    ["rainfall/zone_plots.py", "Figure functions used in notebook 3"],
    ["notebooks/03_zone_eda_and_features.ipynb", "Notebook 3: data checks, 10 plots, the features and their link to IPC"],
    ["tests/test_zones.py", "9 automatic checks: borders, crops, averaging, complete panel, no leakage, the IPC join "
     "(26 tests in total, pytest -q)"],
    ["reports/build_zone_reference_pdf.py", "Rebuild this guide"],
], [70, 100])])]

s += [Paragraph("Rules to remember", H2), *bullets([
    "Features use only past months (t-1 and earlier); normals and SPI come from 1981-2010, before any IPC label.",
    "IPC columns are targets: never use them as inputs for the same round. To forecast a later round, pair the features "
    "at the forecast month with the phase of that later round.",
    "Benchmark join: <b>fnid</b> and <b>year_month = forecast_date[:7]</b> (the row for 2025-07 holds rain up to June 2025, "
    "matching Group 2's rule: only data from before forecast_date).",
    "Train only on data up to 31 Dec 2024 (Group 2 rule 1). is_outlier is a quality flag, never a model input.",
    "The Cameroon department files (cmr_adm2_*) are unchanged and described in data_reference.pdf."])]


def footer(c, d):
    c.saveState(); c.setFont("Helvetica", 7.5); c.setFillColor(GREY)
    c.drawRightString(A4[0] - 18 * mm, 10 * mm, f"Page {d.page}"); c.restoreState()


SimpleDocTemplate(str(OUT), pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm, topMargin=15 * mm,
                  bottomMargin=15 * mm, title="Zone-level rainfall + IPC dataset reference").build(
    s, onFirstPage=footer, onLaterPages=footer)
print("wrote", OUT)
