"""Build reports/dataset_overview.pdf: the four datasets (base rainfall, features, Group 2 IPC, final merged),
column by column, with real example values for Manyu, February 2020.

    python reports/build_overview_pdf.py
"""
from pathlib import Path

import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import HRFlowable, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / "dataset_overview.pdf"
NAVY, INK, GREY = colors.HexColor("#1f3b5c"), colors.HexColor("#191919"), colors.HexColor("#5f6b7a")
HEAD_BG, ROW_ALT, HI_BG, RULE = (colors.HexColor(h) for h in ("#eef2f7", "#f7f9fb", "#edf3fb", "#c9d3df"))

ss = getSampleStyleSheet()
H1 = ParagraphStyle("h1", parent=ss["Title"], fontSize=21, leading=25, textColor=INK, alignment=0, spaceAfter=3)
SUB = ParagraphStyle("sub", parent=ss["Normal"], fontSize=9.5, leading=12, textColor=GREY, spaceAfter=6)
H2 = ParagraphStyle("h2", parent=ss["Heading2"], fontSize=13, leading=16, textColor=NAVY, spaceBefore=10, spaceAfter=2, keepWithNext=1)
P = ParagraphStyle("p", parent=ss["Normal"], fontSize=9.4, leading=13, textColor=INK, spaceAfter=5)
LI = ParagraphStyle("li", parent=P, leftIndent=14, bulletIndent=2, spaceAfter=3)
EX = ParagraphStyle("ex", parent=P, fontSize=9, leading=12.5, leftIndent=8, backColor=HI_BG, borderPadding=6,
                    spaceBefore=4, spaceAfter=8)
C = ParagraphStyle("c", parent=P, fontSize=8.1, leading=10.4, spaceAfter=0)
CH = ParagraphStyle("ch", parent=C, fontName="Helvetica-Bold")


def code(s):
    return f"<font face='Courier' size='8'>{s}</font>"


def rule():
    h = HRFlowable(width="100%", thickness=0.6, color=RULE, spaceBefore=0, spaceAfter=6)
    h.keepWithNext = 1
    return h


def table(rows, widths, highlight=()):
    """highlight = data-row indexes (1-based, header is 0) drawn with an accent bar, like the original."""
    data = [[Paragraph(c, CH) for c in rows[0]]] + [[Paragraph(str(c), C) for c in r] for r in rows[1:]]
    t = Table(data, colWidths=[w * mm for w in widths], repeatRows=1)
    st = [("BACKGROUND", (0, 0), (-1, 0), HEAD_BG), ("LINEABOVE", (0, 0), (-1, 0), 1.2, NAVY),
          ("LINEBELOW", (0, 0), (-1, -1), 0.4, RULE), ("VALIGN", (0, 0), (-1, -1), "TOP"),
          ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
          ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, ROW_ALT])]
    for r in highlight:
        st += [("BACKGROUND", (0, r), (-1, r), HI_BG), ("LINEBEFORE", (0, r), (0, r), 2.5, NAVY)]
    t.setStyle(TableStyle(st))
    return t


# ---- real values ------------------------------------------------------------------------------
clean = pd.read_csv(ROOT / "data/processed/cmr_adm2_chirps_monthly_1981-01_2026-10_clean.csv")
base = clean[(clean.adm2_name == "Manyu") & (clean.date == "2020-02")].iloc[0]
m = clean[clean.adm2_name == "Manyu"].set_index("date")["rainfall_mm"]
final = pd.read_csv(ROOT / "data/processed/cmr_adm2_rainfall_features_ipc.csv")
f = final[(final.adm2_name == "Manyu") & (final.year_month == "2020-02")].iloc[0]
area = pd.read_csv(ROOT / "data/processed/cmr_fewsnet_area_crosswalk.csv").set_index("fnid")
truth = pd.read_csv(ROOT / "data/raw/fewsnet_ipc/truth_train.csv")
z = truth[(truth.fnid == "CM2020C3090410") & (truth.target_month == "2020-02")].iloc[0]
areas = pd.read_csv(ROOT / "data/raw/fewsnet_ipc/areas.csv").set_index("fnid").loc["CM2020C3090410"]
normal3 = f.rain_sum_3m - f.rain_anom_3m
normal6 = 100 * f.rain_sum_6m / f.rain_pct_normal_6m
normal12 = 100 * f.rain_sum_12m / f.rain_pct_normal_12m
v = lambda x, d=2: f"{x:,.{d}f}"
sg = lambda x, d=2: f"{x:+.{d}f}".replace("-", "&#8722;")

s = [Paragraph("Cameroon Dataset Overview", H1),
     Paragraph("Base CHIRPS Rainfall Data, Engineered Features, Group 2 FEWS NET IPC Data, and Final Merged Dataset", SUB),
     HRFlowable(width="100%", thickness=1.6, color=NAVY, spaceAfter=4),
     Paragraph("All example values are real and come from one department and month: <b>Manyu (South-West), "
               "February 2020</b>.", P)]

# ---- 1 ------------------------------------------------------------------------------------------
s += [Paragraph("1. Base CHIRPS Rainfall Dataset", H2), rule(),
      Paragraph("Monthly satellite rainfall extracted from CHIRPS v3.0 maps and averaged spatially over Cameroon's "
                "58 departments (Admin 2), covering Jan 1981 - Oct 2026 (31,900 department-month rows, zero missing "
                f"values). File: {code('data/processed/cmr_adm2_chirps_monthly_1981-01_2026-10_clean.csv')}.", P),
      table([
          ["Column Name", "Meaning", "Example Value"],
          [code("iso3"), "Country code", base.iso3],
          [code("adm1_name"), "Admin 1 region name (10 regions, from geoBoundaries)", base.adm1_name],
          [code("adm2_id"), "Unique department ID (geoBoundaries) - the join key", base.adm2_id],
          [code("adm2_name"), "Admin 2 department name (58 departments, from geoBoundaries)", base.adm2_name],
          [code("date"), "Month of observation (YYYY-MM)", base.date],
          [code("year"), "Year of the observation", int(base.year)],
          [code("month"), "Calendar month (1-12)", int(base.month)],
          [code("rainfall_mm"), "Monthly mean rainfall over all CHIRPS pixels whose centre lies in the department (mm)",
           v(base.rainfall_mm)],
          [code("is_missing"), "True if the value is missing (never happens; gaps are not filled in)", str(base.is_missing)],
          [code("is_outlier"), "Quality flag for very unusual months (56 in total); not a model input", str(base.is_outlier)],
          [code("hfid_admin1"), "Region name as spelled in HFID (French)", base.hfid_admin1],
          [code("hfid_admin2"), "Department name as spelled in HFID", base.hfid_admin2],
      ], [34, 102, 34])]

# ---- 2 ------------------------------------------------------------------------------------------
s += [Paragraph("2. Engineered Rainfall Features (Highlighted)", H2), rule(),
      Paragraph(f"All climate predictors below were created solely from the base {code('rainfall_mm')} column using "
                "past months only (up to month <i>t</i> &#8722; 1), so no future rainfall leaks into a target month. "
                "Historical normals use a fixed 30-year baseline (1981-2010) computed per department and calendar "
                "window.", P),
      Paragraph(f"For Manyu at <i>t</i> = Feb 2020, the months used are up to Jan 2020; the Feb 2020 value itself "
                f"({v(base.rainfall_mm)} mm) is <b>not</b> used. Last 3 months: Nov {v(m['2019-11'])}, "
                f"Dec {v(m['2019-12'])}, Jan {v(m['2020-01'])} mm.", P),
      table([
          ["Feature Name", "Created From", "Description & Formula", "Example Value"],
          [code("rain_lag1"), code("rainfall_mm"), f"Rainfall in the previous month (mm).<br/>{code('rainfall_mm(t &#8722; 1)')}",
           v(f.rain_lag1)],
          [code("rain_sum_3m"), code("rainfall_mm"), f"Total rainfall over the past 3 months (mm).<br/>"
           f"{code('&#8721; rainfall_mm from (t &#8722; 3) to (t &#8722; 1)')}", v(f.rain_sum_3m)],
          [code("rain_sum_6m"), code("rainfall_mm"), f"Total rainfall over the past 6 months (mm).<br/>"
           f"{code('&#8721; rainfall_mm from (t &#8722; 6) to (t &#8722; 1)')}", v(f.rain_sum_6m)],
          [code("rain_sum_12m"), code("rainfall_mm"), f"Total rainfall over the past 12 months (mm).<br/>"
           f"{code('&#8721; rainfall_mm from (t &#8722; 12) to (t &#8722; 1)')}", v(f.rain_sum_12m)],
          [code("rain_anom_3m"), code("rain_sum_3m") + " (1981-2010 baseline)",
           "How much more or less rain fell over the past 3 months than that department's 1981-2010 average for "
           "the same 3 calendar months (mm). Negative = drier, positive = wetter.<br/>"
           f"{code('rain_sum_3m &#8722; normal_3m')}<br/>Example: {v(f.rain_sum_3m)} &#8722; {v(normal3)}",
           sg(f.rain_anom_3m)],
          [code("rain_pct_normal_6m"), code("rain_sum_6m") + " (1981-2010 baseline)",
           "6-month total as % of normal (100 = normal). Empty if the normal is under 10 mm.<br/>"
           f"{code('100 &#215; rain_sum_6m / normal_6m')}<br/>Example: 100 &#215; {v(f.rain_sum_6m)} / {v(normal6)}",
           v(f.rain_pct_normal_6m, 1) + " %"],
          [code("rain_pct_normal_12m"), code("rain_sum_12m") + " (1981-2010 baseline)",
           f"12-month total as % of normal.<br/>{code('100 &#215; rain_sum_12m / normal_12m')}<br/>"
           f"Example: 100 &#215; {v(f.rain_sum_12m)} / {v(normal12)}", v(f.rain_pct_normal_12m, 1) + " %"],
          [code("spi_3"), code("rain_sum_3m") + " (1981-2010 baseline)",
           "3-month Standardized Precipitation Index: converts the 3-month total into a standard normal score "
           "(z-score) against that department's own 1981-2010 distribution for the same calendar months "
           "(0 = normal, &lt; 0 = dry, &gt; 0 = wet; capped at &#177;3).<br/>"
           f"{code('&#934;<super>&#8722;1</super>(F<sub>Gamma, 1981-2010</sub>(rain_sum_3m))')}", sg(f.spi_3)],
          [code("spi_6"), code("rain_sum_6m") + " (1981-2010 baseline)",
           "6-month SPI (seasonal dryness or wetness, comparable across all 58 departments).<br/>"
           f"{code('&#934;<super>&#8722;1</super>(F<sub>Gamma, 1981-2010</sub>(rain_sum_6m))')}", sg(f.spi_6)],
          [code("spi_12"), code("rain_sum_12m") + " (1981-2010 baseline)",
           "12-month SPI (long-term annual deficit or surplus).<br/>"
           f"{code('&#934;<super>&#8722;1</super>(F<sub>Gamma, 1981-2010</sub>(rain_sum_12m))')}", sg(f.spi_12)],
      ], [33, 33, 80, 24], highlight=range(1, 11)),
      Spacer(1, 3),
      Paragraph("The gamma fit allows months with zero rain (the zero share is handled separately). Recommended "
                f"starting set: {code('spi_3')}, {code('spi_6')}, {code('spi_12')}, {code('rain_sum_6m')}; the SPI and "
                "%-of-normal pairs are 95-99% correlated.", P)]

# ---- 3 ------------------------------------------------------------------------------------------
s += [Paragraph("3. Group 2 Dataset (FEWS NET IPC)", H2), rule(),
      Paragraph(f"Acute food insecurity assessments from Group 2's FEWS NET files ({code('truth_train.csv')}, "
                f"{code('areas.csv')}, and {code('areas_simplified.geojson')}), which cover 10 countries and are "
                "filtered to Cameroon. It covers 96 livelihood-zone areas across 15 assessment rounds (Feb, Jun, "
                "and Oct from Feb 2020 to Oct 2024; 1,440 zone-round rows). All are FEWS NET current-situation "
                "classifications. Example: one of Manyu's two zones.", P),
      table([
          ["Column Name", "File", "Meaning", "Example Value"],
          [code("country_code"), "truth_train", "Two-letter country code", z.country_code],
          [code("fnid"), "truth_train", "Unique FEWS NET ID for each livelihood-zone area", z.fnid],
          [code("geographic_unit_name"), "truth_train", "Name of the livelihood zone (with its main livelihoods)",
           z.geographic_unit_name.split(":")[0] + ": cocoa, palm oil, ..."],
          [code("unit_type"), "truth_train", "Zone type: livelihood zone within a department", z.unit_type],
          [code("target_month"), "truth_train", "Month the phase applies to (Feb, Jun or Oct)", z.target_month],
          [code("phase"), "truth_train", "IPC acute food insecurity phase (1-5; Cameroon only has 1-3)", int(z.phase)],
          [code("assistance"), "truth_train", "True if humanitarian aid prevented a worse phase (\"!\" on FEWS NET maps)",
           str(z.assistance)],
          [code("reporting_date"), "truth_train", "Date of the FEWS NET report", z.reporting_date],
          [code("fnid_current"), "truth_train", "Today's zone ID for this row (all Cameroon rows: same as fnid)",
           z.fnid_current],
          [code("ADMIN1"), "areas", "Parent region name (FEWS NET spelling)", areas.ADMIN1],
          [code("ADMIN2"), "areas", "Parent department name - used to match to our departments", areas.ADMIN2],
          [code("LZCODE"), "areas", "Livelihood-zone code", areas.LZCODE],
          [code("geometry"), "geojson", "Polygon boundary of the zone; we compute its area in km&#178; "
           "(equal-area projection) for weighting", f"Polygon ({v(area.loc['CM2020C3090410', 'area_km2'], 0)} km&#178;)"],
      ], [36, 20, 76, 38])]

# ---- 4 ------------------------------------------------------------------------------------------
s += [Paragraph(f"4. Merging Process & Final Dataset ({code('cmr_adm2_rainfall_features_ipc.csv')})", H2), rule(),
      Paragraph(f"1. <b>Matching geography (96 zones &#8594; 58 departments):</b> using the {code('ADMIN2')} column in "
                "Group 2's areas.csv, all 96 livelihood zones (1 to 4 per department) were matched by name to our 58 "
                "Admin 2 departments. Names are compared without accents, case, spaces or punctuation; 2 spelling "
                "differences needed a manual rule (Kadey = Kadei, Nyong et So'o = Nyong-et-So).", LI),
      Paragraph("2. <b>Checking on the map:</b> each zone's polygon was overlaid on our department borders. 95 of 96 "
                "zones lie mostly inside the department they name. The exception is a small 42 km&#178; zone "
                "labelled Meme that lies mostly in our Fako, because the two border datasets differ; FEWS NET's "
                "label was kept.", LI),
      Paragraph(f"3. <b>Aggregating zones to departments:</b> for each department and round, zones were combined into one "
                f"row: {code('ipc_phase_max')} (worst phase, primary target), {code('ipc_phase_mean')} (area-weighted "
                f"average), {code('ipc_share_p3plus')}, {code('ipc_crisis')}, {code('ipc_assistance')} and "
                f"{code('ipc_n_areas')}. In 841 of 870 department-rounds, all zones inside a department shared the "
                "same phase.", LI),
      Paragraph("<b>Example (Manyu, Feb 2020):</b> Manyu has 2 zones - <i>Mount Cameroon Forest</i> (3,978 km&#178;, "
                "Phase 3) and <i>Western Cross-Border Trade</i> (5,542 km&#178;, Phase 2). Combining them gives "
                f"{code('ipc_phase_max = 3')}, {code('ipc_phase_mean = (3,978 &#215; 3 + 5,542 &#215; 2) / 9,520 = 2.42')} "
                f"and {code('ipc_share_p3plus = 3,978 / 9,520 = 0.42')}.", EX),
      Paragraph(f"4. <b>Joining by time:</b> the 870 aggregated department-rounds (58 departments &#215; 15 rounds) were "
                f"left-joined onto the monthly rainfall feature table on ({code('adm2_id')}, {code('year_month')}). "
                "IPC columns are filled only in the 15 assessment months and empty in all other months.", LI),
      Paragraph("5. <b>Check:</b> the result agrees with HFID's own department-level FEWS NET phase in 99.1% of the "
                "754 department-rounds both sources cover.", LI),
      Paragraph("<b>Complete Final Dataset Schema</b> (31,900 total rows; 870 labeled rows with IPC targets; "
                "highlighted rows are engineered or aggregated columns). The final table holds the features, not "
                f"the raw monthly rain: {code('rainfall_mm')} stays in the clean file, and the month is "
                f"{code('year_month')}.", P),
      table([
          ["Column Name", "Origin", "Meaning / Formula", "Example Value"],
          [code("iso3"), "Base CHIRPS", "Country code", f.iso3],
          [code("adm1_name"), "Base CHIRPS", "Admin 1 region name (10 regions)", f.adm1_name],
          [code("adm2_id"), "Base CHIRPS", "Department ID (join key)", f.adm2_id],
          [code("adm2_name"), "Base CHIRPS", "Admin 2 department name (58 departments)", f.adm2_name],
          [code("hfid_admin1"), "HFID crosswalk", "Region name in HFID spelling", f.hfid_admin1],
          [code("hfid_admin2"), "HFID crosswalk", "Department name in HFID spelling", f.hfid_admin2],
          [code("year_month"), "Base CHIRPS", "Month <i>t</i> of the row (YYYY-MM)", f.year_month],
          [code("rain_lag1"), "Engineered", f"Previous month rainfall: {code('rainfall_mm(t &#8722; 1)')}", v(f.rain_lag1)],
          [code("rain_sum_3m"), "Engineered", "Past 3-month total rainfall (mm)", v(f.rain_sum_3m)],
          [code("rain_sum_6m"), "Engineered", "Past 6-month total rainfall (mm)", v(f.rain_sum_6m)],
          [code("rain_sum_12m"), "Engineered", "Past 12-month total rainfall (mm)", v(f.rain_sum_12m)],
          [code("rain_anom_3m"), "Engineered", "Past 3-month total minus its 1981-2010 normal (mm)", sg(f.rain_anom_3m)],
          [code("rain_pct_normal_6m"), "Engineered", "Past 6-month total as % of normal", v(f.rain_pct_normal_6m, 1) + " %"],
          [code("rain_pct_normal_12m"), "Engineered", "Past 12-month total as % of normal", v(f.rain_pct_normal_12m, 1) + " %"],
          [code("spi_3"), "Engineered", "3-month SPI (1981-2010 baseline)", sg(f.spi_3)],
          [code("spi_6"), "Engineered", "6-month SPI (1981-2010 baseline)", sg(f.spi_6)],
          [code("spi_12"), "Engineered", "12-month SPI (1981-2010 baseline)", sg(f.spi_12)],
          [code("ipc_phase_max"), "Aggregated IPC", f"<b>Main target:</b> worst zone phase in the department: {code('max(phase)')}",
           f"{f.ipc_phase_max:.0f}"],
          [code("ipc_phase_mean"), "Aggregated IPC",
           f"Area-weighted mean phase: {code('&#8721;(phase<sub>i</sub> &#215; area<sub>i</sub>) / &#8721; area<sub>i</sub>')}",
           v(f.ipc_phase_mean)],
          [code("ipc_share_p3plus"), "Aggregated IPC",
           f"Share of the department's zone area in Phase 3+: {code('&#8721; area(phase &#8805; 3) / &#8721; area<sub>i</sub>')}",
           v(f.ipc_share_p3plus)],
          [code("ipc_crisis"), "Aggregated IPC", f"Binary crisis flag: {code('1 if ipc_phase_max &#8805; 3 else 0')}",
           f"{f.ipc_crisis:.0f}"],
          [code("ipc_assistance"), "Aggregated IPC", "True if any zone is flagged for aid (always False in Cameroon)",
           str(f.ipc_assistance)],
          [code("ipc_n_areas"), "Aggregated IPC", "Number of FEWS NET zones combined for that department",
           f"{f.ipc_n_areas:.0f}"],
      ], [36, 27, 79, 28], highlight=range(8, 24)),
      Spacer(1, 4),
      Paragraph("<b>Rule:</b> IPC columns are targets, never inputs for the same round. To forecast, pair features at "
                "month <i>t</i> with the phase of a later round.", P)]


def footer(c, d):
    c.saveState(); c.setFont("Helvetica", 7.5); c.setFillColor(GREY)
    c.setStrokeColor(RULE); c.line(20 * mm, 13 * mm, A4[0] - 20 * mm, 13 * mm)
    c.drawString(20 * mm, 9 * mm, "Cameroon Dataset Overview")
    c.drawRightString(A4[0] - 20 * mm, 9 * mm, f"Page {d.page}"); c.restoreState()


SimpleDocTemplate(str(OUT), pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm, topMargin=16 * mm,
                  bottomMargin=18 * mm, title="Cameroon Dataset Overview").build(s, onFirstPage=footer,
                                                                                  onLaterPages=footer)
print("wrote", OUT)
