#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build client PDF: plain-language setup & test guide (no technical jargon)."""
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
    PageBreak,
)

OUT = Path(__file__).resolve().parent / "Property_Intercompany_Setup_and_Test_Guide.pdf"

PAGE_W = A4[0] - 3.6 * cm  # left + right margin 1.8 cm each


def build_styles():
    styles = getSampleStyleSheet()
    return {
        "title": ParagraphStyle(
            "DocTitle", parent=styles["Title"], fontSize=15, spaceAfter=8, leading=18,
        ),
        "h1": ParagraphStyle(
            "H1", parent=styles["Heading1"], fontSize=11.5, spaceBefore=10, spaceAfter=5,
        ),
        "h2": ParagraphStyle(
            "H2", parent=styles["Heading2"], fontSize=10.5, spaceBefore=7, spaceAfter=3,
        ),
        "body": ParagraphStyle(
            "Body", parent=styles["Normal"], fontSize=10, leading=13, spaceAfter=4,
        ),
        "note": ParagraphStyle(
            "Note", parent=styles["Normal"], fontSize=9.5, leading=12.5,
            backColor=colors.HexColor("#FFF8E1"), borderPadding=6,
            spaceBefore=4, spaceAfter=7,
        ),
        "cell": ParagraphStyle(
            "Cell", parent=styles["Normal"], fontSize=8.5, leading=11, alignment=TA_LEFT,
        ),
        "cell_hdr": ParagraphStyle(
            "CellHdr", parent=styles["Normal"], fontSize=8.5, leading=11,
            textColor=colors.whitesmoke, fontName="Helvetica-Bold",
        ),
        "cell_label": ParagraphStyle(
            "CellLabel", parent=styles["Normal"], fontSize=8.5, leading=11,
            textColor=colors.HexColor("#1a1a1a"), fontName="Helvetica-Bold",
        ),
        "flow_title": ParagraphStyle(
            "FlowTitle", parent=styles["Normal"], fontSize=9.5, leading=12,
            fontName="Helvetica-Bold", spaceBefore=2, spaceAfter=2,
        ),
        "foot": ParagraphStyle(
            "Foot", parent=styles["Normal"], fontSize=8, leading=10, textColor=colors.grey,
        ),
    }


def P(text, style):
    return Paragraph(text.replace("\n", "<br/>"), style)


def _para_table(rows, col_widths, st, header_color="#4472C4"):
    data = []
    for r_idx, row in enumerate(rows):
        style = st["cell_hdr"] if r_idx == 0 else st["cell"]
        data.append([P(str(cell), style) for cell in row])
    tbl = Table(data, colWidths=col_widths, repeatRows=1)
    tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(header_color)),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F5F5F5")]),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    return tbl


def _flow_block(st, title, company, debit, credit, who_creates, tint, label_bg="#C5D9E8"):
    inner = [
        [P("Which company", st["cell_label"]), P(company, st["cell"])],
        [P("Debit account (meaning)", st["cell_label"]), P(debit, st["cell"])],
        [P("Credit account (meaning)", st["cell_label"]), P(credit, st["cell"])],
        [P("Who creates this entry", st["cell_label"]), P(who_creates, st["cell"])],
    ]
    tbl = Table(inner, colWidths=[3.2 * cm, PAGE_W - 3.2 * cm])
    tbl.setStyle(TableStyle([
        ("BACKGROUND", (1, 0), (1, -1), colors.HexColor(tint)),
        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor(label_bg)),
        ("TEXTCOLOR", (0, 0), (0, -1), colors.HexColor("#1a1a1a")),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#999999")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    return [P(title, st["flow_title"]), tbl, Spacer(1, 6)]


def main():
    st = build_styles()
    doc = SimpleDocTemplate(
        str(OUT),
        pagesize=A4,
        rightMargin=1.8 * cm,
        leftMargin=1.8 * cm,
        topMargin=1.5 * cm,
        bottomMargin=1.5 * cm,
        title="Property rent — intercompany setup and testing",
    )
    story = []

    story.append(P("Property rent — setup and testing guide", st["title"]))
    story.append(P(
        "This guide is for business users and finance staff. "
        "It describes <b>what should happen</b> when you raise a tenant rent invoice "
        "and when the tenant pays, across <b>Al Harees</b>, <b>Marina</b>, and <b>Lamarina</b>. "
        "It follows the same logic as your agreed design in the Excel file "
        "<i>Configuration Property mangment.xlsx</i>.",
        st["body"],
    ))
    story.append(P(
        "<b>Entry you do as usual</b> — the normal invoice and payment you already know.<br/>"
        "<b>Extra automatic entry</b> — an additional journal the system creates for you "
        "so the other company’s books stay in line.",
        st["note"],
    ))

    story.append(P("1. The three companies — who does what", st["h1"]))
    c1_w = PAGE_W * 0.08
    c2_w = PAGE_W * 0.55
    c3_w = PAGE_W - c1_w - c2_w
    story.append(_para_table([
        ["", "What happens here", "Name in the system (example)"],
        ["1", "Tenant invoices and payments are entered here", "Al Harees"],
        ["2", "An extra journal is added when the invoice is confirmed", "Marina"],
        ["3", "An extra journal is added when the invoice is confirmed", "Lamarina"],
    ], [c1_w, c2_w, c3_w], st))
    story.append(P(
        "Day to day: work in <b>Al Harees</b> when invoicing and collecting rent. "
        "To <i>see</i> what was recorded in Marina or Lamarina, switch company at the top "
        "or use the links on the invoice and payment screens.",
        st["body"],
    ))

    story.append(P("2. What the accounts should do (same as your Excel)", st["h1"]))
    story.append(P("When you confirm a rent invoice", st["h2"]))
    story.extend(_flow_block(
        st,
        "A) Entry you do as usual — only in Al Harees",
        "Al Harees",
        "Tenant balance (Marina property) or tenant balance (Lamarina property)",
        "Rents under collection — Marina or Lamarina (as on your chart)",
        "Your usual rent invoice (standard accounting)",
        "#E8F4FC",
        label_bg="#B8D4EC",
    ))
    story.extend(_flow_block(
        st,
        "B) Extra automatic entry — in Marina OR Lamarina (depending on the property)",
        "Marina or Lamarina",
        "Rents under collection — for Al Harees",
        "Revenue",
        "Created automatically when the invoice is confirmed",
        "#E2F0D9",
        label_bg="#B8D4B0",
    ))

    story.append(P("When you record that the tenant has paid", st["h2"]))
    story.extend(_flow_block(
        st,
        "A) Entry you do as usual — only in Al Harees",
        "Al Harees",
        "Bank",
        "Tenant balance (Marina or Lamarina property)",
        "When you record the payment in the usual way",
        "#E8F4FC",
        label_bg="#B8D4EC",
    ))
    story.extend(_flow_block(
        st,
        "B) Extra automatic entry — only in Al Harees",
        "Al Harees",
        "Rents under collection — Marina or Lamarina",
        "Related party — Marina or Lamarina",
        "Created automatically when the payment is completed",
        "#E2F0D9",
        label_bg="#B8D4B0",
    ))
    story.append(P(
        "When the tenant pays, <b>Marina and Lamarina do not get another automatic entry</b> — "
        "only Al Harees gets the extra line. This matches your Excel design.",
        st["body"],
    ))

    story.append(PageBreak())

    story.append(P("3. One-time setup (for your accountant)", st["h1"]))
    story.append(P(
        "These screens are under <b>Accounting → Configuration → Intercompany journals</b>. "
        "You normally set them up once, then only check them if accounts change.",
        st["body"],
    ))

    story.append(P("3.1 General settings — Al Harees", st["h2"]))
    story.append(_para_table([
        ["What to set", "Typical choice"],
        ["Main company", "Al Harees"],
        ["Post automatic entries right away", "Yes"],
        ["If invoice or payment is cancelled", "Put linked automatic entries back to draft, or reverse them"],
        ["Journal used for payment-related automatic entries", "Al Harees miscellaneous journal"],
    ], [6 * cm, PAGE_W - 6 * cm], st, header_color="#4472C4"))

    story.append(Spacer(1, 6))
    story.append(P("3.2 Link to Marina (Excel tab: Company 1 and 2)", st["h2"]))
    story.append(P(
        "On the link form, some accounts belong to <b>Marina</b> (used when the invoice is confirmed). "
        "Others belong to <b>Al Harees</b> (used only when the tenant pays). "
        "The labels on screen tell you which company each account is in.",
        st["note"],
    ))

    fld_w = 6.5 * cm
    val_w = PAGE_W - fld_w
    story.append(_para_table([
        ["On-screen field", "What to choose (business meaning)"],
        ["Name", "e.g. Al Harees with Marina"],
        ["Linked company", "Marina"],
        ["Journal in Marina for automatic invoice entry", "Marina miscellaneous journal"],
        ["Create entry when rent invoice is confirmed", "Yes"],
        ["Amount", "Full invoice amount"],
        [
            "Rents under collection — Marina company",
            "The Marina account that means “rent collected on behalf of Al Harees”",
        ],
        ["Revenue — Marina company", "Marina revenue account"],
        ["Create entry when payment is received", "Yes (if you use this in Excel)"],
        [
            "Rents under collection — Al Harees company",
            "The Al Harees account that means “Marina segment collection”",
        ],
        [
            "Related party — Al Harees company",
            "The Al Harees account that means “balance with Marina”",
        ],
    ], [fld_w, val_w], st))

    story.append(Spacer(1, 6))
    story.append(P("3.3 Link to Lamarina (Excel tab: Company 1 and 3)", st["h2"]))
    story.append(P(
        "Same idea as Marina, but linked company = <b>Lamarina</b> and accounts use "
        "Lamarina wording on the Lamarina side and Lamarina-related accounts on the Al Harees side.",
        st["body"],
    ))
    story.append(P(
        "Each rent contract (tenancy) must say whether it follows the <b>Marina</b> link "
        "or the <b>Lamarina</b> link, so the system knows where to post the automatic invoice entry.",
        st["body"],
    ))

    story.append(PageBreak())

    story.append(P("4. Quick reference — which accounts on which action", st["h1"]))
    story.append(_para_table([
        ["Action", "Company", "Debit (meaning)", "Credit (meaning)"],
        [
            "Rent invoice confirmed",
            "Marina or Lamarina",
            "Rent under collection for Al Harees",
            "Revenue",
        ],
        [
            "Tenant payment recorded",
            "Al Harees",
            "Rent under collection for Marina/Lamarina",
            "Related party for Marina/Lamarina",
        ],
    ], [3.2 * cm, 3 * cm, PAGE_W / 2 - 3.1 * cm, PAGE_W / 2 - 3.1 * cm], st, header_color="#548235"))

    story.append(Spacer(1, 10))
    story.append(P("5. How to test (before go-live)", st["h1"]))
    story.append(P("Test with a Marina property", st["h2"]))
    story.append(P(
        "1. Select <b>Al Harees</b> at the top of the screen.<br/>"
        "2. Open a rent contract linked to <b>Marina</b>.<br/>"
        "3. Confirm a rent invoice.<br/>"
        "4. On the invoice, open <b>Intercompany JE</b> — you should see one extra entry in "
        "<b>Marina</b>: collection for Al Harees (debit), revenue (credit).<br/>"
        "5. Record the tenant payment.<br/>"
        "6. On the payment, open <b>Unified entry</b> — you should see one extra entry in "
        "<b>Al Harees</b>: collection for Marina (debit), related party Marina (credit).",
        st["body"],
    ))
    story.append(P("Test with a Lamarina property", st["h2"]))
    story.append(P(
        "Repeat the same steps with a contract linked to <b>Lamarina</b>. "
        "The automatic invoice entry should appear in <b>Lamarina</b> instead of Marina.",
        st["body"],
    ))

    story.append(Spacer(1, 8))
    story.append(P(
        "Use your real account names and codes from your chart of accounts; "
        "the descriptions above explain the role of each account, not the code number.",
        st["foot"],
    ))

    doc.build(story)
    print("Wrote", OUT)


if __name__ == "__main__":
    main()