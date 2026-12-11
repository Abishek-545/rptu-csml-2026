"""Build reports/eda_and_features_explained.pdf: every EDA plot and every feature, explained simply.

    python reports/build_eda_pdf.py      (after running notebooks/02_eda_and_features.ipynb)
"""
from pathlib import Path

import pandas as pd
from PIL import Image as PILImage
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (Image, KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer,
                                Table, TableStyle)

ROOT = Path(__file__).resolve().parents[1]
FIG = ROOT / "reports" / "figures"
OUT = ROOT / "reports" / "eda_and_features_explained.pdf"
INK, GREY, BLUE, LIGHT = (colors.HexColor(h) for h in ("#191919", "#666666", "#257de0", "#eef4fc"))

ss = getSampleStyleSheet()
H1 = ParagraphStyle("h1", parent=ss["Title"], fontSize=18, leading=22, textColor=INK, spaceAfter=2)
SUB = ParagraphStyle("sub", parent=ss["Normal"], fontSize=9.5, textColor=GREY, alignment=TA_CENTER, spaceAfter=8)
H2 = ParagraphStyle("h2", parent=ss["Heading2"], fontSize=13, leading=16, textColor=BLUE, spaceBefore=8, spaceAfter=3)
H3 = ParagraphStyle("h3", parent=ss["Heading3"], fontSize=10.5, leading=13, textColor=INK, spaceBefore=6, spaceAfter=2)
P = ParagraphStyle("p", parent=ss["Normal"], fontSize=9.3, leading=12.6, textColor=INK, spaceAfter=3)
B = ParagraphStyle("b", parent=P, leftIndent=11, bulletIndent=2, spaceAfter=1.5)
C = ParagraphStyle("c", parent=P, fontSize=7.9, leading=9.8, spaceAfter=0)
CH = ParagraphStyle("ch", parent=C, fontName="Helvetica-Bold", textColor=colors.white)


def bullets(items):
    return [Paragraph(t, B, bulletText="•") for t in items]


def table(rows, widths):
    data = [[Paragraph(c, CH) for c in rows[0]]] + [[Paragraph(str(c), C) for c in r] for r in rows[1:]]
    t = Table(data, colWidths=[w * mm for w in widths], repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), BLUE), ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT]),
        ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#c8d3e0")), ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]))
    return t


def fig(name, width_mm=150, max_h_mm=105):
    w, h = PILImage.open(FIG / name).size
    wd = width_mm * mm
    ht = wd * h / w
    if ht > max_h_mm * mm:
        ht = max_h_mm * mm
        wd = ht * w / h
    return Image(str(FIG / name), width=wd, height=ht)


def plot(title, file, shows, found, means, max_h=100):
    return [KeepTogether([Paragraph(title, H3), fig(file, max_h_mm=max_h),
                          Paragraph(f"<b>What it shows:</b> {shows}", P),
                          Paragraph(f"<b>What we found:</b> {found}", P),
                          Paragraph(f"<b>What it means for features:</b> {means}", P)])]


# ---- real example values ------------------------------------------------------------------------
f = pd.read_csv(ROOT / "data/processed/cmr_adm2_rainfall_features.csv")
ex1 = f[(f.adm2_name == "Mayo-Sava") & (f.year_month == "2022-06")].iloc[0]
ex2 = f[(f.adm2_name == "Mezam") & (f.year_month == "2024-10")].iloc[0]
v = lambda r, k, d=1: f"{r[k]:.{d}f}"

s = [Paragraph("EDA and Rainfall Features, Explained", H1),
     Paragraph("Cameroon, 58 departments, CHIRPS monthly rainfall 1981-2026 - companion to "
               "notebooks/02_eda_and_features.ipynb", SUB)]

s += [Paragraph("Why this step", H2),
      Paragraph("We want to forecast the food-security phase (IPC, 1-5) that FEWS NET gives each department in "
                "<b>February, June and October</b>. Before building features we look at the rainfall data "
                "(EDA = exploratory data analysis) to learn what kind of features make sense. Every plot below "
                "ends with the lesson it gave for the features.", P),
      Paragraph("Data used: the cleaned table <i>data/processed/cmr_adm2_chirps_monthly_1981-01_2026-10_clean.csv</i> "
                "(31,900 rows: 58 departments x 550 months). Figures are saved in <i>reports/figures/</i>.", P)]

s += [Paragraph("Part A - Exploratory plots", H2)]
s += plot("A1. Where it rains - mean annual rainfall map", "01_map_annual_mean.png",
          "average yearly rain in each department over all complete years 1981-2025 (darker = wetter).",
          "rain varies more than sixfold: about 545 mm/year in Logone-et-Chari (far north) to about 3,430 mm in "
          "Wouri (Douala, coast).",
          "100 mm in a month is a drought on the coast but a good month in the north. So every feature must "
          "compare a department with <b>its own normal</b>, not with one fixed threshold.", max_h=95)
s += plot("A2. When it rains - seasonal cycle", "02_seasonal_cycle.png",
          "average rain per calendar month (columns) for each department (rows), grouped by region.",
          "<b>North</b>: one rainy season, June-September, almost dry November-March. <b>South</b>: two seasons, "
          "March-June and September-November. <b>West and coast</b>: one long, very wet season peaking July-September.",
          "a forecast made in February looks back on the north's dry season, so 3-month windows are near zero "
          "there. Longer windows (6 and 12 months) still cover the last rainy season - so we build all three.")
s += plot("A3. Wet and dry years - yearly anomaly by region", "03_annual_anomaly_by_region.png",
          "each year's rain compared with the 1981-2010 normal, per region (blue = wetter, red = drier).",
          "since 2011 regions average about 4% below normal; 2015 and 2024 were dry in the south and centre. "
          "The <b>Far North</b> is the exception: 2019-2024 were among its wettest years. 1983 was dry everywhere.",
          "rainfall drifts over time, so \"normal\" must come from a <b>fixed</b> period. We use 1981-2010, which "
          "ends before the first food-security label (2020), so no future information leaks in.", max_h=95)
s += plot("A4. The shape of the numbers - distribution", "04_distribution.png",
          "how often each monthly rain amount occurs, across all departments and months.",
          "17% of department-months get under 10 mm (dry seasons); the median is 149 mm; the rest stretches past "
          "600 mm. The data is skewed, not a bell curve.",
          "a simple z-score ((x - mean) / sd) is misleading on skewed data with many zeros. The <b>SPI</b> fits a "
          "gamma distribution first, which handles zeros and skew, then turns the value into a z-score.")
s += plot("A5. Three example departments - time series", "05_example_series.png",
          "monthly rain for Mayo-Sava (dry north), Mezam (highlands) and Wouri (wet coast), with a 12-month "
          "average (blue) and flagged outliers (orange).",
          "the seasonal cycle dominates; the 12-month average is stable with no jumps (no data errors). Outliers "
          "are rare and look like real wet or dry months, so cleaning kept them.",
          "data is trustworthy enough to build features on directly.")

s += [Paragraph("Part B - Features", H2),
      Paragraph("<b>The timing rule.</b> A forecast is made at an assessment month <i>t</i> (Feb, Jun or Oct). "
                "Every feature for month <i>t</i> uses only rain from month <i>t</i>-1 and earlier, never month t "
                "itself or later. A test (tests/test_features.py) changes all rain from June 2024 onward and checks "
                "that no feature up to June 2024 moves.", P),
      Paragraph("<b>\"Normal\"</b> = the 1981-2010 average for the same calendar window (e.g. the normal of a "
                "March-May total is the average March-May total over 1981-2010).", P)]

s += [Paragraph("All 10 features, with real example values", H3),
      Paragraph(f"Example 1: <b>Mayo-Sava, forecast month June 2022</b> (Far North, wet case). Rain in the 12 months "
                f"before (Jun 2021 - May 2022): 108, 184, 228, 159, 7, 0, 0, 0, 0, 0.2, 56.5, 61.2 mm. "
                f"Example 2: <b>Mezam, October 2024</b> (North-West, dry case).", P),
      table([
          ["Feature", "Meaning (unit)", "Mayo-Sava Jun 2022", "How example 1 is computed", "Mezam Oct 2024"],
          ["rain_lag1", "Rain last month (mm)", v(ex1, "rain_lag1"), "May 2022 rain", v(ex2, "rain_lag1")],
          ["rain_sum_3m", "Total rain over the last 3 months (mm)", v(ex1, "rain_sum_3m"),
           "Mar + Apr + May = 0.2 + 56.5 + 61.2", v(ex2, "rain_sum_3m")],
          ["rain_sum_6m", "Total over the last 6 months (mm)", v(ex1, "rain_sum_6m"),
           "Dec-May; Dec-Feb were 0 (dry season)", v(ex2, "rain_sum_6m")],
          ["rain_sum_12m", "Total over the last 12 months (mm)", v(ex1, "rain_sum_12m"), "Jun 2021 - May 2022",
           v(ex2, "rain_sum_12m")],
          ["rain_anom_3m", "3-month total minus its normal (mm). Below 0 = drier than usual",
           v(ex1, "rain_anom_3m"), "117.9 - 67.0 (Mar-May normal)", v(ex2, "rain_anom_3m")],
          ["rain_pct_normal_6m", "6-month total as % of normal. 100 = normal. Empty if normal < 10 mm",
           v(ex1, "rain_pct_normal_6m", 0) + "%", "117.9 / 65.5 (Dec-May normal)", v(ex2, "rain_pct_normal_6m", 0) + "%"],
          ["rain_pct_normal_12m", "12-month total as % of normal", v(ex1, "rain_pct_normal_12m", 0) + "%",
           "803.1 / 712.9", v(ex2, "rain_pct_normal_12m", 0) + "%"],
          ["spi_3", "Standardized Precipitation Index, 3 months (z-score)", v(ex1, "spi_3", 2),
           "3-month total placed on its 1981-2010 gamma curve", v(ex2, "spi_3", 2)],
          ["spi_6", "SPI over 6 months", v(ex1, "spi_6", 2), "same, 6-month total", v(ex2, "spi_6", 2)],
          ["spi_12", "SPI over 12 months", v(ex1, "spi_12", 2), "same, 12-month total", v(ex2, "spi_12", 2)],
      ], [27, 45, 21, 54, 23]),
      Spacer(1, 4),
      Paragraph("<b>Reading the SPI:</b> 0 = normal; -1 to -1.5 moderately dry; below -1.5 severely dry; "
                "+1 and above wet. Mayo-Sava's spi_6 of +1.41 means a clearly wet half-year; Mezam's -1.31 a "
                "moderately dry one. SPI is the drought index recommended by the WMO; it is fitted separately for "
                "each department and calendar month, and capped at +/-3.", P),
      Paragraph("<b>Other columns in the feature file</b> (identifiers, not features): iso3, adm1_name (region), "
                "adm2_id, adm2_name (department), hfid_admin1/hfid_admin2 (names used by HFID), year_month (= t). "
                "In <i>cmr_adm2_rainfall_features_ipc.csv</i> the IPC columns (ipc_phase_max etc.) are added - "
                "those are <b>targets</b> to predict, never inputs.", P)]

s += plot("B1. SPI over time", "06_spi6_timeline.png",
          "6-month SPI since 2010, averaged over the departments of the Far North and of the North-West "
          "(blue = wet, red = dry); the grey band marks the period with food-security labels.",
          "Far North was very wet through most of the label period (SPI-6 often above +2 in 2019-2021). "
          "North-West was near normal, then clearly dry in 2024-2025.",
          "the features capture real, region-specific wet and dry spells.", max_h=90)
s += plot("B2. Which features overlap - correlation", "07_feature_correlation.png",
          "how strongly each pair of features moves together (1 = identical information).",
          "spi_6 vs rain_pct_normal_6m 0.97; spi_12 vs rain_pct_normal_12m 0.99; spi_3 vs rain_anom_3m 0.95 - "
          "each pair says the same thing twice. Raw totals correlate only 0.1-0.25 with the anomalies.",
          "use a compact set: <b>spi_3, spi_6, spi_12, rain_sum_6m</b>. SPIs say \"wetter or drier than usual\"; "
          "rain_sum_6m says \"how wet this place and season is\". The rest stay in the file for experiments.",
          max_h=95)
s += plot("B3. First link to food crisis", "08_spi6_vs_crisis.png",
          "spi_6 at each assessment, split by whether the <i>next</i> assessment was Phase 3+ (crisis). Only "
          "the 16 departments ever in crisis, and only targets up to Dec 2022 (later years kept unseen for testing).",
          "<b>Far North:</b> crises followed <i>wetter</i> periods (median +1.12 vs +0.60; only 8 crisis cases, "
          "so a hint). <b>North-West + South-West:</b> no difference (-0.34 vs -0.43): crises there are likely "
          "driven by conflict.",
          "rain alone probably will not beat \"same phase as last time\" (right 86.9% of the time). Its value, if "
          "any, will show in the Far North; the model comparison is the real test.", max_h=90)

s += [Paragraph("Summary", H2), *bullets([
    "Rain differs hugely by place and season, so features are measured against each department's own normal.",
    "10 features: last month, 3/6/12-month totals, 3-month anomaly, 6/12-month % of normal, SPI-3/6/12.",
    "All features use only past months; normals come from 1981-2010, before any label.",
    "Recommended starting set: spi_3, spi_6, spi_12, rain_sum_6m.",
    "Rain links to crises in the Far North (wet, not dry); not in the conflict-affected North-West/South-West."])]


def footer(c, d):
    c.saveState(); c.setFont("Helvetica", 7.5); c.setFillColor(GREY)
    c.drawRightString(A4[0] - 18 * mm, 10 * mm, f"Page {d.page}"); c.restoreState()


SimpleDocTemplate(str(OUT), pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm, topMargin=15 * mm,
                  bottomMargin=15 * mm, title="EDA and rainfall features explained").build(s, onFirstPage=footer,
                                                                                             onLaterPages=footer)
print("wrote", OUT)
