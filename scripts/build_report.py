"""Build the executive MecaIntelligence project report PDF from Markdown."""

from __future__ import annotations

import re
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.graphics.shapes import Circle, Drawing, Line, Polygon, Rect, String
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    KeepTogether,
    NextPageTemplate,
    PageBreak,
    PageTemplate,
    Paragraph,
    Preformatted,
    Spacer,
    Table,
    TableStyle,
)
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "outputs" / "MecaIntelligence_Project_Report.md"
OUTPUT = ROOT / "outputs" / "MecaIntelligence_Project_Report.pdf"

NAVY = colors.HexColor("#0e2239")
NAVY_MID = colors.HexColor("#173654")
ORANGE = colors.HexColor("#e67e22")
SLATE = colors.HexColor("#334155")
MUTED = colors.HexColor("#64748b")
BORDER = colors.HexColor("#cbd5e1")
BG_LIGHT = colors.HexColor("#f8fafc")
BG_AMBER = colors.HexColor("#fef7ec")
BG_CODE = colors.HexColor("#0f172a")
GREEN_TXT = colors.HexColor("#15803d")
GREEN_BG = colors.HexColor("#dcfce7")
AMBER_TXT = colors.HexColor("#b45309")
AMBER_BG = colors.HexColor("#fef3c7")

FONT_CANDIDATES = [
    (
        Path("/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"),
        Path("/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"),
        Path("/usr/share/fonts/truetype/liberation/LiberationSans-Italic.ttf"),
        Path("/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf"),
    ),
    (
        Path("/System/Library/Fonts/Supplemental/Arial.ttf"),
        Path("/System/Library/Fonts/Supplemental/Arial Bold.ttf"),
        Path("/System/Library/Fonts/Supplemental/Arial Italic.ttf"),
        Path("/System/Library/Fonts/Supplemental/Courier New.ttf"),
    ),
]

FONT_SANS = "Helvetica"
FONT_SANS_BOLD = "Helvetica-Bold"
FONT_SANS_ITALIC = "Helvetica-Oblique"
FONT_MONO = "Courier"


def register_fonts() -> None:
    global FONT_SANS, FONT_SANS_BOLD, FONT_SANS_ITALIC, FONT_MONO
    for regular, bold, italic, mono in FONT_CANDIDATES:
        if all(path.is_file() for path in (regular, bold, italic, mono)):
            pdfmetrics.registerFont(TTFont("ReportSans", str(regular)))
            pdfmetrics.registerFont(TTFont("ReportSans-Bold", str(bold)))
            pdfmetrics.registerFont(TTFont("ReportSans-Italic", str(italic)))
            pdfmetrics.registerFont(TTFont("ReportMono", str(mono)))
            pdfmetrics.registerFontFamily(
                "ReportSans",
                normal="ReportSans",
                bold="ReportSans-Bold",
                italic="ReportSans-Italic",
                boldItalic="ReportSans-Bold",
            )
            FONT_SANS = "ReportSans"
            FONT_SANS_BOLD = "ReportSans-Bold"
            FONT_SANS_ITALIC = "ReportSans-Italic"
            FONT_MONO = "ReportMono"
            return


def make_styles() -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    return {
        "h1": ParagraphStyle(
            "ReportH1",
            parent=base["Heading1"],
            fontName=FONT_SANS_BOLD,
            fontSize=15.5,
            leading=20,
            textColor=NAVY,
            spaceBefore=12,
            spaceAfter=6,
            keepWithNext=True,
        ),
        "h2": ParagraphStyle(
            "ReportH2",
            parent=base["Heading2"],
            fontName=FONT_SANS_BOLD,
            fontSize=11.5,
            leading=15,
            textColor=NAVY_MID,
            spaceBefore=9,
            spaceAfter=4,
            keepWithNext=True,
        ),
        "body": ParagraphStyle(
            "ReportBody",
            parent=base["BodyText"],
            fontName=FONT_SANS,
            fontSize=9.2,
            leading=13.5,
            textColor=SLATE,
            alignment=TA_LEFT,
            spaceAfter=6,
            allowWidows=0,
            allowOrphans=0,
        ),
        "bullet": ParagraphStyle(
            "ReportBullet",
            parent=base["BodyText"],
            fontName=FONT_SANS,
            fontSize=9.0,
            leading=13.0,
            textColor=SLATE,
            leftIndent=14,
            firstLineIndent=-9,
            spaceAfter=3.5,
        ),
        "code": ParagraphStyle(
            "ReportCode",
            fontName=FONT_MONO,
            fontSize=7.8,
            leading=10.8,
            textColor=colors.HexColor("#e2e8f0"),
            leftIndent=2,
            rightIndent=2,
        ),
        "table": ParagraphStyle(
            "ReportTable",
            fontName=FONT_SANS,
            fontSize=8.0,
            leading=11.0,
            textColor=SLATE,
            spaceAfter=0,
        ),
        "table_bold": ParagraphStyle(
            "ReportTableBold",
            fontName=FONT_SANS_BOLD,
            fontSize=8.0,
            leading=11.0,
            textColor=NAVY,
            spaceAfter=0,
        ),
        "table_header": ParagraphStyle(
            "ReportTableHeader",
            fontName=FONT_SANS_BOLD,
            fontSize=8.2,
            leading=10.5,
            textColor=colors.white,
            spaceAfter=0,
        ),
        "callout": ParagraphStyle(
            "ReportCallout",
            parent=base["BodyText"],
            fontName=FONT_SANS,
            fontSize=8.6,
            leading=12.4,
            textColor=NAVY,
            spaceAfter=0,
        ),
        "kpi_label": ParagraphStyle(
            "KpiLabel",
            fontName=FONT_SANS_BOLD,
            fontSize=6.8,
            leading=9,
            textColor=MUTED,
        ),
        "kpi_val": ParagraphStyle(
            "KpiVal",
            fontName=FONT_SANS_BOLD,
            fontSize=10.5,
            leading=13,
            textColor=NAVY,
        ),
        "meta_label": ParagraphStyle(
            "MetaLabel",
            fontName=FONT_SANS_BOLD,
            fontSize=7.2,
            leading=10,
            textColor=MUTED,
        ),
        "meta_val": ParagraphStyle(
            "MetaVal",
            fontName=FONT_SANS_BOLD,
            fontSize=10.2,
            leading=13.5,
            textColor=NAVY,
        ),
        "badge_done": ParagraphStyle(
            "BadgeDone",
            fontName=FONT_SANS_BOLD,
            fontSize=7.2,
            leading=9.5,
            textColor=GREEN_TXT,
        ),
        "badge_open": ParagraphStyle(
            "BadgeOpen",
            fontName=FONT_SANS_BOLD,
            fontSize=7.2,
            leading=9.5,
            textColor=AMBER_TXT,
        ),
    }


def inline_markup(text: str) -> str:
    text = escape(text)
    text = re.sub(
        r"`([^`]+)`",
        rf'<font name="{FONT_MONO}" color="#173654">\1</font>',
        text,
    )
    text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)
    text = re.sub(r"\*(.+?)\*", r"<i>\1</i>", text)
    return text


def split_table_row(line: str) -> list[str]:
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def make_section_header(title: str, styles: dict[str, ParagraphStyle]):
    match = re.match(r"^(\d+)\.\s+(.+)$", title)
    if not match:
        return Paragraph(inline_markup(title), styles["h1"])

    num, text = match.group(1), match.group(2)
    badge = Paragraph(
        f'<font color="white"><b>{num}</b></font>',
        ParagraphStyle("NumBadge", fontName=FONT_SANS_BOLD, fontSize=11, leading=13, alignment=1),
    )
    heading = Paragraph(inline_markup(text), styles["h1"])
    heading.style = ParagraphStyle(
        "H1Inline",
        parent=styles["h1"],
        spaceBefore=0,
        spaceAfter=0,
    )
    tbl = Table([[badge, heading]], colWidths=[8.5 * mm, 165.5 * mm])
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, 0), ORANGE),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (0, 0), 2),
                ("RIGHTPADDING", (0, 0), (0, 0), 2),
                ("TOPPADDING", (0, 0), (0, 0), 4),
                ("BOTTOMPADDING", (0, 0), (0, 0), 4),
                ("LEFTPADDING", (1, 0), (1, 0), 8),
                ("TOPPADDING", (1, 0), (1, 0), 0),
                ("BOTTOMPADDING", (1, 0), (1, 0), 0),
                ("ROUNDEDCORNERS", [3, 3, 3, 3]),
            ]
        )
    )
    tbl.spaceBefore = 12
    tbl.spaceAfter = 6
    tbl.keepWithNext = True
    return tbl


def make_callout(text: str, styles: dict[str, ParagraphStyle], accent=ORANGE, bg=BG_AMBER):
    tbl = Table([[Paragraph(inline_markup(text), styles["callout"])]], colWidths=[174 * mm])
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), bg),
                ("LINEBEFORE", (0, 0), (0, -1), 3.5, accent),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    return KeepTogether([Spacer(1, 2 * mm), tbl, Spacer(1, 3 * mm)])


def make_code_block(code_text: str, styles: dict[str, ParagraphStyle]):
    tbl = Table([[Preformatted(code_text, styles["code"])]], colWidths=[174 * mm])
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), BG_CODE),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ]
        )
    )
    tbl.spaceBefore = 4
    tbl.spaceAfter = 8
    return tbl


def make_kpi_strip(styles: dict[str, ParagraphStyle]):
    items = [
        ("STAGE", "Functional PoC"),
        ("DETECTOR", "YOLO26n + ByteTrack"),
        ("PPE WEIGHTS", "External (fallback)"),
        ("AUTOMATED TESTS", "18 passed / 1 skipped"),
    ]
    cells = [
        [
            Paragraph(label, styles["kpi_label"]),
            Paragraph(val, styles["kpi_val"]),
        ]
        for label, val in items
    ]
    tbl = Table(
        [[Table([[c[0]], [c[1]]], colWidths=[41 * mm]) for c in cells]],
        colWidths=[43.5 * mm] * 4,
    )
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), BG_LIGHT),
                ("LINEABOVE", (0, 0), (-1, 0), 2.0, ORANGE),
                ("LINEBELOW", (0, 0), (-1, 0), 0.5, BORDER),
                ("LINEAFTER", (0, 0), (2, 0), 0.5, BORDER),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    return KeepTogether([tbl, Spacer(1, 4 * mm)])


def make_status_row(badge_text: str, item_text: str, styles: dict[str, ParagraphStyle], done: bool):
    badge_style = styles["badge_done"] if done else styles["badge_open"]
    bg = GREEN_BG if done else AMBER_BG
    tbl = Table(
        [[Paragraph(badge_text, badge_style), Paragraph(inline_markup(item_text), styles["table"])]],
        colWidths=[16 * mm, 158 * mm],
    )
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, 0), bg),
                ("BACKGROUND", (1, 0), (1, 0), BG_LIGHT),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (0, 0), 4),
                ("RIGHTPADDING", (0, 0), (0, 0), 4),
                ("LEFTPADDING", (1, 0), (1, 0), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("LINEBELOW", (0, 0), (-1, -1), 0.4, BORDER),
            ]
        )
    )
    return tbl


def make_table(rows: list[list[str]], styles: dict[str, ParagraphStyle]):
    col_count = len(rows[0])
    total_width = 174 * mm
    if col_count == 2:
        col_widths = [42 * mm, total_width - 42 * mm]
    else:
        col_widths = [total_width / col_count] * col_count

    formatted = []
    for row_index, row in enumerate(rows):
        cells = []
        for col_index, cell in enumerate(row):
            if row_index == 0:
                style = styles["table_header"]
            elif col_index == 0:
                style = styles["table_bold"]
            else:
                style = styles["table"]
            cells.append(Paragraph(inline_markup(cell), style))
        formatted.append(cells)

    tbl = Table(formatted, colWidths=col_widths, repeatRows=1)
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), NAVY),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, BG_LIGHT]),
                ("LINEBELOW", (0, 0), (-1, -1), 0.5, BORDER),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    tbl.spaceBefore = 4
    tbl.spaceAfter = 9
    return tbl


def draw_cover_page(canvas, doc) -> None:
    width, height = A4
    canvas.saveState()

    # Dark navy top hero banner (48% of page height)
    hero_h = height * 0.49
    hero_y = height - hero_h
    canvas.setFillColor(NAVY)
    canvas.rect(0, hero_y, width, hero_h, stroke=0, fill=1)

    # Subtle concentric radar rings on top-right
    canvas.setStrokeColor(colors.HexColor("#1b3552"))
    canvas.setLineWidth(0.8)
    for r in (65, 115, 165, 220):
        canvas.circle(width - 65, height - 115, r, stroke=1, fill=0)

    # Orange horizontal divider strip
    canvas.setFillColor(ORANGE)
    canvas.rect(0, hero_y - 3.5, width, 3.5, stroke=0, fill=1)

    # Top kicker
    canvas.setFillColor(ORANGE)
    canvas.setFont(FONT_SANS_BOLD, 8.5)
    canvas.drawString(22 * mm, height - 26 * mm, "P R O J E C T   R E P O R T   ·   P R O O F   O F   C O N C E P T")

    # Main title & subtitle
    canvas.setFillColor(colors.white)
    canvas.setFont(FONT_SANS_BOLD, 31)
    canvas.drawString(22 * mm, height - 48 * mm, "MecaIntelligence")

    canvas.setFillColor(colors.HexColor("#cbd5e1"))
    canvas.setFont(FONT_SANS, 16)
    canvas.drawString(22 * mm, height - 60 * mm, "Intelligent Industrial Safety")
    canvas.drawString(22 * mm, height - 68 * mm, "Monitoring System")

    # Short orange accent rule
    canvas.setFillColor(ORANGE)
    canvas.rect(22 * mm, height - 76 * mm, 20 * mm, 1.8, stroke=0, fill=1)

    canvas.setFillColor(colors.HexColor("#e2e8f0"))
    canvas.setFont(FONT_SANS, 10)
    canvas.drawString(
        22 * mm,
        height - 86 * mm,
        "YOLO26 + ByteTrack real-time analytics & Operations Center",
    )

    canvas.setFillColor(colors.HexColor("#94a3b8"))
    canvas.setFont(FONT_SANS, 8.5)
    canvas.drawString(
        22 * mm,
        hero_y + 12 * mm,
        "Status: functional PoC · not a validated industrial safety product",
    )

    # Stylized restricted-zone / person / helmet schematic on right side of hero
    zx, zy = width - 78 * mm, hero_y + 14 * mm
    canvas.setStrokeColor(ORANGE)
    canvas.setDash(4, 3)
    canvas.setLineWidth(1.2)
    path = canvas.beginPath()
    path.moveTo(zx, zy)
    path.lineTo(zx + 56 * mm, zy + 2 * mm)
    path.lineTo(zx + 61 * mm, zy + 45 * mm)
    path.lineTo(zx + 5 * mm, zy + 48 * mm)
    path.close()
    canvas.drawPath(path, stroke=1, fill=0)
    canvas.setDash()

    canvas.setFillColor(ORANGE)
    canvas.setFont(FONT_SANS_BOLD, 6.8)
    canvas.drawString(zx + 1 * mm, zy - 4.5 * mm, "RESTRICTED ZONE · YOLO26 + BYTETRACK")

    # Person & Helmet indicator pills
    canvas.setFillColor(colors.HexColor("#f8fafc"))
    canvas.rect(zx + 21 * mm, zy + 41 * mm, 14.5 * mm, 4.5 * mm, stroke=0, fill=1)
    canvas.setFillColor(NAVY)
    canvas.setFont(FONT_SANS_BOLD, 6.2)
    canvas.drawString(zx + 22.5 * mm, zy + 42.3 * mm, "PERSON")

    canvas.setFillColor(ORANGE)
    canvas.rect(zx + 44 * mm, zy + 36 * mm, 13.5 * mm, 4.5 * mm, stroke=0, fill=1)
    canvas.setFillColor(colors.white)
    canvas.drawString(zx + 45.5 * mm, zy + 37.3 * mm, "HELMET")

    # Corner brackets for person bounding box
    canvas.setStrokeColor(colors.white)
    canvas.setLineWidth(1.4)
    bx, by, bw, bh = zx + 21 * mm, zy + 6 * mm, 21 * mm, 34 * mm
    clen = 3.5 * mm
    for (x0, y0, dx, dy) in [
        (bx, by, clen, clen),
        (bx + bw, by, -clen, clen),
        (bx, by + bh, clen, -clen),
        (bx + bw, by + bh, -clen, -clen),
    ]:
        canvas.line(x0, y0, x0 + dx, y0)
        canvas.line(x0, y0, x0, y0 + dy)

    # Head/helmet sub-box
    canvas.setStrokeColor(ORANGE)
    hx, hy, hw, hh = bx + 5 * mm, by + 23 * mm, 11 * mm, 9 * mm
    for (x0, y0, dx, dy) in [
        (hx, hy, 2 * mm, 2 * mm),
        (hx + hw, hy, -2 * mm, 2 * mm),
        (hx, hy + hh, 2 * mm, -2 * mm),
        (hx + hw, hy + hh, -2 * mm, -2 * mm),
    ]:
        canvas.line(x0, y0, x0 + dx, y0)
        canvas.line(x0, y0, x0, y0 + dy)

    canvas.restoreState()


def draw_interior_chrome(canvas, doc) -> None:
    width, height = A4
    canvas.saveState()

    # Top navy header bar with orange left accent
    bar_h = 10 * mm
    canvas.setFillColor(NAVY)
    canvas.rect(0, height - bar_h, width, bar_h, stroke=0, fill=1)
    canvas.setFillColor(ORANGE)
    canvas.rect(0, height - bar_h, 28 * mm, bar_h, stroke=0, fill=1)

    canvas.setFillColor(colors.white)
    canvas.setFont(FONT_SANS_BOLD, 8)
    canvas.drawString(18 * mm, height - 6.6 * mm, "MECAINTELLIGENCE")
    canvas.setFillColor(colors.HexColor("#cbd5e1"))
    canvas.setFont(FONT_SANS, 7.6)
    canvas.drawRightString(
        width - 18 * mm,
        height - 6.6 * mm,
        "Project report · YOLO26 & Live Operations Center · 1 December 2026",
    )

    # Bottom footer line + page number
    canvas.setStrokeColor(BORDER)
    canvas.setLineWidth(0.5)
    canvas.line(18 * mm, 16 * mm, width - 18 * mm, 16 * mm)

    canvas.setFillColor(MUTED)
    canvas.setFont(FONT_SANS, 7.6)
    canvas.drawString(18 * mm, 11.5 * mm, "Team Blue Forge · IEEE IAS Challenge – TSYP14, Phase 2")
    canvas.setFillColor(NAVY)
    canvas.setFont(FONT_SANS_BOLD, 8)
    canvas.drawRightString(width - 18 * mm, 11.5 * mm, str(doc.page))

    canvas.restoreState()


def build_cover_story(evidence_note: str, styles: dict[str, ParagraphStyle]) -> list:
    story: list = [Spacer(1, 132 * mm)]

    meta_rows = [
        [
            Table(
                [[Paragraph("TEAM", styles["meta_label"])], [Paragraph("Blue Forge", styles["meta_val"])]],
                colWidths=[82 * mm],
            ),
            Table(
                [[Paragraph("DATE", styles["meta_label"])], [Paragraph("1 December 2026", styles["meta_val"])]],
                colWidths=[82 * mm],
            ),
        ],
        [
            Table(
                [
                    [Paragraph("CHALLENGE", styles["meta_label"])],
                    [Paragraph("IEEE IAS Challenge – TSYP14, Phase 2", styles["meta_val"])],
                ],
                colWidths=[82 * mm],
            ),
            Table(
                [
                    [Paragraph("REVIEWED BRANCH / PR", styles["meta_label"])],
                    [Paragraph("feat/yolo26-realtime-dashboard (PR #1)", styles["meta_val"])],
                ],
                colWidths=[82 * mm],
            ),
        ],
        [
            Table(
                [
                    [Paragraph("DETECTION ENGINE", styles["meta_label"])],
                    [Paragraph("Ultralytics YOLO26n + ByteTrack", styles["meta_val"])],
                ],
                colWidths=[82 * mm],
            ),
            Table(
                [
                    [Paragraph("PROJECT STATUS", styles["meta_label"])],
                    [Paragraph("Functional Proof of Concept (18 tests passing)", styles["meta_val"])],
                ],
                colWidths=[82 * mm],
            ),
        ],
    ]
    meta_tbl = Table(meta_rows, colWidths=[87 * mm, 87 * mm])
    meta_tbl.setStyle(
        TableStyle(
            [
                ("LINEBELOW", (0, 0), (-1, 1), 0.5, BORDER),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    story.append(meta_tbl)
    story.append(Spacer(1, 10 * mm))
    if evidence_note:
        story.append(make_callout(evidence_note, styles))
    story.append(NextPageTemplate("Interior"))
    story.append(PageBreak())
    return story


def markdown_to_story(markdown_text: str, styles: dict[str, ParagraphStyle]) -> list:
    lines = markdown_text.splitlines()
    evidence_note = ""
    start_idx = 0

    # Extract cover evidence quote and skip cover-duplicated header lines up to Executive summary
    for idx, raw in enumerate(lines):
        s = raw.strip()
        if s.startswith("> **Evidence and status note."):
            evidence_note = s.lstrip("> ").strip()
        if s == "## Executive summary":
            start_idx = idx
            break

    story = build_cover_story(evidence_note, styles)
    paragraph_lines: list[str] = []
    current_subsection = ""
    i = start_idx

    def flush_paragraph() -> None:
        if paragraph_lines:
            story.append(Paragraph(inline_markup(" ".join(paragraph_lines)), styles["body"]))
            paragraph_lines.clear()

    while i < len(lines):
        raw = lines[i]
        stripped = raw.strip()

        if not stripped:
            flush_paragraph()
            i += 1
            continue

        if stripped.startswith("```"):
            flush_paragraph()
            code_lines = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith("```"):
                code_lines.append(lines[i])
                i += 1
            story.append(make_code_block("\n".join(code_lines), styles))
            i += 1
            continue

        if stripped.startswith("|"):
            flush_paragraph()
            table_rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                row = split_table_row(lines[i])
                if not all(set(cell) <= {"-", ":", " "} for cell in row):
                    table_rows.append(row)
                i += 1
            if table_rows:
                story.append(make_table(table_rows, styles))
            continue

        if stripped.startswith("## "):
            flush_paragraph()
            title = stripped[3:].strip()
            current_subsection = title
            story.append(make_section_header(title, styles))
            if title == "Executive summary":
                story.append(make_kpi_strip(styles))
            i += 1
            continue

        if stripped.startswith("### "):
            flush_paragraph()
            current_subsection = stripped[4:].strip()
            story.append(Paragraph(inline_markup(current_subsection), styles["h2"]))
            i += 1
            continue

        if stripped.startswith(">"):
            flush_paragraph()
            quote = stripped.lstrip("> ").strip()
            story.append(make_callout(quote, styles))
            i += 1
            continue

        if stripped.startswith("- "):
            flush_paragraph()
            item_text = stripped[2:].strip()
            if current_subsection.startswith("7.1"):
                story.append(make_status_row("DONE", item_text, styles, done=True))
            elif current_subsection.startswith("7.2"):
                story.append(make_status_row("OPEN", item_text, styles, done=False))
            else:
                story.append(Paragraph("&#8226; " + inline_markup(item_text), styles["bullet"]))
            i += 1
            continue

        if re.match(r"^\d+\.\s", stripped):
            flush_paragraph()
            story.append(Paragraph(inline_markup(stripped), styles["bullet"]))
            i += 1
            continue

        paragraph_lines.append(stripped)
        i += 1

    flush_paragraph()
    return story


def main() -> None:
    register_fonts()
    styles = make_styles()
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)

    width, height = A4
    doc = BaseDocTemplate(
        str(OUTPUT),
        pagesize=A4,
        title="MecaIntelligence Project Report",
        author="Blue Forge",
        subject="Intelligent Industrial Safety Monitoring System — Technical Report",
    )

    cover_frame = Frame(18 * mm, 16 * mm, width - 36 * mm, height - 32 * mm, id="cover")
    body_frame = Frame(18 * mm, 21 * mm, width - 36 * mm, height - 37 * mm, id="body")
    doc.addPageTemplates(
        [
            PageTemplate(id="Cover", frames=[cover_frame], onPage=draw_cover_page),
            PageTemplate(id="Interior", frames=[body_frame], onPage=draw_interior_chrome),
        ]
    )

    story = markdown_to_story(SOURCE.read_text(encoding="utf-8"), styles)
    doc.build(story)
    print(f"Generated {OUTPUT} ({OUTPUT.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
