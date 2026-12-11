"""Build reports/data_reference.pdf: one short reference for the whole team.

    python reports/build_reference_pdf.py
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
OUT = ROOT / "reports" / "data_reference.pdf"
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


def hierarchy():
    boxes = ["<b>Cameroon</b><br/>1 country (CMR)",
             "<b>Admin 1</b><br/>10 regions",
             "<b>Admin 2</b><br/>58 departments<br/><font color='#257de0'>main level</font>",
             "<b>FEWS NET zones</b><br/>96 livelihood-zone areas<br/>(1-4 per department)"]
    cells = []
    for i, b in enumerate(boxes):
        cells.append(Paragraph(b, BOX))
        if i < 3:
            cells.append(Paragraph("<font color='#257de0' size='13'>&#8594;</font>", BOX))
    t = Table([cells], colWidths=[33 * mm, 7 * mm, 33 * mm, 7 * mm, 38 * mm, 7 * mm, 42 * mm])
    st = [("VALIGN", (0, 0), (-1, -1), "MIDDLE")]
    for i in (0, 2, 4, 6):
        st += [("BOX", (i, 0), (i, 0), 0.8, BLUE), ("BACKGROUND", (i, 0), (i, 0), LIGHT)]
    st += [("BOX", (4, 0), (4, 0), 1.6, BLUE)]
    t.setStyle(TableStyle(st))
    return t


# ---- the example row (real values) -------------------------------------------------------------
j = pd.read_csv(ROOT / "data/processed/cmr_adm2_rainfall_features_ipc.csv")
r = j[(j.adm2_name == "Mayo-Sava") & (j.year_month == "2022-06")].iloc[0]
n = lambda k, d=2: f"{r[k]:.{d}f}"

s = [Paragraph("Cameroon Rainfall + IPC Dataset: Reference Guide", H1),
     Paragraph("Features, derived columns, geography and files - one place to look things up", SUB)]

# ---- 1. scope and hierarchy ---------------------------------------------------------------------
s += [Paragraph("1. Scope and geography", H2),
      Paragraph("Everything in our final modelling dataset is <b>for Cameroon only</b>: monthly rainfall per "
                "department, 1981-01 to 2026-10, plus the food-security phase (IPC) for 15 rounds, 2020-02 to 2024-10.",
                P),
      hierarchy(), Spacer(1, 5),
      *bullets([
          "<b>Admin 1 - 10 regions:</b> the big regions (e.g. Far North, North-West). Each contains several "
          "departments. Used mainly for plots and regional analysis (column <i>adm1_name</i>).",
          "<b>Admin 2 - 58 departments:</b> our main level. All rainfall data, engineered features and the final "
          "modelling table live here (columns <i>adm2_id</i>, <i>adm2_name</i>).",
          "<b>FEWS NET zones - 96 areas:</b> smaller livelihood-zone slices inside the 58 departments, 1 to 4 per "
          "department. FEWS NET gives its IPC phase per zone; we combine the zones back up to Admin 2."]),
      Paragraph("<b>Where the IPC data comes from.</b> FEWS NET covers many countries, and Group 2's benchmark "
                "repository (github.com/Asim-2000/rptu-csml-2026) includes 10 countries in total. When "
                "<i>make_ipc.py</i> runs, it keeps only Cameroon's rows (country code CM): Cameroon's 96 zones, "
                "mapped to Cameroon's 58 departments in <i>cmr_adm2_rainfall_features_ipc.csv</i>. "
                "No other country's data is in our tables.", P)]

# ---- 2. column table (3 columns) ----------------------------------------------------------------
s += [Paragraph("2. Every column of the final table", H2),
      Paragraph("File: <i>data/processed/cmr_adm2_rainfall_features_ipc.csv</i> - one row per department per month "
                "(31,900 rows). Example values are a real row: <b>Mayo-Sava (Far North), June 2022</b>. "
                "Rule: every rainfall feature for month t uses only months up to t-1. \"Normal\" = the 1981-2010 "
                "average for the same calendar months.", P),
      table([
          ["Feature name", "Example value", "Short explanation"],
          ["<b>Identifiers</b>", "", ""],
          ["iso3", r.iso3, "Country code (always CMR)"],
          ["adm1_name", r.adm1_name, "Region (Admin 1)"],
          ["adm2_id", r.adm2_id, "Unique department ID from geoBoundaries - use this to join tables"],
          ["adm2_name", r.adm2_name, "Department name (Admin 2)"],
          ["hfid_admin1", r.hfid_admin1, "Region name as spelled in HFID (French)"],
          ["hfid_admin2", r.hfid_admin2, "Department name as spelled in HFID - join key to HFID"],
          ["year_month", r.year_month, "The month t of the row (forecast month)"],
          ["<b>Rainfall features (inputs)</b>", "", ""],
          ["rain_lag1", n("rain_lag1") + " mm", "Rain in the previous month (May 2022)"],
          ["rain_sum_3m", n("rain_sum_3m") + " mm", "Total rain over the last 3 months"],
          ["rain_sum_6m", n("rain_sum_6m") + " mm", "Total rain over the last 6 months"],
          ["rain_sum_12m", n("rain_sum_12m") + " mm", "Total rain over the last 12 months"],
          ["rain_anom_3m", n("rain_anom_3m") + " mm", "3-month total minus its normal. Below 0 = drier than usual"],
          ["rain_pct_normal_6m", n("rain_pct_normal_6m", 0) + " %", "6-month total as % of normal (100 = normal). "
           "Empty if the normal is under 10 mm"],
          ["rain_pct_normal_12m", n("rain_pct_normal_12m", 0) + " %", "12-month total as % of normal"],
          ["spi_3", n("spi_3"), "Drought index over 3 months: 0 normal, below -1 dry, above +1 wet"],
          ["spi_6", n("spi_6"), "Same over 6 months (+1.41 = clearly wet half-year)"],
          ["spi_12", n("spi_12"), "Same over 12 months"],
          ["<b>IPC columns (targets - never inputs)</b> - filled only in Feb, Jun, Oct 2020-2024; empty in other months", "", ""],
          ["ipc_phase_max", f"{r.ipc_phase_max:.0f}", "Worst IPC phase of any zone in the department (1 Minimal, "
           "2 Stressed, 3 Crisis, 4 Emergency, 5 Famine). Main target"],
          ["ipc_phase_mean", f"{r.ipc_phase_mean:.1f}", "Area-weighted mean phase of the zones"],
          ["ipc_share_p3plus", f"{r.ipc_share_p3plus:.1f}", "Share of the department's area in Phase 3 or worse (0-1)"],
          ["ipc_crisis", f"{r.ipc_crisis:.0f}", "1 if ipc_phase_max is 3 or more, else 0"],
          ["ipc_assistance", str(r.ipc_assistance), "True if aid is holding the phase down (FEWS NET \"!\"); "
           "always False in Cameroon"],
          ["ipc_n_areas", f"{r.ipc_n_areas:.0f}", "Number of FEWS NET zones in the department that round"],
      ], [34, 42, 94], section_rows=(1, 9, 20))]

# ---- 3. derived features ------------------------------------------------------------------------
s += [Paragraph("3. New (derived) columns and how they were made", H2),
      Paragraph("Only one value is measured: <b>rainfall_mm</b>, the mean CHIRPS rain in a department in one month "
                "(clean table). Everything below is built from it, or from FEWS NET's zone phase. "
                "<i>t</i> = the row's month; <i>normal</i> = 1981-2010 mean for the same calendar window.", P),
      table([
          ["Old column(s) used", "New column", "Formula / explanation"],
          ["<b>Cleaning</b> (rainfall/clean.py)", "", ""],
          ["rainfall_mm", "is_missing", "True if rainfall_mm is empty (0 cases). Gaps are never filled in"],
          ["rainfall_mm", "is_outlier", "True if |robust z| &gt; 5 <b>and</b> more than 50 mm from the median; median and MAD are taken "
           "over all years for the same department and calendar month; robust z = (x - median) / (1.4826 x MAD). "
           "Quality flag only, never a model input (56 cases)"],
          ["adm2_name (ours)", "hfid_admin1, hfid_admin2", "Name match to HFID: strip accents, case, spaces; "
           "3 manual fixes (Kadei = Kadey, Kupe-Manenguba = Koupe Manengouba, Nyong-et-So = Nyong et So'o)"],
          ["<b>Rainfall features</b> (rainfall/features.py)", "", ""],
          ["rainfall_mm", "rain_lag1", "rain(t-1)"],
          ["rainfall_mm", "rain_sum_3m", "rain(t-3) + rain(t-2) + rain(t-1)"],
          ["rainfall_mm", "rain_sum_6m", "sum of rain(t-6) ... rain(t-1)"],
          ["rainfall_mm", "rain_sum_12m", "sum of rain(t-12) ... rain(t-1)"],
          ["rain_sum_3m", "rain_anom_3m", "rain_sum_3m - normal_3m. Example: 117.88 - 67.0 = +50.9 mm"],
          ["rain_sum_6m", "rain_pct_normal_6m", "100 x rain_sum_6m / normal_6m (empty if normal_6m &lt; 10 mm). "
           "Example: 100 x 117.88 / 65.5 = 180%"],
          ["rain_sum_12m", "rain_pct_normal_12m", "100 x rain_sum_12m / normal_12m. Example: 100 x 803.1 / 712.9 = 113%"],
          ["rain_sum_3m / 6m / 12m", "spi_3 / spi_6 / spi_12", "Standardized Precipitation Index: fit a gamma "
           "distribution to the 1981-2010 totals (per department and calendar month, allowing zeros), "
           "take the probability of this total, convert it to a standard-normal z-score; capped at +/-3"],
          ["<b>IPC columns</b> (rainfall/ipc.py) - from FEWS NET zone phase + zone area", "", ""],
          ["phase (per zone)", "ipc_phase_max", "max(phase of the department's zones)"],
          ["phase, area_km2", "ipc_phase_mean", "sum(area x phase) / sum(area). Example Manyu, Feb 2020: zones 3,978 km2 "
           "at Phase 3 and 5,542 km2 at Phase 2 -> (3,978 x 3 + 5,542 x 2) / 9,520 = 2.42"],
          ["phase, area_km2", "ipc_share_p3plus", "area of zones with phase &gt;= 3 / total area. Manyu: 3,978 / 9,520 = 0.42"],
          ["ipc_phase_max", "ipc_crisis", "1 if ipc_phase_max &gt;= 3 else 0"],
          ["assistance (per zone)", "ipc_assistance", "True if any zone is flagged"],
          ["fnid (zones)", "ipc_n_areas", "count of zones classified that round"],
      ], [38, 34, 98], section_rows=(1, 5, 14)),
      Spacer(1, 4),
      Paragraph("Feature overlap: SPI and %-of-normal pairs are 95-99% correlated. Recommended starting set: "
                "<b>spi_3, spi_6, spi_12, rain_sum_6m</b>.", P)]

# ---- 4. files -----------------------------------------------------------------------------------
s += [KeepTogether([Paragraph("4. Data files", H2), table([
    ["File / folder", "Stage", "What it is"],
    ["data/raw/chirps/CMR/chirps_YYYY_MM.tif", "raw", "550 monthly CHIRPS v3.0 rain maps, cropped to Cameroon (mm)"],
    ["data/raw/boundaries/geoBoundaries-CMR-ADM1/ADM2.geojson", "raw", "Region (10) and department (58) borders"],
    ["data/raw/hfid/HFID_hv1.csv", "raw", "HFID dataset: FEWS NET phase per department, 13 rounds"],
    ["data/raw/fewsnet_ipc/", "raw", "Group 2 files (all 10 countries): truth_train.csv (zone phases), areas.csv, "
     "areas_simplified.geojson, SOURCE.txt"],
    ["data/raw/MANIFEST.json", "raw", "Source URL, download date and checksum of every raw file"],
    ["data/preprocessed/cmr_adm2_chirps_monthly_1981-01_2026-10.csv", "preprocessed",
     "Rain per department per month, straight from the maps (31,900 rows)"],
    ["data/processed/..._clean.csv", "processed", "<b>Main clean rainfall table</b> (+ is_missing, is_outlier, HFID names)"],
    ["data/processed/..._clean_wide.csv", "processed", "Same, one column per department"],
    ["data/processed/..._quality_report.json", "processed", "What cleaning found (counts)"],
    ["data/processed/cmr_adm2_crosswalk_hfid.csv", "processed", "Our department names to HFID names"],
    ["data/processed/cmr_adm2_rainfall_features.csv", "processed", "10 rainfall features per department-month"],
    ["data/processed/rainfall_features.json", "processed", "Feature definitions and settings"],
    ["data/processed/cmr_fewsnet_area_crosswalk.csv", "processed", "96 FEWS NET zones to department, with map-overlap check"],
    ["data/processed/cmr_fewsnet_ipc_area.csv", "processed", "IPC phase per zone per round (1,440 rows)"],
    ["data/processed/cmr_adm2_ipc.csv", "processed", "IPC per department per round (870 rows)"],
    ["data/processed/cmr_adm2_rainfall_features_ipc.csv", "processed", "<b>Final modelling table</b>: features + IPC"],
    ["reports/figures/01-08_*.png", "output", "The 8 EDA / feature figures"],
    ["reports/*.pdf", "output", "project_summary (overview), eda_and_features_explained (plots + features), "
     "data_reference (this guide)"],
], [68, 23, 79])])]

s += [KeepTogether([Paragraph("5. Code files", H2), table([
    ["File", "What it does"],
    ["run_pipeline.py", "Downloads borders + CHIRPS, averages rain per department, writes the preprocessed CSV"],
    ["clean_data.py", "Runs the cleaning; writes clean, wide and quality-report files"],
    ["make_crosswalk.py", "Matches department names to HFID and adds hfid_admin1/2"],
    ["make_features.py", "Builds the 10 rainfall features"],
    ["make_ipc.py", "Keeps Cameroon rows of Group 2's data, maps 96 zones to 58 departments, joins IPC to features"],
    ["make_manifest.py", "Writes MANIFEST.json (sources, dates, checksums)"],
    ["rainfall/chirps.py", "Download and crop CHIRPS maps (retries, parallel)"],
    ["rainfall/boundaries.py", "Get borders, attach region to department, merge split departments"],
    ["rainfall/zonal.py", "Average the pixels inside each department"],
    ["rainfall/clean.py", "The six cleaning steps"],
    ["rainfall/crosswalk.py", "Name-matching rules"],
    ["rainfall/features.py", "Rolling sums, anomalies, SPI (past months only)"],
    ["rainfall/plots.py", "Figure functions used in notebook 2"],
    ["rainfall/ipc.py", "Zone-to-department match, map check, combining zone phases"],
    ["notebooks/explore_data.ipynb", "Notebook 1: inspect raw, preprocessed and clean data; hand check"],
    ["notebooks/02_eda_and_features.ipynb", "Notebook 2: 8 plots and the features, explained"],
    ["tests/test_rainfall.py, test_features.py, test_ipc.py", "17 automatic checks (data, no-leakage, IPC)"],
    ["reports/build_eda_pdf.py, build_reference_pdf.py", "Rebuild the explanation PDFs"],
    ["README.md, data/README.md", "How to run; what each folder holds"],
    ["requirements.txt", "Python packages needed"],
], [62, 108])])]

s += [Paragraph("Rules to remember", H2), *bullets([
    "Features use only past months (t-1 and earlier); normals come from 1981-2010, before any IPC label.",
    "IPC columns are what we predict - never use them as inputs for the same round. To forecast the next round, "
    "pair features at month t with the IPC phase of a later round.",
    "Group 2's benchmark: train only on data up to 31 Dec 2024; it scores per FEWS NET zone, so give each zone its "
    "department's features via cmr_fewsnet_area_crosswalk.csv.",
    "Rebuild everything: run_pipeline.py -> clean_data.py -> make_crosswalk.py -> make_features.py -> make_ipc.py; "
    "check with pytest -q."])]


def footer(c, d):
    c.saveState(); c.setFont("Helvetica", 7.5); c.setFillColor(GREY)
    c.drawRightString(A4[0] - 18 * mm, 10 * mm, f"Page {d.page}"); c.restoreState()


SimpleDocTemplate(str(OUT), pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm, topMargin=15 * mm,
                  bottomMargin=15 * mm, title="Cameroon rainfall + IPC dataset reference").build(
    s, onFirstPage=footer, onLaterPages=footer)
print("wrote", OUT)
