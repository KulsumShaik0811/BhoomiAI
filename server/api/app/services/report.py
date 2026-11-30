"""PDF soil report (reportlab). Built from the rule-based analysis plus the ML recommendations."""

import io
from datetime import datetime, timezone

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

GREEN = colors.HexColor("#1f5c3a")
SOFT = colors.HexColor("#e5f2e9")
LINE = colors.HexColor("#d9d4c4")
MUTED = colors.HexColor("#66726a")


def _safe(text: object) -> str:
    """The built-in PDF fonts only cover Latin-1; replace anything else instead of failing."""
    s = str(text if text is not None else "")
    s = s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return s.encode("latin-1", "replace").decode("latin-1")


def _pct(p: float) -> str:
    return f"{round(p * 100)}%"


def _title(s: str) -> str:
    return s[:1].upper() + s[1:] if s else s


def build_report_pdf(
    *,
    analysis: dict,
    lab: dict,
    prediction: dict | None,
    photo_jpeg: bytes | None,
    heatmap_jpeg: bytes | None = None,
    field_name: str | None,
    user_name: str,
    crop: str | None,
    created_at: datetime | None = None,
) -> bytes:
    styles = getSampleStyleSheet()
    body = ParagraphStyle("body", parent=styles["BodyText"], fontSize=10, leading=14, alignment=TA_LEFT)
    small = ParagraphStyle("small", parent=body, fontSize=8.5, leading=11, textColor=MUTED)
    h1 = ParagraphStyle("h1", parent=styles["Title"], fontSize=20, textColor=GREEN, alignment=TA_LEFT, spaceAfter=2)
    h2 = ParagraphStyle("h2", parent=styles["Heading2"], fontSize=13, textColor=GREEN, spaceBefore=12, spaceAfter=4)

    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=16 * mm,
        title="BhoomiAI soil report", author="BhoomiAI",
    )
    story: list = []

    when = (created_at or datetime.now(timezone.utc)).strftime("%d %b %Y")
    story.append(Paragraph("BhoomiAI Soil Report", h1))
    story.append(Paragraph(_safe(f"{field_name or 'Soil test'}  |  {when}"), small))
    story.append(Spacer(1, 8))

    # Photo next to the score
    big = ParagraphStyle("big", parent=body, fontSize=32, leading=38, textColor=GREEN)
    score_cell = [
        Paragraph(f"<b>{int(analysis['health_score'])}</b><font size=13 color='#66726a'> /100</font>", big),
        Paragraph(f"<b>Soil health: {_safe(analysis['health_label'])}</b>", ParagraphStyle("lbl", parent=body, fontSize=12, leading=16)),
    ]
    if photo_jpeg:
        img = Image(io.BytesIO(photo_jpeg))
        max_w, max_h = 70 * mm, 55 * mm
        scale = min(max_w / img.imageWidth, max_h / img.imageHeight)
        img.drawWidth, img.drawHeight = img.imageWidth * scale, img.imageHeight * scale
        head = Table([[img, score_cell]], colWidths=[75 * mm, None])
    else:
        head = Table([[score_cell]])
    head.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
    story.append(head)

    if heatmap_jpeg:
        heat = Image(io.BytesIO(heatmap_jpeg))
        scale = min(70 * mm / heat.imageWidth, 55 * mm / heat.imageHeight)
        heat.drawWidth, heat.drawHeight = heat.imageWidth * scale, heat.imageHeight * scale
        caption = Paragraph(
            "<b>What the soil-photo model looked at</b><br/>Warmer colours mark the areas that most influenced "
            "its soil-type answer. This shows where the model looked; it does not prove the answer is right.", small)
        row = Table([[heat, caption]], colWidths=[75 * mm, None])
        row.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
        story.append(Spacer(1, 6))
        story.append(row)

    # Lab values and ratings
    story.append(Paragraph("Lab values and ratings", h2))
    rows = [["Reading", "Value", "Rating"]]
    for r in analysis["ratings"]:
        unit = f" {r['unit']}" if r.get("unit") else ""
        rows.append([_safe(r["label"]), _safe(f"{r['value']}{unit}"), _safe(r["level_label"])])
    rows.append(["Moisture", _safe(f"{lab['moisture']} %"), "-"])
    table = Table(rows, colWidths=[70 * mm, 50 * mm, 54 * mm], repeatRows=1, hAlign="LEFT")
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), SOFT), ("TEXTCOLOR", (0, 0), (-1, 0), GREEN),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"), ("FONTSIZE", (0, 0), (-1, -1), 10),
        ("GRID", (0, 0), (-1, -1), 0.4, LINE), ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(table)

    story.append(Paragraph("What to do", h2))
    for a in analysis["actions"]:
        story.append(Paragraph(f"&bull; {_safe(a)}", body))

    # ML recommendations
    story.append(Paragraph("Crop and fertilizer suggestions (machine learning)", h2))
    if not prediction or not prediction.get("available"):
        reason = (prediction or {}).get("reason") or "The recommendation models are not trained yet."
        story.append(Paragraph(_safe(reason), body))
    else:
        soil = prediction.get("soil") or {}
        if soil.get("top"):
            t = soil["top"][0]
            note = "" if soil.get("recognised") else " (not matched to a known soil type, so it was not used)"
            story.append(Paragraph(_safe(f"Soil type from photo: {_title(t['soil'])} ({_pct(t['probability'])}){note}"), body))
        else:
            story.append(Paragraph("No usable soil photo, so suggestions use the lab values only.", body))

        crops = prediction.get("crops") or {}
        if crops.get("available"):
            line = ", ".join(f"{_title(c['crop'])} {_pct(c['probability'])}" for c in crops["top"])
            story.append(Paragraph(f"<b>Best-suited crops:</b> {_safe(line)}", body))

        fert = prediction.get("fertilizer") or {}
        label = f"Fertilizer options for {_safe(_title(crop))}" if crop else "Fertilizer options (no crop selected)"
        if fert.get("available"):
            line = ", ".join(f"{f['fertilizer']} {_pct(f['probability'])}" for f in fert["top"])
            story.append(Paragraph(f"<b>{label}:</b> {_safe(line)}", body))
        elif fert.get("reason"):
            story.append(Paragraph(_safe(fert["reason"]), body))

        for w in prediction.get("consistency") or []:
            text = w["message"] if isinstance(w, dict) else w
            story.append(Paragraph(f"<font color='#b45309'><b>Check:</b></font> {_safe(text)}", body))

        for n in [*(crops.get("notes") or []), *(fert.get("notes") or [])]:
            story.append(Paragraph(_safe(f"Note: {n}"), small))

    story.append(Spacer(1, 14))
    story.append(Paragraph(
        "Ratings follow standard soil health card ranges. Crop and fertilizer suggestions come from models trained on "
        "small public datasets and are indicative only. Where they disagree with the ratings above, follow the ratings "
        "and confirm with your local agriculture office before applying fertilizer.", small))

    doc.build(story)
    return buf.getvalue()
