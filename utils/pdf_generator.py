from pathlib import Path
from datetime import datetime

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak

from utils.formatting import format_inr


def generate_pdf(output_path: Path, title: str, period_start: str, period_end: str,
                 summary: dict, transactions: list[dict], extra_sections: list[list] | None = None) -> Path:
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(str(output_path), pagesize=A4,
                            rightMargin=16*mm, leftMargin=16*mm,
                            topMargin=18*mm, bottomMargin=16*mm)
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="PocketTitle", parent=styles["Title"], textColor=colors.HexColor("#12372A"),
                              fontSize=20, spaceAfter=8))
    styles.add(ParagraphStyle(name="Section", parent=styles["Heading2"], textColor=colors.HexColor("#12372A"),
                              fontSize=12, spaceBefore=10, spaceAfter=6))

    story = [
        Paragraph("PocketLedger", styles["PocketTitle"]),
        Paragraph(title, styles["Heading1"]),
        Paragraph(f"Reporting period: {period_start} to {period_end}", styles["Normal"]),
        Paragraph(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", styles["Normal"]),
        Spacer(1, 8),
        Paragraph("Financial Summary", styles["Section"]),
    ]
    summary_rows = [["Metric", "Amount"]]
    labels = [
        ("Opening balance", "opening_paise"),
        ("Total income", "income_paise"),
        ("Total expenditure", "expense_paise"),
        ("Personal expenditure", "personal_expense_paise"),
        ("Shared expenditure", "shared_expense_paise"),
        ("Amount receivable", "receivable_paise"),
        ("Amount payable", "payable_paise"),
        ("Closing balance", "closing_paise"),
    ]
    for label, key in labels:
        summary_rows.append([label, format_inr(summary.get(key, 0))])
    table = Table(summary_rows, colWidths=[120*mm, 45*mm], repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,0), colors.HexColor("#12372A")),
        ("TEXTCOLOR", (0,0), (-1,0), colors.white),
        ("FONTNAME", (0,0), (-1,0), "Helvetica-Bold"),
        ("GRID", (0,0), (-1,-1), 0.25, colors.HexColor("#CBD5D1")),
        ("ROWBACKGROUNDS", (0,1), (-1,-1), [colors.white, colors.HexColor("#F3F6F5")]),
        ("ALIGN", (1,1), (1,-1), "RIGHT"),
        ("BOTTOMPADDING", (0,0), (-1,-1), 6),
        ("TOPPADDING", (0,0), (-1,-1), 6),
    ]))
    story += [table, Spacer(1, 10), Paragraph("Transaction Details", styles["Section"])]
    tx_rows = [["Date", "ID", "Description", "Category", "Type", "Amount"]]
    for tx in transactions:
        tx_rows.append([
            str(tx.get("transaction_date", "")),
            str(tx.get("id", "")),
            str(tx.get("title", ""))[:38],
            str(tx.get("category", "")),
            str(tx.get("expense_type", tx.get("transaction_type", ""))),
            format_inr(tx.get("amount_paise", 0)),
        ])
    tx_table = Table(tx_rows, colWidths=[22*mm, 10*mm, 52*mm, 30*mm, 22*mm, 28*mm], repeatRows=1)
    tx_table.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,0), colors.HexColor("#234E40")),
        ("TEXTCOLOR", (0,0), (-1,0), colors.white),
        ("FONTNAME", (0,0), (-1,0), "Helvetica-Bold"),
        ("FONTNAME", (0,1), (-1,-1), "Helvetica"),
        ("FONTSIZE", (0,0), (-1,-1), 8),
        ("GRID", (0,0), (-1,-1), 0.25, colors.HexColor("#CBD5D1")),
        ("ALIGN", (5,1), (5,-1), "RIGHT"),
        ("VALIGN", (0,0), (-1,-1), "TOP"),
    ]))
    story.append(tx_table)

    if extra_sections:
        story.append(PageBreak())
        for rows in extra_sections:
            story.append(Table(rows, repeatRows=1))

    def add_page_number(canvas, document):
        canvas.saveState()
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(colors.HexColor("#64748B"))
        canvas.drawString(16*mm, 9*mm, "PocketLedger | Local financial statement")
        canvas.drawRightString(A4[0]-16*mm, 9*mm, f"Page {document.page}")
        canvas.restoreState()

    doc.build(story, onFirstPage=add_page_number, onLaterPages=add_page_number)
    return output_path
