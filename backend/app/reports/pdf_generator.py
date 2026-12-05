import io
from typing import Any, List
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def _currency(val: float) -> str:
    return f"Rs. {val:,.2f}"


def generate_invoice_pdf(
    farm: Any,
    invoice: Any,
    party_name: str,
    party_phone: str,
    party_address: str,
    line_items: List[dict[str, Any]],
) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=16 * mm, rightMargin=16 * mm, topMargin=14 * mm, bottomMargin=14 * mm)
    styles = getSampleStyleSheet()
    elements = []

    title_map = {
        "sale_invoice": "TAX / SALES INVOICE" if (farm and farm.gst_enabled) else "SALES INVOICE",
        "customer_receipt": "CUSTOMER PAYMENT RECEIPT",
        "purchase_bill": "GOAT PURCHASE BILL",
        "expense_receipt": "FARM EXPENSE RECEIPT",
    }
    doc_title = title_map.get(invoice.invoice_type, "INVOICE")

    farm_name = farm.name if farm else "Goat Farm CRM & ERP"
    farm_addr = ", ".join(filter(None, [farm.address, farm.city, farm.state])) if farm else ""
    farm_contact = f"Phone: {farm.phone or '-'} | Email: {farm.email or '-'}" if farm else ""
    gst_line = f"GSTIN: {farm.gstin}" if (farm and farm.gst_enabled and farm.gstin) else ""

    elements.append(Paragraph(f"<b>{farm_name}</b>", styles["Title"]))
    if farm_addr:
        elements.append(Paragraph(farm_addr, styles["Normal"]))
    if farm_contact:
        elements.append(Paragraph(farm_contact, styles["Normal"]))
    if gst_line:
        elements.append(Paragraph(gst_line, styles["Normal"]))
    elements.append(Spacer(1, 8))

    elements.append(Paragraph(f"<b>{doc_title}</b>", styles["Heading2"]))

    meta_data = [
        ["Document No:", invoice.invoice_number, "Date:", str(invoice.invoice_date)],
        ["Financial Year:", invoice.financial_year, "Status:", invoice.payment_status],
        ["Party Name:", party_name or "-", "Phone:", party_phone or "-"],
        ["Address:", party_address or "-", "", ""],
    ]
    meta_table = Table(meta_data, colWidths=[30 * mm, 65 * mm, 25 * mm, 55 * mm])
    meta_table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    elements.append(meta_table)
    elements.append(Spacer(1, 10))

    table_data = [["#", "Description", "Weight (kg)", "Rate", "Amount"]]
    for idx, item in enumerate(line_items, start=1):
        table_data.append(
            [
                str(idx),
                str(item.get("description", "")),
                f"{item.get('weight_kg', 0.0):.2f}",
                _currency(float(item.get("unit_price", 0.0))),
                _currency(float(item.get("line_total", 0.0))),
            ]
        )

    item_table = Table(table_data, colWidths=[12 * mm, 82 * mm, 24 * mm, 28 * mm, 32 * mm])
    item_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#14532d")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                ("ALIGN", (2, 1), (-1, -1), "RIGHT"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
            ]
        )
    )
    elements.append(item_table)
    elements.append(Spacer(1, 10))

    totals_data = [
        ["Subtotal", _currency(invoice.subtotal)],
        ["Discount", _currency(invoice.discount)],
        ["Additional / Transport Charges", _currency(invoice.additional_charges)],
    ]
    if invoice.gst_amount > 0 or (farm and farm.gst_enabled):
        totals_data.append([f"GST ({invoice.gst_rate:.1f}%)", _currency(invoice.gst_amount)])
    totals_data.extend(
        [
            ["Grand Total", _currency(invoice.grand_total)],
            ["Amount Paid / Advance", _currency(invoice.amount_paid)],
            ["Balance Due", _currency(invoice.balance_due)],
        ]
    )

    totals_table = Table(totals_data, colWidths=[128 * mm, 50 * mm])
    totals_table.setStyle(
        TableStyle(
            [
                ("FONTSIZE", (0, 0), (-1, -1), 9.5),
                ("ALIGN", (0, 0), (-1, -1), "RIGHT"),
                ("FONTNAME", (0, -3), (-1, -1), "Helvetica-Bold"),
                ("LINEABOVE", (0, -3), (-1, -3), 1, colors.HexColor("#14532d")),
                ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#ecfdf5")),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    elements.append(totals_table)

    if invoice.notes:
        elements.append(Spacer(1, 12))
        elements.append(Paragraph(f"<b>Notes:</b> {invoice.notes}", styles["Normal"]))

    elements.append(Spacer(1, 18))
    elements.append(Paragraph("Thank you for your business! Generated by Goat Farm CRM & ERP.", styles["Italic"]))

    doc.build(elements)
    buf.seek(0)
    return buf.read()


def generate_report_pdf(title: str, subtitle: str, columns: List[str], rows: List[List[Any]]) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=12 * mm, rightMargin=12 * mm, topMargin=12 * mm, bottomMargin=12 * mm)
    styles = getSampleStyleSheet()
    elements = [
        Paragraph(f"<b>{title}</b>", styles["Title"]),
        Paragraph(subtitle, styles["Normal"]),
        Spacer(1, 10),
    ]

    data = [columns] + [[str(cell) for cell in r] for r in rows]
    col_width = (186 * mm) / max(1, len(columns))
    tbl = Table(data, colWidths=[col_width] * len(columns), repeatRows=1)
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#14532d")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
            ]
        )
    )
    elements.append(tbl)
    doc.build(elements)
    buf.seek(0)
    return buf.read()
