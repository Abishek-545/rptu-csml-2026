"""Build reports/zone_level_plan.pdf: the plan for moving to FEWS NET zones and all 10 benchmark countries.

    python reports/build_plan_pdf.py
"""
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import HRFlowable, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

OUT = Path(__file__).resolve().parents[1] / "reports" / "zone_level_plan.pdf"
NAVY, INK, GREY = colors.HexColor("#1f3b5c"), colors.HexColor("#191919"), colors.HexColor("#5f6b7a")
HEAD_BG, ROW_ALT, HI_BG, RULE = (colors.HexColor(h) for h in ("#eef2f7", "#f7f9fb", "#edf3fb", "#c9d3df"))

ss = getSampleStyleSheet()
H1 = ParagraphStyle("h1", parent=ss["Title"], fontSize=19, leading=23, textColor=INK, alignment=0, spaceAfter=3)
SUB = ParagraphStyle("sub", parent=ss["Normal"], fontSize=9.5, leading=12, textColor=GREY, spaceAfter=6)
H2 = ParagraphStyle("h2", parent=ss["Heading2"], fontSize=12.5, leading=15, textColor=NAVY, spaceBefore=9,
                    spaceAfter=3, keepWithNext=1)
P = ParagraphStyle("p", parent=ss["Normal"], fontSize=9.3, leading=12.8, textColor=INK, spaceAfter=4)
LI = ParagraphStyle("li", parent=P, leftIndent=13, bulletIndent=2, spaceAfter=2.5)
BOX = ParagraphStyle("box", parent=P, backColor=HI_BG, borderPadding=6, leftIndent=6, rightIndent=6,
                     spaceBefore=10, spaceAfter=10)
C = ParagraphStyle("c", parent=P, fontSize=8.2, leading=10.5, spaceAfter=0)
CH = ParagraphStyle("ch", parent=C, fontName="Helvetica-Bold")


def code(s):
    return f"<font face='Courier' size='8.3'>{s}</font>"


def bullets(items):
    return [Paragraph(t, LI, bulletText="•") for t in items]


def table(rows, widths, bold_last=False):
    data = [[Paragraph(c, CH) for c in rows[0]]] + [[Paragraph(str(c), C) for c in r] for r in rows[1:]]
    t = Table(data, colWidths=[w * mm for w in widths], repeatRows=1)
    st = [("BACKGROUND", (0, 0), (-1, 0), HEAD_BG), ("LINEABOVE", (0, 0), (-1, 0), 1.2, NAVY),
          ("LINEBELOW", (0, 0), (-1, -1), 0.4, RULE), ("VALIGN", (0, 0), (-1, -1), "TOP"),
          ("TOPPADDING", (0, 0), (-1, -1), 3.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
          ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, ROW_ALT])]
    if bold_last:
        st += [("BACKGROUND", (0, -1), (-1, -1), HI_BG), ("LINEABOVE", (0, -1), (-1, -1), 0.8, NAVY)]
    t.setStyle(TableStyle(st))
    return t


s = [Paragraph("Plan: Zone-Level Forecasts for All 10 Countries", H1),
     Paragraph("Moving the Cameroon rainfall pipeline to the FEWS NET zones and countries of Group 2's benchmark", SUB),
     HRFlowable(width="100%", thickness=1.6, color=NAVY, spaceAfter=6)]

s += [Paragraph("Why we are changing", H2),
      Paragraph("Feedback on the Cameroon work:", P),
      *bullets([
          "<b>Don't aggregate to departments.</b> The benchmark scores each FEWS NET zone, so we model zones "
          "directly: average CHIRPS over each zone and use each zone's own phase as the target.",
          "<b>Cover all 10 benchmark countries.</b> The submission needs a forecast for every row of "
          f"{code('tasks.csv')}. The Cameroon pipeline carries over directly."]),
      Paragraph("With all 10 countries at zone level there is far more training data.", P)]

s += [Paragraph("What changes", H2),
      table([
          ["", "Now", "New"],
          ["Unit of analysis", "58 Cameroon departments", f"<b>3,832 FEWS NET zones</b> ({code('fnid')})"],
          ["Countries", "Cameroon", "<b>All 10</b>: AF, CM, ET, GT, HT, KE, MZ, NG, SO, ZW"],
          ["Target", f"Department aggregate ({code('ipc_phase_max')})", "<b>Each zone's own phase</b> (no aggregation)"],
          ["Training data", "870 department-rounds", "<b>78,033 zone-rounds</b> (about 312,000 rows with 4 lead times)"],
          ["Output", "Feature table", f"<b>Forecasts for all 61,312 rows</b> of {code('tasks.csv')}"],
      ], [30, 55, 85]),
      Spacer(1, 6),
      table([
          ["Country", "Zones", "Tasks", "Training zone-rounds", "Labels since"],
          ["Ethiopia (ET)", "1,141", "18,256", "29,248", "2011-04"],
          ["Kenya (KE)", "640", "10,240", "16,640", "2016-06"],
          ["Afghanistan (AF)", "509", "8,144", "8,653", "2018-02"],
          ["Guatemala (GT)", "353", "5,648", "5,648", "2019-10"],
          ["Nigeria (NG)", "284", "4,544", "3,124", "2021-06"],
          ["Mozambique (MZ)", "233", "3,728", "2,563", "2021-06"],
          ["Zimbabwe (ZW)", "203", "3,248", "2,436", "2021-02"],
          ["Somalia (SO)", "199", "3,184", "4,975", "2016-10"],
          ["Haiti (HT)", "174", "2,784", "3,306", "2018-12"],
          ["Cameroon (CM)", "96", "1,536", "1,440", "2020-02"],
          ["<b>Total</b>", "<b>3,832</b>", "<b>61,312</b>", "<b>78,033</b>", ""],
      ], [42, 24, 26, 46, 32], bold_last=True)]

s += [Paragraph("Steps", H2),
      Paragraph("<b>1. Zone boundaries.</b> Run Group 3A's "
                "<link href='https://github.com/Michel-Ange-just/rptu-csml-2026/blob/main/data/build_areas.py' "
                "color='#1f3b5c'><u>build_areas.py</u></link>, which downloads FEWS NET's boundary packages and rebuilds "
                f"the exact {code('areas.geojson')} for all 3,832 zones (about 100 MB). Credit Group 3A. The simplified "
                "file we already have is the fallback.", LI),
      Paragraph("<b>2. Rainfall download (the slow step).</b> Use CHIRPS v3 <b>global</b> for all 10 countries (the "
                "Africa product misses AF, GT and HT). Change chirps.py to download each month once and crop it to all "
                "10 country boxes. Period 1981-01 to 2026-08 (the last forecast date, 2026-09-01, needs rain up to "
                "August 2026). About 24 MB x 548 files = <b>13 GB</b>; roughly a day in the background because of the "
                "server's rate limit.", LI),
      Paragraph(f"<b>3. Rainfall per zone.</b> zonal.py already works with any polygons; the unit becomes {code('fnid')}. "
                "Small zones use the existing \"every pixel touched\" fallback. Output: one CSV per country.", LI),
      Paragraph(f"<b>4. Cleaning and features.</b> clean.py already takes a unit column; features.py gets the same change. "
                "Same 10 features. The 1981-2010 baseline still ends before the earliest label (Ethiopia, 2011-04), so "
                "there is no leakage.", LI),
      Paragraph(f"<b>5. Training table shaped like {code('tasks.csv')}.</b> For every label (zone, target round T), make "
                "4 rows, one per lead L = 1 to 4, with forecast date = T - L months. Each row gets the rainfall "
                f"features at {code('year_month = forecast_date')} (our \"months up to t-1\" rule already matches "
                "Group 2's input cutoff), the last published phase before the forecast date, lead, country and the "
                "zone's past share of Phase 3+ (training data only). Target: the zone's phase at T.", LI),
      Paragraph("<b>6. Model and validation.</b> Baselines: persistence and climatology, scored as Group 2 does "
                "(ranked probability score as the main metric, plus log score and Phase 3+ Brier). Model: gradient-boosted "
                "multi-class classifier giving p1 to p5. Train on targets up to 2022-10, validate on 2023-02 to 2024-10, "
                "report by country and lead time. Final refit on everything up to 2024-12 (Group 2's training cutoff).",
                LI),
      Paragraph(f"<b>7. Submission.</b> Predict every row of {code('tasks.csv')}; floor each probability at 0.001 and "
                f"renormalise; run Group 2's validator; fill in {code('model.yaml')} (note that CHIRPS final values are "
                "used where only preliminary ones existed at the time).", LI)]

s += [Paragraph("What happens to the current work", H2), *bullets([
    "<b>Cameroon department analysis:</b> stays as documented EDA; plots, findings and PDFs remain valid.",
    "<b>Code:</b> generalised, not rewritten. Tests are updated for zones; the leakage test carries over.",
    "<b>GitHub:</b> raw rasters for 10 countries are too big to push. We push code and compressed per-country "
    "zone tables; raw files stay re-downloadable from the manifest."])]

s += [Paragraph("Open decisions", H2),
      Paragraph("<b>1. CHIRPS global for all 10 countries.</b> Cameroon is re-run on the global product, so its values "
                "shift slightly from the Africa-based ones. Recommended, for consistency.<br/>"
                "<b>2. Ethiopia's name-matched history.</b> Older districts linked to today's only by name "
                f"({code('matched_by_name')}). Proposal: include them, and test whether leaving them out changes "
                "the scores.", BOX),
      Paragraph("<b>Start now:</b> steps 1 and 2, because the download takes longest; build steps 3-5 while it runs.", P)]


def footer(c, d):
    c.saveState(); c.setFont("Helvetica", 7.5); c.setFillColor(GREY)
    c.setStrokeColor(RULE); c.line(20 * mm, 13 * mm, A4[0] - 20 * mm, 13 * mm)
    c.drawString(20 * mm, 9 * mm, "Plan: zone-level forecasts for all 10 countries")
    c.drawRightString(A4[0] - 20 * mm, 9 * mm, f"Page {d.page}"); c.restoreState()


SimpleDocTemplate(str(OUT), pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm, topMargin=16 * mm,
                  bottomMargin=18 * mm, title="Plan: zone-level forecasts for all 10 countries").build(
    s, onFirstPage=footer, onLaterPages=footer)
print("wrote", OUT)
