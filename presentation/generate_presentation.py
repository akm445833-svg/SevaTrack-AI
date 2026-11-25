"""Generate SevaTrack_AI_Final_Presentation.pptx.

All figures in this deck come from the repository itself:
- ml/data/raw/metadata.json (dataset counts, date range, synthetic ratio)
- backend/app/ml/models/model_metrics.json (measured test metrics)
- backend/requirements.txt and frontend/package.json (technology versions)
- README.md / DEPLOYMENT_REPORT.md (verified test results, deployment status)
- backend/scripts/osm-verification.json (real OSM import counts and city coverage)
- screenshots captured from the running local application using imported OSM records

Run from the repository root:
    .venv/Scripts/python.exe presentation/generate_presentation.py
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

PRES_DIR = Path(__file__).resolve().parent
ASSETS = PRES_DIR / "assets"
CROPS = ASSETS / "crops"
OUT_FILE = PRES_DIR / "SevaTrack_AI_Final_Presentation.pptx"

# --- Design tokens -----------------------------------------------------------
BG = "0A1220"
BG_COVER = "060B14"
CARD = "111D33"
CARD_ALT = "0E1929"
BORDER = "22334D"
TEXT = "F3F7FC"
MUTED = "9DB0C8"
DIM = "6C809B"
ACCENT = "22D3EE"
ACCENT2 = "3DDC97"
FONT = "Segoe UI"
SW, SH = 13.333, 7.5
M = 0.55
TOTAL = 18


def rgb(hex_code: str) -> RGBColor:
    return RGBColor.from_string(hex_code)


def run(text: str, size: float = 12, bold: bool = False, color: str = TEXT, italic: bool = False):
    return {"t": text, "s": size, "b": bold, "c": color, "i": italic}


def para(runs, align=PP_ALIGN.LEFT, after: float = 0, before: float = 0, line=None):
    return {"runs": runs, "align": align, "after": after, "before": before, "line": line}


def add_text(slide, x, y, w, h, paras, anchor=MSO_ANCHOR.TOP, wrap=True):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = wrap
    tf.auto_size = MSO_AUTO_SIZE.NONE
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = anchor
    for i, spec in enumerate(paras):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = spec["align"]
        p.space_after = Pt(spec["after"])
        p.space_before = Pt(spec["before"])
        if spec["line"]:
            p.line_spacing = spec["line"]
        for r in spec["runs"]:
            rn = p.add_run()
            rn.text = r["t"]
            f = rn.font
            f.name = FONT
            f.size = Pt(r["s"])
            f.bold = r["b"]
            f.italic = r["i"]
            f.color.rgb = rgb(r["c"])
    return tb


def add_box(slide, x, y, w, h, fill=None, line=None, shape=MSO_SHAPE.ROUNDED_RECTANGLE,
            radius: float | None = None, line_w: float = 0.9):
    shp = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    if fill:
        shp.fill.solid()
        shp.fill.fore_color.rgb = rgb(fill)
    else:
        shp.fill.background()
    if line:
        shp.line.color.rgb = rgb(line)
        shp.line.width = Pt(line_w)
    else:
        shp.line.fill.background()
    shp.shadow.inherit = False
    if radius is not None and shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        shp.adjustments[0] = radius
    shp.text_frame.clear()
    return shp


def add_arrow(slide, x1, y1, x2, y2, color: str = ACCENT, width: float = 1.4):
    conn = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1),
                                      Inches(x2), Inches(y2))
    conn.line.color.rgb = rgb(color)
    conn.line.width = Pt(width)
    ln = conn.line._get_or_add_ln()
    tail = ln.makeelement(qn("a:tailEnd"), {"type": "triangle", "w": "med", "len": "med"})
    ln.append(tail)
    return conn


def add_line(slide, x1, y1, x2, y2, color: str = BORDER, width: float = 1.0):
    conn = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1),
                                      Inches(x2), Inches(y2))
    conn.line.color.rgb = rgb(color)
    conn.line.width = Pt(width)
    return conn


def new_slide(prs, bg: str = BG):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = rgb(bg)
    return slide


def header(slide, number: str, kicker: str, title: str, subtitle: str | None = None):
    add_text(slide, M, 0.36, 10.5, 0.26,
             [para([run(f"{number}  ·  {kicker.upper()}", 10, True, ACCENT)])])
    add_text(slide, M, 0.6, 12.2, 0.58, [para([run(title, 27, True, TEXT)])])
    if subtitle:
        add_text(slide, M, 1.16, 12.0, 0.34, [para([run(subtitle, 11.5, False, MUTED)])])


def footer(slide, n: int):
    add_text(slide, M, 7.12, 8.0, 0.2,
             [para([run("SevaTrack AI  ·  B.Tech AIML Mini Project", 8.5, False, DIM)])])
    add_text(slide, 11.6, 7.12, 1.18, 0.2,
             [para([run(f"{n:02d} / {TOTAL}", 8.5, False, DIM)], align=PP_ALIGN.RIGHT)])


def card_title(slide, x, y, w, title, body, number: str | None = None,
               title_size: float = 13.5, body_size: float = 10.8, h: float = 2.1,
               foot: str | None = None):
    add_box(slide, x, y, w, h, fill=CARD, line=BORDER)
    yy = y + 0.26
    if number:
        add_text(slide, x + 0.26, yy, 0.7, 0.3, [para([run(number, 11, True, ACCENT)])])
        yy += 0.32
    add_text(slide, x + 0.26, yy, w - 0.52, 0.34, [para([run(title, title_size, True, TEXT)])])
    add_text(slide, x + 0.26, yy + 0.42, w - 0.52, h - (yy - y) - 0.95,
             [para([run(body, body_size, False, MUTED)], line=1.18)])
    if foot:
        add_line(slide, x + 0.26, y + h - 0.62, x + w - 0.26, y + h - 0.62,
                 color=BORDER, width=0.75)
        add_text(slide, x + 0.26, y + h - 0.5, w - 0.52, 0.26,
                 [para([run(foot, 9.2, True, ACCENT2)])])


def _cell_borders(cell, color: str = BORDER, width: float = 0.75,
                  sides=("a:lnL", "a:lnR", "a:lnT", "a:lnB")):
    """Replace the table-style borders with explicit thin lines."""
    tcPr = cell._tc.get_or_add_tcPr()
    for tag in sides:
        for el in tcPr.findall(qn(tag)):
            tcPr.remove(el)
        ln = tcPr.makeelement(qn(tag), {
            "w": str(int(round(width * 12700))), "cap": "flat", "cmpd": "sng", "algn": "ctr",
        })
        solid = ln.makeelement(qn("a:solidFill"), {})
        solid.append(solid.makeelement(qn("a:srgbClr"), {"val": color}))
        ln.append(solid)
        ln.append(ln.makeelement(qn("a:prstDash"), {"val": "solid"}))
        tcPr.insert_element_before(ln, "a:cell3D", "a:noFill", "a:solidFill", "a:gradFill",
                                   "a:blipFill", "a:pattFill", "a:grpFill", "a:headers",
                                   "a:extLst")


def add_table(slide, x, y, w, headers, rows, col_widths, row_h=0.42, header_h=0.4,
              font_size=10, header_size=9.2):
    shape = slide.shapes.add_table(len(rows) + 1, len(headers), Inches(x), Inches(y),
                                   Inches(w), Inches(header_h + row_h * len(rows)))
    tbl = shape.table
    tbl.first_row = True
    tbl.horz_banding = False
    total = sum(col_widths)
    for i, cw in enumerate(col_widths):
        tbl.columns[i].width = Inches(w * cw / total)
    tbl.rows[0].height = Inches(header_h)
    for i in range(1, len(rows) + 1):
        tbl.rows[i].height = Inches(row_h)
    for c, head in enumerate(headers):
        cell = tbl.cell(0, c)
        _cell_borders(cell)
        _cell_borders(cell, ACCENT, 1.0, sides=("a:lnB",))
        cell.fill.solid()
        cell.fill.fore_color.rgb = rgb("16273F")
        cell.margin_left = cell.margin_right = Inches(0.09)
        cell.margin_top = cell.margin_bottom = Inches(0.03)
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
        tf = cell.text_frame
        tf.word_wrap = True
        p = tf.paragraphs[0]
        r = p.add_run()
        r.text = head
        r.font.name = FONT
        r.font.size = Pt(header_size)
        r.font.bold = True
        r.font.color.rgb = rgb(ACCENT)
    for ri, row in enumerate(rows):
        for ci, value in enumerate(row):
            cell = tbl.cell(ri + 1, ci)
            _cell_borders(cell)
            cell.fill.solid()
            cell.fill.fore_color.rgb = rgb(CARD if ri % 2 == 0 else CARD_ALT)
            cell.margin_left = cell.margin_right = Inches(0.09)
            cell.margin_top = cell.margin_bottom = Inches(0.03)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            tf = cell.text_frame
            tf.word_wrap = True
            p = tf.paragraphs[0]
            r = p.add_run()
            r.text = str(value)
            r.font.name = FONT
            r.font.size = Pt(font_size)
            r.font.color.rgb = rgb(TEXT if ci == 0 else MUTED)
            r.font.bold = ci == 0
    return tbl


def add_picture(slide, src: Path, x, y, w, h, caption: str | None = None):
    CROPS.mkdir(parents=True, exist_ok=True)
    img = Image.open(src)
    iw, ih = img.size
    target = w / h
    if iw / ih > target:
        new_w = int(ih * target)
        left = (iw - new_w) // 2
        box = (left, 0, left + new_w, ih)
    else:
        new_h = int(iw / target)
        top = (ih - new_h) // 2
        box = (0, top, iw, top + new_h)
    out = CROPS / f"{src.stem}_{int(w*100)}x{int(h*100)}.png"
    img.crop(box).save(out)
    pic = slide.shapes.add_picture(str(out), Inches(x), Inches(y), Inches(w), Inches(h))
    pic.line.color.rgb = rgb(BORDER)
    pic.line.width = Pt(0.75)
    if caption:
        add_text(slide, x, y + h + 0.06, w, 0.24,
                 [para([run(caption, 8.8, False, MUTED)])])


def add_notes(slide, text: str):
    slide.notes_slide.notes_text_frame.text = text


# -----------------------------------------------------------------------------
# Slide 1 — Title
# -----------------------------------------------------------------------------
def slide_cover(prs: Presentation):
    s = new_slide(prs, BG_COVER)
    for d, color in ((5.6, "12263D"), (4.2, "16324C"), (2.9, "1B415F")):
        ring = add_box(s, 0, 0, d, d, fill=None, line=color,
                       shape=MSO_SHAPE.OVAL, line_w=1.0)
        ring.left = Inches(11.5 - d / 2)
        ring.top = Inches(2.5 - d / 2)
    add_box(s, 12.6, 0.95, 0.1, 0.1, fill=ACCENT, shape=MSO_SHAPE.OVAL)
    add_box(s, 9.62, 2.08, 0.08, 0.08, fill=ACCENT2, shape=MSO_SHAPE.OVAL)
    add_box(s, 10.9, 4.3, 0.07, 0.07, fill=ACCENT, shape=MSO_SHAPE.OVAL)

    add_text(s, 0.8, 1.18, 8.8, 0.3,
             [para([run("B.TECH ARTIFICIAL INTELLIGENCE & MACHINE LEARNING  ·  MINI PROJECT",
                        10.5, True, ACCENT)])])
    add_text(s, 0.75, 1.55, 8.6, 0.95, [para([run("SevaTrack AI", 60, True, TEXT)])])
    add_text(s, 0.8, 2.5, 8.4, 0.95,
             [para([run("AI-based public facility availability", 21, False, "CFE9F5")], after=0),
              para([run("and reliability prediction", 21, False, "CFE9F5")])])
    add_text(s, 0.8, 3.55, 7.9, 1.05,
             [para([run(
                 "A full-stack decision-support prototype with 5,362 real OpenStreetMap facility "
                 "records across eight Indian cities, a grounded Hindi/English assistant, and ML "
                 "trained only on clearly labelled synthetic history — with provenance, calibrated "
                 "confidence and no fabricated predictions.", 12.2, False, MUTED)], line=1.25)])

    stats = (("5,362", "real OSM facilities"), ("8", "cities verified"), ("3", "models compared"))
    for i, (value, label) in enumerate(stats):
        x = 0.8 + i * 2.72
        add_box(s, x, 4.85, 2.5, 0.92, fill=CARD, line=BORDER)
        add_text(s, x + 0.2, 4.98, 2.1, 0.38, [para([run(value, 21, True, ACCENT)])])
        add_text(s, x + 0.2, 5.38, 2.1, 0.24, [para([run(label, 9.5, False, MUTED)])])

    add_text(s, 0.8, 6.28, 8.4, 0.3,
             [para([run("Department of Artificial Intelligence & Machine Learning  ·  2026",
                        10.5, False, DIM)])])
    add_text(s, 0.8, 6.62, 8.4, 0.3,
             [para([run("FastAPI  ·  React 18  ·  scikit-learn / XGBoost  ·  PostgreSQL-ready",
                        10, False, DIM)])])
    add_notes(s, "Introduce the project in one sentence: SevaTrack AI combines real, attributed "
                 "OpenStreetMap directories with a grounded assistant and an ML demonstration trained "
                 "on synthetic operational history. Emphasise that real imports never receive "
                 "fabricated predictions and every number comes from repository evidence or an executed run.")


# -----------------------------------------------------------------------------
# Slide 2 — Abstract
# -----------------------------------------------------------------------------
def slide_abstract(prs):
    s = new_slide(prs)
    header(s, "02", "Abstract", "Predictive facility intelligence with honest uncertainty",
           "A compact summary of what the project builds, how it works and what was verified.")
    add_text(s, M, 1.62, 7.55, 2.5,
             [para([run(
                 "Public facilities — hospitals, schools, water points, transport hubs and shelters — "
                 "produce continuous operational history, yet citizens and administrators mostly see "
                 "static directories. SevaTrack AI converts that history into short-horizon estimates: "
                 "the probability that a facility is available, a 0–100 reliability score, a 7-day "
                 "failure risk with contributing factors, and anomaly and data-quality flags.",
                 12.4, False, TEXT)], line=1.3, after=10),
              para([run(
                 "The system is a working full-stack application: a FastAPI + SQLAlchemy backend, "
                 "41-table relational schema with 13 Alembic migrations, a React + TypeScript frontend, "
                 "real OSM imports with source/licence provenance, and a scikit-learn pipeline that "
                 "compares Logistic Regression, Random Forest and XGBoost on a chronological hold-out "
                 "before selecting and calibrating the served model.",
                 12.4, False, MUTED)], line=1.3)])

    add_text(s, M, 4.42, 7.4, 0.3, [para([run("WHAT IS DELIVERED", 10.5, True, ACCENT)])])
    bullets = [
        "A working application with real-data explorer, map, assistant, analytics and admin workflows.",
        "A measured ML pipeline with leakage-aware features and calibrated probabilities.",
        "Engineering safeguards: provenance labels, RBAC, audited verification and startup config validation.",
    ]
    y = 4.78
    for b in bullets:
        add_text(s, M, y, 7.5, 0.5,
                 [para([run("•  ", 11.5, False, ACCENT), run(b, 11.2, False, MUTED)], line=1.15)])
        y += 0.52

    stats = (("5,362", "real OSM facilities"), ("7,702", "linked records"),
             ("204", "backend tests passed"), ("11", "browser tests passed"))
    for i, (value, label) in enumerate(stats):
        y = 1.62 + i * 1.26
        add_box(s, 8.55, y, 4.2, 1.08, fill=CARD, line=BORDER)
        add_text(s, 8.8, y + 0.12, 3.7, 0.42, [para([run(value, 22, True, ACCENT)])])
        add_text(s, 8.8, y + 0.6, 3.7, 0.26, [para([run(label, 9.8, False, MUTED)])])
    add_text(s, 8.55, 6.72, 4.2, 0.24,
             [para([run("Figures from dataset metadata and executed test runs.", 8.8, False, DIM)])])
    footer(s, 2)
    add_notes(s, "The abstract sets expectations: this is a working academic prototype with real, "
                 "unverified OSM directory records and ML results measured only on synthetic data. "
                 "It is not a deployed government service; the next slides unpack evidence and limits.")


# -----------------------------------------------------------------------------
# Slide 3 — Introduction
# -----------------------------------------------------------------------------
def slide_intro(prs):
    s = new_slide(prs)
    header(s, "03", "Introduction", "Public services generate data; decisions still run on guesswork",
           "Three observations motivated the project.")
    cards = [
        ("01", "Services run on records",
         "Facilities publish capacity, hours and location. Operational records accumulate uptime, "
         "utilization, maintenance and complaint history over time.",
         "520 facilities · 25 states"),
        ("02", "History contains signal",
         "Recent downtime, maintenance cadence, unresolved complaints and data freshness carry "
         "predictive information about near-term availability.",
         "92,448 synthetic operational records"),
        ("03", "Prediction changes the decision",
         "A probability with a confidence and a contributing-factor list supports planning, "
         "prioritisation and early maintenance far better than a static list.",
         "Real records refuse unsupported forecasts"),
    ]
    for i, (num, title, body, foot) in enumerate(cards):
        card_title(s, M + i * 4.14, 1.6, 3.94, title, body, number=num, h=3.2, foot=foot)
    add_box(s, M, 5.08, 12.23, 1.42, fill=CARD_ALT, line=BORDER)
    add_text(s, M + 0.32, 5.28, 11.6, 0.34,
             [para([run("Project stance", 11, True, ACCENT)])])
    add_text(s, M + 0.32, 5.62, 11.6, 0.66,
             [para([run(
                 "SevaTrack AI is a decision-support prototype. It predicts, explains the drivers, "
                 "carries provenance labels on every record, and refuses to produce a prediction "
                 "when a facility has insufficient history.", 12.2, False, TEXT)], line=1.2)])
    footer(s, 3)
    add_notes(s, "Frame the project around decision quality, not technology for its own sake. "
                 "The three observations map directly to the data model, the ML features and "
                 "the user interface.")


# -----------------------------------------------------------------------------
# Slide 4 — Problem statement
# -----------------------------------------------------------------------------
def slide_problem(prs):
    s = new_slide(prs)
    header(s, "04", "Problem statement", "Static registers cannot answer operational questions",
           "The gap the project targets — stated without assuming any specific government portal.")
    items = [
        ("Availability is invisible",
         "A directory can tell you a facility exists, but not how likely it is to be available next week."),
        ("Failures are discovered late",
         "Maintenance is often reactive; there is no short-horizon risk signal to prioritise inspections."),
        ("Provenance is unclear",
         "Synthetic, imported, administrator-entered and citizen-reported records can look identical once listed."),
        ("Citizen feedback is fragmented",
         "Reports arrive through disconnected channels without a tracked lifecycle or audit trail."),
    ]
    positions = [(M, 1.6), (6.9, 1.6), (M, 3.55), (6.9, 3.55)]
    for (x, y), (title, body) in zip(positions, items):
        add_box(s, x, y, 5.88, 1.75, fill=CARD, line=BORDER)
        add_text(s, x + 0.3, y + 0.26, 5.2, 0.32, [para([run(title, 14, True, TEXT)])])
        add_text(s, x + 0.3, y + 0.7, 5.25, 0.9,
                 [para([run(body, 11.2, False, MUTED)], line=1.2)])
    add_box(s, M, 5.62, 12.23, 0.62, fill=CARD_ALT, line=BORDER)
    add_text(s, M + 0.3, 5.74, 11.6, 0.36,
             [para([run("Design consequence: ", 11.2, True, ACCENT),
                    run("every output must be labelled an estimate, carry confidence and data quality, "
                        "and preserve where the underlying record came from.", 11.2, False, TEXT)])])
    footer(s, 4)
    add_notes(s, "Keep this slide grounded: these are general limitations of static public "
                 "directories, not accusations against a named system. The fourth point motivates "
                 "the citizen complaint workflow implemented in Phase 2.")


# -----------------------------------------------------------------------------
# Slide 5 — Existing system
# -----------------------------------------------------------------------------
def slide_existing(prs):
    s = new_slide(prs)
    header(s, "05", "Existing system & limitations", "What typical portals do — and where they stop",
           "Assumption: conventional public-service directories, not one specific government system.")
    rows = [
        ("Static facility directory", "Records exist, but availability and reliability are never predicted.",
         "Calibrated probability + reliability score per facility"),
        ("Reactive maintenance", "Problems surface after downtime or citizen escalation.",
         "7-day failure risk with contributing factors"),
        ("Unverified listings", "Imported and synthetic records can appear authoritative.",
         "Origin labels, verification workflow and audited history"),
        ("Disconnected complaints", "Feedback arrives by phone or email with no shared lifecycle.",
         "Reference IDs, status timeline and admin decision trail"),
    ]
    add_table(s, M, 1.6, 12.2,
              ["Existing practice", "Limitation", "SevaTrack AI response"],
              rows, [3.1, 4.2, 4.6], row_h=0.78, header_h=0.42, font_size=10.5)
    add_box(s, M, 5.72, 5.96, 1.08, fill=CARD, line=BORDER)
    add_text(s, M + 0.28, 5.88, 5.4, 0.3, [para([run("Why it matters", 11, True, ACCENT)])])
    add_text(s, M + 0.28, 6.2, 5.4, 0.5,
             [para([run("Static data supports lookup; operational decisions need a forward-looking, "
                        "uncertainty-aware signal.", 10.8, False, MUTED)], line=1.15)])
    add_box(s, 6.8, 5.72, 5.96, 1.08, fill=CARD, line=BORDER)
    add_text(s, 7.08, 5.88, 5.4, 0.3, [para([run("Scope of this project", 11, True, ACCENT)])])
    add_text(s, 7.08, 6.2, 5.4, 0.5,
             [para([run("A demonstration prototype over synthetic ML history and real, attributed "
                        "OSM directory records — not a replacement for an official facility registry.",
                        10.8, False, MUTED)], line=1.15)])
    footer(s, 5)
    add_notes(s, "The first column describes common patterns. Avoid implying that SevaTrack AI "
                 "replaces an existing official system; it is an academic prototype that "
                 "demonstrates the missing predictive layer.")


# -----------------------------------------------------------------------------
# Slide 6 — Proposed system
# -----------------------------------------------------------------------------
def slide_proposed(prs):
    s = new_slide(prs)
    header(s, "06", "Proposed system", "From raw operational history to an explained prediction",
           "A five-stage pipeline implemented end-to-end in the repository.")
    steps = [
        ("01", "Ingest & label", "OSM/Overpass imports and synthetic training data stay distinct by origin"),
        ("02", "Engineer features", "23 rolling features: uptime, downtime, utilisation, maintenance, complaints"),
        ("03", "Compare models", "Logistic Regression vs Random Forest vs XGBoost on a chronological split"),
        ("04", "Serve & calibrate", "Selected model, sigmoid calibration, confidence and refusal rules"),
        ("05", "Explain in the UI", "Availability, reliability, failure risk, factors and provenance"),
    ]
    x = M
    for i, (num, title, desc) in enumerate(steps):
        add_box(s, x, 1.62, 2.42, 0.94, fill=CARD, line=ACCENT if i in (2, 3) else BORDER)
        add_text(s, x + 0.16, 1.72, 2.1, 0.26, [para([run(num, 9.5, True, ACCENT)])])
        add_text(s, x + 0.16, 1.98, 2.12, 0.5, [para([run(title, 11.4, True, TEXT)], line=1.0)])
        add_text(s, x + 0.05, 2.68, 2.32, 1.28,
                 [para([run(desc, 9.4, False, MUTED)], line=1.15)])
        if i < 4:
            add_arrow(s, x + 2.44, 2.09, x + 2.62, 2.09, color=ACCENT, width=1.2)
        x += 2.53

    add_text(s, M, 3.62, 6.0, 0.28, [para([run("DESIGN PRINCIPLES", 10.5, True, ACCENT)])])
    principles = [
        ("Honest uncertainty",
         "Probabilities are calibrated; confidence is shown separately; sparse facilities get a refusal, not a guess."),
        ("Provenance by design",
         "Real OSM, synthetic, admin-entered and citizen-reported data never silently merge; imports stay unverified."),
        ("Fail-closed production",
         "Startup validation rejects SQLite, weak secrets, wildcard CORS and disabled rate limiting."),
    ]
    for i, (title, body) in enumerate(principles):
        x = M + i * 4.14
        add_box(s, x, 3.95, 3.94, 2.0, fill=CARD_ALT, line=BORDER)
        add_text(s, x + 0.26, 4.15, 3.4, 0.32, [para([run(title, 12.5, True, TEXT)])])
        add_text(s, x + 0.26, 4.55, 3.42, 1.25,
                 [para([run(body, 10.2, False, MUTED)], line=1.18)])
    footer(s, 6)
    add_notes(s, "Walk the pipeline left to right. The highlighted stages are the ML core: "
                 "model comparison and calibrated serving. The design principles explain why "
                 "the product is trustworthy despite synthetic data.")


# -----------------------------------------------------------------------------
# Slide 7 — Objectives
# -----------------------------------------------------------------------------
def slide_objectives(prs):
    s = new_slide(prs)
    header(s, "07", "Project objectives", "Six objectives, each mapped to a shipped capability",
           "Objectives describe the prototype's scope; none claims real-world deployment.")
    objectives = [
        ("Unified facility register", "Import 5,362 OSM facilities across eight cities with provenance and verification state."),
        ("Predict availability", "Estimate next-day availability probability with a calibrated, comparable risk band."),
        ("Score reliability", "Blend uptime 40%, service continuity 25%, maintenance 20% and complaint resolution 15%."),
        ("Estimate failure risk", "Produce a 7-day failure probability with contributing factors and separate confidence."),
        ("Detect anomalies & data quality", "Flag unusual operational patterns with Isolation Forest and report freshness gaps."),
        ("Enable citizens & administrators", "Deliver reporting, tracking, verification, import and analytics workflows."),
    ]
    for i, (title, desc) in enumerate(objectives):
        col, row = divmod(i, 3)
        x = M + col * 6.28
        y = 1.62 + row * 1.72
        add_box(s, x, y, 6.0, 1.5, fill=CARD, line=BORDER)
        add_text(s, x + 0.28, y + 0.24, 0.6, 0.4, [para([run(f"0{i+1}", 16, True, ACCENT)])])
        add_text(s, x + 0.92, y + 0.22, 4.8, 0.3, [para([run(title, 12.8, True, TEXT)])])
        add_text(s, x + 0.92, y + 0.62, 4.85, 0.72,
                 [para([run(desc, 10.3, False, MUTED)], line=1.15)])
    footer(s, 7)
    add_notes(s, "Objectives 1–4 are the original ML brief; 5–6 were added because a prediction "
                 "is only actionable if the surrounding data and workflow are trustworthy.")


# -----------------------------------------------------------------------------
# Slide 8 — Architecture
# -----------------------------------------------------------------------------
def slide_architecture(prs):
    s = new_slide(prs)
    header(s, "08", "System architecture", "One API service, four clear layers",
           "Everything below is implemented in the repository; external services are optional.")
    # Client / API / external
    add_box(s, 0.55, 1.6, 3.2, 1.02, fill=CARD, line=BORDER)
    add_text(s, 0.76, 1.72, 2.8, 0.28, [para([run("Client — React 18 SPA", 11.5, True, TEXT)])])
    add_text(s, 0.76, 2.02, 2.8, 0.5,
             [para([run("Public explorer · citizen · administrator", 9.4, False, MUTED)], line=1.1)])
    add_box(s, 4.35, 1.6, 4.35, 1.02, fill=CARD, line=ACCENT)
    add_text(s, 4.55, 1.72, 3.95, 0.28, [para([run("FastAPI  ·  /api/v1", 11.5, True, TEXT)])])
    add_text(s, 4.55, 2.02, 3.95, 0.5,
             [para([run("JWT + RBAC · rate limiting · request validation", 9.4, False, MUTED)], line=1.1)])
    add_box(s, 9.35, 1.6, 3.43, 1.02, fill=CARD_ALT, line=BORDER)
    add_text(s, 9.55, 1.72, 3.1, 0.28, [para([run("External (optional)", 11.5, True, TEXT)])])
    add_text(s, 9.55, 2.02, 3.1, 0.5,
             [para([run("Nominatim · OSM / Overpass · SMTP · S3-compatible storage", 9.4, False, MUTED)], line=1.1)])
    add_arrow(s, 3.77, 2.11, 4.33, 2.11)
    add_arrow(s, 8.72, 2.11, 9.33, 2.11, color=MUTED)

    # Service layer
    add_box(s, 1.35, 3.05, 10.65, 1.3, fill=CARD_ALT, line=BORDER)
    add_text(s, 1.6, 3.18, 4.0, 0.26,
             [para([run("DOMAIN SERVICES", 9.5, True, ACCENT)])])
    chips = ["Predictions & ML", "Assistant & search", "Healthcare & transport", "Imports & provenance", "Auth & complaints"]
    for i, c in enumerate(chips):
        add_box(s, 1.55 + i * 2.06, 3.55, 1.92, 0.55, fill=CARD, line=BORDER)
        add_text(s, 1.63 + i * 2.06, 3.66, 1.78, 0.36,
                 [para([run(c, 9.2, True, TEXT)], align=PP_ALIGN.CENTER)])
    add_arrow(s, 6.52, 2.64, 6.52, 3.03)

    # Data + ML
    add_box(s, 1.35, 4.82, 6.1, 1.28, fill=CARD, line=BORDER)
    add_text(s, 1.6, 4.95, 5.6, 0.28, [para([run("Persistence — SQLAlchemy 2.0", 11.5, True, TEXT)])])
    add_text(s, 1.6, 5.27, 5.6, 0.66,
             [para([run("PostgreSQL (Neon) in production · SQLite for local development\n"
                        "41 tables · Alembic migrations 0001–0013", 9.6, False, MUTED)], line=1.2)])
    add_box(s, 7.85, 4.82, 4.13, 1.28, fill=CARD, line=BORDER)
    add_text(s, 8.1, 4.95, 3.7, 0.28, [para([run("Model bundle — joblib", 11.5, True, TEXT)])])
    add_text(s, 8.1, 5.27, 3.65, 0.66,
             [para([run("Availability + failure models, calibration and\nfeature defaults loaded in-process",
                        9.6, False, MUTED)], line=1.2)])
    add_arrow(s, 4.4, 4.37, 4.4, 4.8)
    add_arrow(s, 9.4, 4.37, 9.4, 4.8, color=MUTED)
    add_line(s, 7.47, 5.46, 7.83, 5.46, color=ACCENT, width=1.2)

    add_text(s, M, 6.38, 12.2, 0.44,
             [para([run("Storage, email and geocoding degrade honestly: when a provider is not "
                        "configured, the API reports the feature unavailable instead of pretending.",
                        10.6, False, MUTED)], line=1.15)])
    footer(s, 8)
    add_notes(s, "Explain the request path from the SPA to FastAPI, down to services and the "
                 "database or model bundle. Stress that PostgreSQL is the production target while "
                 "SQLite is only the local default, and that optional integrations are configurable.")


# -----------------------------------------------------------------------------
# Slide 9 — Technology stack
# -----------------------------------------------------------------------------
def slide_stack(prs):
    s = new_slide(prs)
    header(s, "09", "Technology stack", "Selected for reproducibility, not novelty",
           "Versions verified from backend/requirements.txt and frontend/package.json.")
    groups = [
        ("Frontend", [
            ("React", "18.3"), ("TypeScript", "5.6"), ("Vite", "6.4"),
            ("Tailwind CSS", "3.4"), ("Leaflet / React-Leaflet", "1.9 / 4.2"),
            ("React Router", "7.18"), ("Vitest + Testing Library", "4.1"),
        ]),
        ("Backend", [
            ("FastAPI", "0.115"), ("Pydantic / settings", "2.10"), ("SQLAlchemy", "2.0"),
            ("Alembic", "1.14"), ("PyJWT", "2.10"), ("bcrypt", "4.2"),
            ("Python", "3.12"),
        ]),
        ("AI / Data", [
            ("scikit-learn", "1.7"), ("XGBoost", "2.1"), ("pandas", "2.2"),
            ("NumPy", "2.1"), ("joblib", "1.4"), ("Isolation Forest", "sklearn"),
            ("Platt calibration", "sklearn"),
        ]),
        ("Platform & QA", [
            ("PostgreSQL / Neon", "prepared"), ("Render + Vercel", "prepared"),
            ("GitHub Actions CI", "configured"), ("pytest", "8.3"),
            ("Playwright", "1.65"), ("OpenStreetMap", "ODbL 1.0"),
            ("S3-compatible storage", "optional"),
        ]),
    ]
    for i, (title, items) in enumerate(groups):
        x = M + i * 3.17
        add_box(s, x, 1.58, 3.0, 4.72, fill=CARD, line=BORDER)
        add_text(s, x + 0.24, 1.78, 2.5, 0.3, [para([run(title, 14, True, ACCENT)])])
        y = 2.22
        for name, version in items:
            add_text(s, x + 0.24, y, 2.0, 0.24, [para([run(name, 9.8, True, TEXT)])])
            add_text(s, x + 2.08, y, 0.68, 0.24,
                     [para([run(version, 8.8, False, MUTED)], align=PP_ALIGN.RIGHT)])
            y += 0.54
    add_text(s, M, 6.5, 12.2, 0.4,
             [para([run("PostgreSQL is the production target; SQLite remains the zero-setup local default. "
                        "This release is locally verified; production rollout is gated on approval for migrations 0009–0013.",
                        10.3, False, MUTED)], line=1.15)])
    footer(s, 9)
    add_notes(s, "Keep this factual: these are the versions pinned in the repository. "
                 "The 'prepared' label distinguishes deployment configuration from a verified live release.")


# -----------------------------------------------------------------------------
# Slide 10 — Modules
# -----------------------------------------------------------------------------
def slide_modules(prs):
    s = new_slide(prs)
    header(s, "10", "Major modules & features", "Eight modules covering prediction, trust and workflow",
           "Implemented and tested. Runtime-optional: SMTP email, S3 storage and geocoding.")
    modules = [
        ("Facility intelligence", "Explorer, filters and detail pages with provenance and honest prediction refusal."),
        ("Real data & provenance", "City-wise OSM import, deduplication, source registry, licence and import history."),
        ("Smart Citizen Assistant", "Grounded Hindi/English answers, manual place search and permission-based geolocation."),
        ("Citizen complaints", "Submit against a facility, unique reference ID, tracked status timeline and private media."),
        ("Auth & security", "Access/refresh tokens with rotation, lockout, RBAC, audit log and rate limits."),
        ("Healthcare & transport", "Real hospital, stop, route and station records with source links; no fake live tracking."),
        ("ML lifecycle & analytics", "Model registry, calibration, staleness reporting and served-model lineage."),
        ("Notifications", "Feed, per-user preferences, facility watches and optional durable email outbox with retries."),
    ]
    for i, (title, body) in enumerate(modules):
        col, row = divmod(i, 4)
        x = M + col * 6.28
        y = 1.56 + row * 1.32
        add_box(s, x, y, 6.0, 1.18, fill=CARD, line=BORDER)
        add_text(s, x + 0.26, y + 0.16, 0.62, 0.26, [para([run(f"{i+1:02d}", 9.5, True, ACCENT)])])
        add_text(s, x + 0.84, y + 0.13, 4.9, 0.3, [para([run(title, 12.2, True, TEXT)])])
        add_text(s, x + 0.84, y + 0.48, 4.9, 0.62,
                 [para([run(body, 9.8, False, MUTED)], line=1.14)])
    footer(s, 10)
    add_notes(s, "Group the modules: the first row is facility data and trust; the second row is "
                 "the user-facing and operational layers. Mention that email and S3 are optional "
                 "integrations, not claims of live delivery.")


# -----------------------------------------------------------------------------
# Slide 11 — Database design
# -----------------------------------------------------------------------------
def slide_database(prs):
    s = new_slide(prs)
    header(s, "11", "Database design", "A normalised core around facilities and users",
           "41 application tables, additive Alembic migrations 0001–0013, one migration head.")
    entities = {
        "users": ("id · email · role · verified_at", 0.55, 1.62),
        "facilities": ("id · origin · verification", 3.5, 1.62),
        "predictions": ("facility_id · risk · confidence", 6.45, 1.62),
        "operational_records": ("facility_id · recorded_at · status", 0.55, 3.05),
        "citizen_complaints": ("facility_id · citizen_id · status", 3.5, 3.05),
        "notifications": ("user_id · category · is_read", 6.45, 3.05),
        "model_registry": ("version · metrics · is_active", 3.5, 4.48),
        "audit_logs": ("actor · action · target · time", 0.55, 4.48),
    }
    for name, (fields, x, y) in entities.items():
        add_box(s, x, y, 2.72, 0.98, fill=CARD, line=BORDER)
        add_text(s, x + 0.18, y + 0.15, 2.4, 0.3,
                 [para([run(name, 10.6, True, ACCENT if name in ("users", "facilities") else TEXT)])])
        add_text(s, x + 0.18, y + 0.5, 2.42, 0.4,
                 [para([run(fields, 8.3, False, MUTED)], line=1.05)])
    # relationships
    add_line(s, 3.3, 2.0, 3.48, 2.0, color=MUTED)
    add_line(s, 6.22, 2.0, 6.43, 2.0, color=MUTED)
    add_line(s, 4.86, 2.62, 4.86, 3.03, color=MUTED)
    add_line(s, 3.3, 3.42, 3.48, 3.42, color=MUTED)
    add_line(s, 6.22, 3.42, 6.43, 3.42, color=MUTED)
    add_line(s, 4.86, 4.05, 4.86, 4.46, color=MUTED)
    add_line(s, 3.3, 4.9, 3.48, 4.9, color=MUTED)

    add_text(s, 9.55, 1.62, 3.2, 0.3, [para([run("SCHEMA DECISIONS", 10.5, True, ACCENT)])])
    notes = [
        ("Ownership chain", "Every record links to a user or facility; cascades remove dependent rows."),
        ("Append-only history", "Verification, complaint and audit events are never rewritten."),
        ("Flexible JSON", "Prediction factors, notification payloads and model metrics stay queryable."),
        ("Guard indexes", "Unique operational record, single watch per user/facility, unique tokens."),
        ("Migrations", "0001–0013 are additive; the full chain was rehearsed on fresh SQLite."),
    ]
    y = 2.0
    for title, body in notes:
        add_text(s, 9.55, y, 3.25, 0.24, [para([run(title, 10.2, True, TEXT)])])
        add_text(s, 9.55, y + 0.26, 3.25, 0.52,
                 [para([run(body, 8.9, False, MUTED)], line=1.1)])
        y += 0.86
    add_box(s, 9.55, 6.14, 3.25, 0.56, fill=CARD_ALT, line=BORDER)
    add_text(s, 9.72, 6.25, 2.95, 0.36,
             [para([run("Alembic is authoritative; schema.sql documents the model.", 8.4, False, MUTED)],
                   line=1.05)])
    footer(s, 11)
    add_notes(s, "Do not read every field. Point out the central facility/user entities, the "
                 "append-only event tables and the migration discipline. The full DDL is in "
                 "database/schema.sql and the Alembic versions.")


# -----------------------------------------------------------------------------
# Slide 12 — AI/ML methodology
# -----------------------------------------------------------------------------
def slide_ml(prs):
    s = new_slide(prs)
    header(s, "12", "AI / ML methodology", "Compare, select, calibrate — then serve honestly",
           "Leakage-aware features, a chronological hold-out and separated confidence.")
    steps = [
        ("23 features", "Rolling 7/30/90-day uptime, downtime, utilisation, maintenance and complaint signals"),
        ("Chronological split", "80/20 by time with a 7-day purge gap between train and test"),
        ("Candidates", "Logistic Regression · Random Forest · XGBoost · Isolation Forest anomaly"),
        ("Selection", "Last 15% of the training window, time-ordered, never the test split"),
        ("Calibration & serving", "Sigmoid (Platt) calibration on the validation tail; registry records metrics"),
    ]
    y = 1.6
    for i, (title, body) in enumerate(steps):
        add_box(s, 0.55, y, 5.1, 0.82, fill=CARD, line=BORDER)
        add_text(s, 0.75, y + 0.12, 0.5, 0.28, [para([run(f"{i+1}", 10, True, ACCENT)])])
        add_text(s, 1.2, y + 0.1, 4.25, 0.28, [para([run(title, 11, True, TEXT)])])
        add_text(s, 1.2, y + 0.4, 4.25, 0.36,
                 [para([run(body, 8.7, False, MUTED)], line=1.05)])
        if i < 4:
            add_arrow(s, 2.35, y + 0.84, 2.35, y + 0.98, color=MUTED, width=1.0)
        y += 0.99

    add_table(s, 6.0, 1.6, 6.78,
              ["Target", "Served model", "ROC-AUC", "Accuracy", "Recall", "ECE"],
              [("Availability", "Logistic Regression", "0.694", "0.698", "0.924", "0.032"),
               ("Failure risk (7-day)", "Logistic Regression", "0.863", "0.829", "0.875", "0.056")],
              [1.9, 2.1, 0.95, 1.0, 0.85, 0.75], row_h=0.52, font_size=9.4, header_size=8.6)
    add_text(s, 6.0, 3.32, 6.8, 0.3,
             [para([run("Calibrated test-split metrics for the served artifact", 9, False, DIM)])])

    add_box(s, 6.0, 3.85, 6.78, 1.16, fill=CARD, line=BORDER)
    add_text(s, 6.24, 3.98, 6.3, 0.26, [para([run("Reliability score (configurable weights)", 10.5, True, TEXT)])])
    weights = (("Uptime", "0.40"), ("Continuity", "0.25"), ("Maintenance", "0.20"), ("Complaints", "0.15"))
    for i, (label, value) in enumerate(weights):
        add_text(s, 6.24 + i * 1.61, 4.34, 1.0, 0.24, [para([run(value, 15, True, ACCENT)])])
        add_text(s, 6.24 + i * 1.61, 4.66, 1.5, 0.22, [para([run(label, 8.6, False, MUTED)])])

    add_box(s, 6.0, 5.25, 6.78, 1.0, fill=CARD_ALT, line=BORDER)
    add_text(s, 6.24, 5.38, 6.3, 0.26,
             [para([run("Confidence is not probability", 10.5, True, ACCENT)])])
    add_text(s, 6.24, 5.68, 6.3, 0.46,
             [para([run("Confidence blends model agreement with data quality and freshness. Sparse "
                        "history returns a clear refusal instead of a fabricated number.", 9.2, False, MUTED)],
                   line=1.12)])
    add_text(s, 6.0, 6.44, 6.8, 0.3,
             [para([run("AUC 0.694 is modest and reported as measured; the failure model is stronger.",
                        8.8, False, DIM)])])
    footer(s, 12)
    add_notes(s, "This is the technical core. Explain why the split is chronological: random splits "
                 "leak future information. Explain calibration: a 0.6 probability should happen about "
                 "60% of the time. Be explicit that availability AUC 0.694 is a modest result.")


# -----------------------------------------------------------------------------
# Slide 13 — Dataset
# -----------------------------------------------------------------------------
def slide_dataset(prs):
    s = new_slide(prs)
    header(s, "13", "Dataset & data processing", "Two data layers, never silently mixed",
           "Synthetic history trains the ML demonstration; real OSM records power directory and assistant features.")
    rows = [
        ("Training facilities", "520 synthetic facilities across 25 states, 77 districts, 10 categories"),
        ("Date range", "25 May 2026 → 20 Nov 2026"),
        ("Operational records", "92,448"),
        ("Maintenance records", "1,942"),
        ("Historical complaints", "6,081 (seeded only; live reports are never training data)"),
        ("Synthetic ratio", "100% — is_synthetic = true, source demo-simulation"),
        ("Feature rows / split", "81,650 rows · 61,637 train / 16,416 test · 7-day purge"),
        ("Dataset fingerprint", "synthetic-529a7c7a342e (SHA-256 pinned in metrics)"),
    ]
    add_table(s, M, 1.6, 7.3, ["Item", "Verified value"], rows, [2.0, 5.3],
              row_h=0.52, font_size=9.4, header_size=8.8)
    add_box(s, 8.2, 1.6, 4.58, 1.95, fill=CARD, line=ACCENT)
    add_text(s, 8.46, 1.78, 4.0, 0.3, [para([run("Real directory data", 13, True, TEXT)])])
    add_text(s, 8.46, 2.18, 4.02, 1.2,
             [para([run(
                 "5,362 OSM facilities plus 2,340 transport projections across eight cities. "
                 "Every record retains source ID, URL, ODbL licence, attribution, coordinates, "
                 "import time and unverified status.", 10, False, MUTED)], line=1.18)])
    add_text(s, 8.2, 3.8, 4.5, 0.28, [para([run("SEPARATION & QUALITY", 10.5, True, ACCENT)])])
    steps = [
        "Rolling ML aggregates use synthetic operational history only.",
        "OSM imports use source/external-ID deduplication and city validation.",
        "Chronological ML split keeps later dates strictly in the test window.",
        "Imported records without history return HTTP 422, never a fabricated forecast.",
    ]
    y = 4.14
    for st in steps:
        add_text(s, 8.2, y, 4.55, 0.5,
                 [para([run("•  ", 9.6, False, ACCENT), run(st, 9.4, False, MUTED)], line=1.1)])
        y += 0.56
    footer(s, 13)
    add_notes(s, "Training figures come from ml/data/raw/metadata.json and model_metrics.json; "
                 "real-data figures come from backend/scripts/osm-verification.json. Emphasise the "
                 "separation: OSM records support lookup and grounded retrieval, while ML metrics "
                 "describe synthetic operational history only.")


# -----------------------------------------------------------------------------
# Slide 14 — Testing & results
# -----------------------------------------------------------------------------
def slide_testing(prs):
    s = new_slide(prs)
    header(s, "14", "Testing & results", "Executed evidence, with scope stated plainly",
           "Results below were produced by local runs on 24–25 November 2026.")
    rows = [
        ("Backend — pytest", "204 passed", "Auth/RBAC, assistant, imports, transport, predictions, uploads"),
        ("Frontend — Vitest", "77 passed / 21 files", "Pages, components, API normalization and service layers"),
        ("Browser E2E — Playwright", "11 passed", "10 desktop Chromium + 1 mobile profile"),
        ("Production build", "tsc + Vite success", "Type-checked bundle; 518 kB main chunk warning"),
        ("Migrations", "0001 → 0013 head", "Fresh SQLite upgrade; 41 application tables"),
        ("Route audit", "44 routes checked", "27 desktop + 17 mobile; overflow fix verified"),
    ]
    add_table(s, M, 1.6, 6.4, ["Check", "Result", "Coverage"], rows, [1.9, 1.5, 3.2],
              row_h=0.50, font_size=8.9, header_size=8.6)

    chart_data = CategoryChartData()
    chart_data.categories = ["Logistic Regression", "Random Forest", "XGBoost"]
    chart_data.add_series("Availability", (0.6944, 0.6895, 0.6833))
    chart_data.add_series("Failure risk", (0.8626, 0.8503, 0.8429))
    gf = s.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(7.15), Inches(1.55),
                            Inches(5.63), Inches(3.5), chart_data)
    chart = gf.chart
    chart.has_legend = True
    chart.legend.position = XL_LEGEND_POSITION.BOTTOM
    chart.legend.include_in_layout = False
    chart.font.name = FONT
    chart.font.size = Pt(8.5)
    chart.font.color.rgb = rgb(MUTED)
    chart.value_axis.minimum_scale = 0.0
    chart.value_axis.maximum_scale = 1.0
    chart.value_axis.has_major_gridlines = True
    chart.value_axis.major_gridlines.format.line.color.rgb = rgb("1B2C44")
    chart.value_axis.major_gridlines.format.line.width = Pt(0.5)
    chart.value_axis.tick_labels.font.size = Pt(8)
    chart.category_axis.tick_labels.font.size = Pt(8)
    chart.value_axis.format.line.color.rgb = rgb(BORDER)
    chart.value_axis.format.line.width = Pt(0.6)
    chart.category_axis.format.line.color.rgb = rgb(BORDER)
    chart.category_axis.format.line.width = Pt(0.6)
    plot = chart.plots[0]
    plot.gap_width = 70
    plot.overlap = -12
    plot.series[0].format.fill.solid()
    plot.series[0].format.fill.fore_color.rgb = rgb(ACCENT)
    plot.series[1].format.fill.solid()
    plot.series[1].format.fill.fore_color.rgb = rgb(ACCENT2)
    for series in plot.series:
        series.format.line.fill.background()
    add_text(s, 7.15, 5.08, 5.6, 0.26,
             [para([run("Test ROC-AUC by candidate model (measured)", 8.8, False, DIM)])])

    add_box(s, M, 5.02, 6.4, 1.36, fill=CARD, line=BORDER)
    add_text(s, M + 0.26, 5.16, 5.9, 0.26, [para([run("Honest status", 10.5, True, ACCENT)])])
    add_text(s, M + 0.26, 5.48, 5.9, 0.8,
             [para([run(
                 "Local verification is complete. Production rollout is paused because Render "
                 "auto-runs migrations 0009–0013 on deploy; those changes require explicit approval, "
                 "backup verification and an isolated PostgreSQL rehearsal. No current live URL is claimed.",
                 9.4, False, MUTED)], line=1.15)])
    add_text(s, 7.15, 6.5, 5.6, 0.3,
             [para([run("Availability AUC 0.694 · Failure AUC 0.863 · calibration ECE 0.032 / 0.056",
                        8.6, False, DIM)])])
    footer(s, 14)
    add_notes(s, "Report only what was executed. The chart compares candidate models on the synthetic "
                 "test split; Logistic Regression was selected for both targets. The production migration "
                 "gate is explicit: local SQLite success is not a PostgreSQL production approval.")


# -----------------------------------------------------------------------------
# Slide 15 — Screenshots
# -----------------------------------------------------------------------------
def slide_screens(prs):
    s = new_slide(prs)
    header(s, "15", "Screenshots & working demonstration", "The actual application, captured live",
           "Local instance with 5,362 imported OSM facilities; all imported records remain unverified.")
    shots = [
        ("01_landing.png", "Landing — public entry to the verified local application"),
        ("10_assistant.png", "Smart assistant — grounded Hindi/English location flow"),
        ("11_healthcare.png", "Healthcare — real records with source and provenance labels"),
        ("03_facility_detail.png", "Facility detail — source identity and honest prediction refusal"),
        ("05_analytics.png", "AI analytics — served model, dataset lineage and metric cards"),
        ("13_sources.png", "Source administration — licence, eight-city coverage and import ledger"),
    ]
    positions = [(M, 1.55), (4.72, 1.55), (8.89, 1.55), (M, 4.3), (4.72, 4.3), (8.89, 4.3)]
    for (name, caption), (x, y) in zip(shots, positions):
        add_picture(s, ASSETS / name, x, y, 4.0, 2.4, caption)
    footer(s, 15)
    add_notes(s, "Use these screenshots to demonstrate the grounded assistant, real healthcare "
                 "directory, source-labelled facility detail, model lineage and eight-city source "
                 "administration. The local database contains 5,362 imported OSM facilities; the "
                 "520-facility synthetic dataset is used only for the separate ML demonstration.")


# -----------------------------------------------------------------------------
# Slide 16 — Limitations
# -----------------------------------------------------------------------------
def slide_limits(prs):
    s = new_slide(prs)
    header(s, "16", "Limitations", "What the prototype deliberately does not claim",
           "Every limitation is visible in the code, README and deployment report.")
    items = [
        ("ML training is synthetic",
         "The 520 facilities and 92k operational records used for ML are generated. Real OSM "
         "directories are separate and never receive unsupported forecasts."),
        ("Modest availability model",
         "The served availability ROC-AUC is 0.694. The failure model is stronger (0.863) but "
         "recall and precision trade-offs remain."),
        ("Email is optional",
         "Without an SMTP provider the outbox queues nothing and the API reports email unavailable; "
         "verification and reset links are not delivered."),
        ("Storage is local by default",
         "Render's filesystem is ephemeral; durable media requires configuring the S3-compatible "
         "backend."),
        ("In-process controls",
         "Rate limits and sessions run inside one process; tokens are held in browser localStorage. "
         "Multi-instance scale-out needs shared state."),
        ("Production migration gate",
         "The current release is not claimed live. Render would auto-apply 0009–0013; explicit "
         "approval, backup verification and PostgreSQL rehearsal are required first."),
    ]
    for i, (title, body) in enumerate(items):
        col, row = divmod(i, 3)
        x = M + col * 6.28
        y = 1.58 + row * 1.76
        add_box(s, x, y, 6.0, 1.56, fill=CARD, line=BORDER)
        add_text(s, x + 0.28, y + 0.2, 5.4, 0.3, [para([run(title, 12.4, True, TEXT)])])
        add_text(s, x + 0.28, y + 0.58, 5.45, 0.86,
                 [para([run(body, 9.8, False, MUTED)], line=1.15)])
    footer(s, 16)
    add_notes(s, "Credibility comes from stating limits. ML metrics describe synthetic data only; "
                 "OSM records are real but unverified and have no operational history. Email and "
                 "durable storage depend on external configuration. Production migration approval "
                 "remains an explicit gate.")


# -----------------------------------------------------------------------------
# Slide 17 — Future scope
# -----------------------------------------------------------------------------
def slide_future(prs):
    s = new_slide(prs)
    header(s, "17", "Future scope", "A staged roadmap — proposals, not implemented features",
           "Each stage is a plan; none of it is claimed as delivered.")
    stages = [
        ("Next · 0–3 months",
         ["Approve and rehearse production migrations 0009–0013",
          "Complete authenticated Render/Vercel rollout and live checks",
          "Configure SMTP and durable S3 media storage",
          "Validate additional government and authorized GTFS sources"]),
        ("Then · 3–9 months",
         ["Add temporal models (boosted trees, sequence models)",
          "Schedule retraining and monitor drift against live data",
          "Move rate limits and sessions to Redis",
          "Enable S3 media storage with lifecycle rules"]),
        ("Longer term",
         ["Integrate real-time operational or IoT feeds",
          "Build a multilingual PWA for field use",
          "Add GIS routing and accessibility layers",
          "Run an independent evaluation on public real-world data"]),
    ]
    for i, (title, items) in enumerate(stages):
        x = M + i * 4.14
        add_box(s, x, 1.6, 3.94, 4.25, fill=CARD, line=BORDER)
        add_text(s, x + 0.28, 1.8, 3.4, 0.3, [para([run(f"0{i+1}", 10, True, ACCENT)])])
        add_text(s, x + 0.28, 2.1, 3.4, 0.32, [para([run(title, 13.5, True, TEXT)])])
        y = 2.62
        for item in items:
            add_text(s, x + 0.28, y, 3.42, 0.72,
                     [para([run("•  ", 9.8, False, ACCENT), run(item, 9.6, False, MUTED)], line=1.12)])
            y += 0.74
    add_text(s, M, 6.12, 12.2, 0.4,
             [para([run("Priorities favour evidence: deploy first, then improve models only after "
                        "real data and evaluation are available.", 10.3, False, DIM)])])
    footer(s, 17)
    add_notes(s, "Present this as a plan. The first stage closes the production migration and "
                 "deployment gates; model improvements follow only when authorized real operational "
                 "history exists, because synthetic accuracy does not transfer automatically.")


# -----------------------------------------------------------------------------
# Slide 18 — Conclusion & references
# -----------------------------------------------------------------------------
def slide_conclusion(prs):
    s = new_slide(prs, BG_COVER)
    header(s, "18", "Conclusion & references", "A working, measured prototype — with clear next steps")
    add_text(s, M, 1.6, 6.7, 1.5,
             [para([run(
                 "SevaTrack AI demonstrates that a small, well-scoped ML system can turn operational "
                 "history into decision support while staying honest about uncertainty, provenance "
                 "and deployment status.", 12.4, False, TEXT)], line=1.3)])
    outcomes = [
        "Full-stack application: 41 tables, 13 migrations, 28 routed patterns.",
        "Real data: 5,362 OSM facilities and 2,340 transport projections across eight cities.",
        "Grounded assistant: Hindi/English retrieval, manual search and geolocation fallback.",
        "Executed verification: 204 backend + 77 frontend + 11 end-to-end tests.",
    ]
    y = 3.25
    for o in outcomes:
        add_text(s, M, y, 6.6, 0.5,
                 [para([run("•  ", 10.6, False, ACCENT), run(o, 10.6, False, MUTED)], line=1.15)])
        y += 0.55
    add_text(s, M, 5.4, 6.6, 0.4,
             [para([run("Thank you", 22, True, ACCENT)])])
    add_text(s, M, 5.86, 6.6, 0.3,
             [para([run("Questions and live demonstration from the local instance.",
                        10, False, DIM)])])

    add_text(s, 7.55, 1.6, 5.2, 0.3, [para([run("REFERENCES", 10.5, True, ACCENT)])])
    refs = [
        "Project repository — README.md, DEPLOYMENT_REPORT.md, database/schema.sql",
        "FastAPI documentation — fastapi.tiangolo.com",
        "SQLAlchemy 2.0 — docs.sqlalchemy.org",
        "Alembic — alembic.sqlalchemy.org",
        "React documentation — react.dev",
        "scikit-learn user guide — scikit-learn.org",
        "XGBoost documentation — xgboost.readthedocs.io",
        "Playwright documentation — playwright.dev",
        "OpenStreetMap copyright and ODbL — openstreetmap.org/copyright",
        "Nominatim usage policy — nominatim.org/release-docs/latest/api/Search/",
        "Neon PostgreSQL — neon.tech/docs",
        "Dataset and metrics — ml/data/raw/metadata.json, model_metrics.json",
    ]
    y = 1.98
    for i, ref in enumerate(refs, 1):
        add_text(s, 7.55, y, 5.2, 0.46,
                 [para([run(f"{i:02d}  ", 8.2, True, DIM), run(ref, 8.6, False, MUTED)], line=1.08)])
        y += 0.455
    footer(s, 18)
    add_notes(s, "Close by restating the evidence: a working application with real attributed "
                 "directories, a grounded assistant, measured synthetic ML results and an explicit "
                 "production migration gate. Invite questions and offer the local demonstration.")


def main() -> None:
    prs = Presentation()
    prs.slide_width = Inches(SW)
    prs.slide_height = Inches(SH)
    slide_cover(prs)
    slide_abstract(prs)
    slide_intro(prs)
    slide_problem(prs)
    slide_existing(prs)
    slide_proposed(prs)
    slide_objectives(prs)
    slide_architecture(prs)
    slide_stack(prs)
    slide_modules(prs)
    slide_database(prs)
    slide_ml(prs)
    slide_dataset(prs)
    slide_testing(prs)
    slide_screens(prs)
    slide_limits(prs)
    slide_future(prs)
    slide_conclusion(prs)
    prs.save(OUT_FILE)
    print(f"Saved {OUT_FILE} with {len(prs.slides.slides if hasattr(prs.slides,'slides') else prs.slides)} slides")


if __name__ == "__main__":
    main()
