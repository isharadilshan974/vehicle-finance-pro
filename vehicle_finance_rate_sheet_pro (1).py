import streamlit as st
import pandas as pd
from io import BytesIO
from datetime import date, datetime, timedelta
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, KeepTogether
)

# ============================================================
# VEHICLE FINANCE RATE SHEET PRO  v2
#  - 1 year  = LEASE ONLY (no loan)
#  - 2-5 yrs = Lease + Loan (loan term = lease term - 1 year)
#  - Customer Quotation PDF  (no rates / no charges)
#  - Sales Rate Sheet PDF    (internal, full breakdown)
# ============================================================

st.set_page_config(
    page_title="Vehicle Finance Rate Sheet Pro",
    page_icon="🚘",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800;900&display=swap');
html, body, [class*="css"] { font-family: Inter, sans-serif; }
.stApp {
    background: radial-gradient(850px 450px at -5% -5%, rgba(16,185,129,.13), transparent 60%),
                radial-gradient(750px 430px at 105% 0%, rgba(37,99,235,.11), transparent 62%),
                #f4f7fa;
}
.block-container { max-width: 1280px; padding-top: 1.2rem; padding-bottom: 3rem; }
.hero {
    padding: 30px; border-radius: 26px; color: white; margin-bottom: 18px;
    background: linear-gradient(130deg,#06101e,#123653 60%,#087748);
    box-shadow: 0 18px 45px rgba(7,17,31,.18);
}
.hero h1 { font-size: 30px; font-weight: 900; margin: 0; }
.hero p { color: #d0dfeb; margin: 8px 0 0; font-size: 13px; }
.hero .pill {
    display:inline-block; background: rgba(255,255,255,.14); border-radius: 999px;
    padding: 4px 12px; font-size: 11px; font-weight: 700; margin: 12px 6px 0 0;
}
.panel {
    background: white; border: 1px solid #e5eaf0; border-radius: 18px;
    padding: 18px 20px; margin: 6px 0 12px; box-shadow: 0 8px 25px rgba(7,17,31,.04);
}
.panel h3 { margin: 0 0 4px; font-weight: 850; color: #101828; font-size: 17px; }
.muted { color: #667085; font-size: 12px; }
.metric {
    background: white; border: 1px solid #e4e9ef; border-radius: 16px;
    padding: 15px; min-height: 88px; box-shadow: 0 6px 18px rgba(7,17,31,.03);
}
.metric small { color: #667085; font-size: 10px; font-weight: 800; letter-spacing:.04em; }
.metric strong { display: block; color: #101828; font-size: 19px; margin-top: 6px; }
.lease-box { background: #effcf6; border: 1px solid #bce9d2; border-radius: 15px; padding: 14px; }
.loan-box { background: #f1f5ff; border: 1px solid #d3dfff; border-radius: 15px; padding: 14px; }
.only-box { background: #fff8e6; border: 1px solid #f6dd9a; border-radius: 15px; padding: 14px; }
.total-box {
    background: linear-gradient(130deg,#06101e,#123653);
    color: white; padding: 22px; border-radius: 18px; text-align: center; margin-top: 12px;
}
.total-box small { color: #cbd8e3; font-weight: 800; }
.total-box strong { display: block; font-size: 31px; margin: 4px 0; }
.plan-card {
    background: white; border: 1px solid #e4e9ef; border-radius: 18px; padding: 16px;
    text-align: center; box-shadow: 0 6px 18px rgba(7,17,31,.04); height: 100%;
}
.plan-card.best { border: 2px solid #087748; background: #f2fcf7; }
.plan-card .yr { font-size: 12px; font-weight: 800; color: #667085; }
.plan-card .amt { font-size: 19px; font-weight: 900; color: #101828; margin: 6px 0 2px; }
.plan-card .tag {
    display:inline-block; background:#087748; color:white; border-radius:999px;
    font-size:10px; font-weight:800; padding:2px 9px; margin-top:6px;
}
.stButton button, .stDownloadButton button { border-radius: 12px; min-height: 46px; font-weight: 800; }
.stDownloadButton button, .stButton button[kind="primary"] {
    background: #07111f !important; color: white !important;
}
[data-testid="stDataFrame"] { background: white; border-radius: 14px; }
button[data-baseweb="tab"] { font-weight: 800; }
@media(max-width:700px) {
    .hero { padding: 20px; }
    .hero h1 { font-size: 23px; }
}
</style>
""", unsafe_allow_html=True)


# ============================================================
# CALCULATIONS
# ============================================================
def money(value):
    return f"Rs. {float(value):,.2f}"


def money0(value):
    return f"Rs. {float(value):,.0f}"


def round_step(value, step):
    if not step:
        return float(value)
    return round(float(value) / step) * step


def monthly_installment(principal, annual_rate, years, method):
    principal = max(0.0, float(principal))
    months = int(years) * 12
    rate = max(0.0, float(annual_rate))
    if principal == 0 or months <= 0:
        return 0.0
    if method == "Flat Rate":
        return (principal + principal * rate / 100 * (months / 12)) / months
    monthly_rate = rate / 100 / 12
    if monthly_rate == 0:
        return principal / months
    factor = (1 + monthly_rate) ** months
    return principal * monthly_rate * factor / (factor - 1)


def make_comparison(vehicle_price, down_payment, insurance, lease_rate, loan_rate,
                    lease_split_pct, document_charge, commission_pct,
                    max_finance_pct, method, rounding, one_year_all_lease):
    base_finance = max(0.0, vehicle_price - down_payment)
    max_finance = vehicle_price * max_finance_pct / 100
    lease_base = min(base_finance, vehicle_price * lease_split_pct / 100)
    loan_base = max(0.0, base_finance - lease_base)
    commission = vehicle_price * commission_pct / 100
    charges = document_charge + commission + insurance
    lease_amount_std = lease_base + charges

    rows = []
    for years in range(1, 6):
        if years == 1:
            # 1 YEAR = LEASE ONLY. No loan component.
            loan_years = 0
            if one_year_all_lease:
                lease_amt = base_finance + charges      # loan portion rolled into lease
            else:
                lease_amt = lease_amount_std            # loan portion dropped
            loan_amt = 0.0
            loan_monthly = 0.0
        else:
            loan_years = years - 1
            lease_amt = lease_amount_std
            loan_amt = loan_base
            loan_monthly = round_step(
                monthly_installment(loan_amt, loan_rate, loan_years, method), rounding)

        lease_monthly = round_step(
            monthly_installment(lease_amt, lease_rate, years, method), rounding)
        total_monthly = lease_monthly + loan_monthly
        lease_total = lease_monthly * years * 12
        loan_total = loan_monthly * loan_years * 12
        rows.append({
            "Years": years,
            "Period": f"{years} Year" if years == 1 else f"{years} Years",
            "Lease Period": f"{years * 12} months",
            "Loan Period": f"{loan_years * 12} months" if loan_years else "N/A (Lease only)",
            "Lease Months": years * 12,
            "Loan Months": loan_years * 12,
            "Lease Installment": lease_monthly,
            "Loan Installment": loan_monthly,
            "Total Monthly": total_monthly,
            "Lease Amount": lease_amt,
            "Loan Amount": loan_amt,
            "Total Repayment": lease_total + loan_total,
            "Financed Principal": lease_amt + loan_amt,
            "Finance Cost": lease_total + loan_total - (lease_amt + loan_amt),
        })
    return pd.DataFrame(rows), {
        "base_finance": base_finance,
        "max_finance": max_finance,
        "lease_base": lease_base,
        "loan_base": loan_base,
        "commission": commission,
        "charges": charges,
        "lease_amount": lease_amount_std,
    }


# ============================================================
# PDF HELPERS
# ============================================================
NAVY = colors.HexColor("#07111f")
GREEN = colors.HexColor("#087748")
PALE_GREEN = colors.HexColor("#eaf8f0")
PALE_BLUE = colors.HexColor("#edf2ff")
PALE_AMBER = colors.HexColor("#fff6dd")
LIGHT = colors.HexColor("#f3f6f9")
GREY = colors.HexColor("#667085")
LINE = colors.HexColor("#dce3ea")


def _styles():
    s = getSampleStyleSheet()
    s.add(ParagraphStyle(name="Sec", parent=s["Heading2"], fontName="Helvetica-Bold",
                         fontSize=11, leading=14, textColor=NAVY, spaceBefore=10, spaceAfter=6))
    s.add(ParagraphStyle(name="Note", parent=s["Normal"], fontSize=7.8, leading=10.5, textColor=GREY))
    s.add(ParagraphStyle(name="Body", parent=s["Normal"], fontSize=9, leading=13, textColor=NAVY))
    s.add(ParagraphStyle(name="Center", parent=s["Normal"], fontSize=8, leading=11,
                         textColor=GREY, alignment=TA_CENTER))
    return s


def _page_decor(company, tagline, contact, title, subtitle, quote_no, internal=False, pagesize=A4):
    W, H = pagesize

    def decorate(canvas, document):
        canvas.saveState()
        band_h = 24 * mm
        canvas.setFillColor(NAVY)
        canvas.rect(0, H - band_h, W, band_h, stroke=0, fill=1)
        canvas.setFillColor(GREEN)
        canvas.rect(0, H - band_h - 1.6 * mm, W, 1.6 * mm, stroke=0, fill=1)
        canvas.setFillColor(colors.white)
        canvas.setFont("Helvetica-Bold", 16)
        canvas.drawString(13 * mm, H - 11 * mm, title)
        canvas.setFont("Helvetica", 8.5)
        canvas.setFillColor(colors.HexColor("#cbd8e3"))
        canvas.drawString(13 * mm, H - 17.5 * mm, subtitle)
        canvas.setFillColor(colors.white)
        canvas.setFont("Helvetica-Bold", 11)
        canvas.drawRightString(W - 13 * mm, H - 10.5 * mm, company)
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(colors.HexColor("#cbd8e3"))
        if tagline:
            canvas.drawRightString(W - 13 * mm, H - 15.5 * mm, tagline)
        canvas.drawRightString(W - 13 * mm, H - 20 * mm, f"Ref: {quote_no}")
        if internal:
            canvas.setFillColor(colors.HexColor("#b42318"))
            canvas.setFont("Helvetica-Bold", 8)
            canvas.drawCentredString(W / 2, 12 * mm, "INTERNAL USE ONLY - NOT FOR CUSTOMER")
        canvas.setStrokeColor(LINE)
        canvas.line(13 * mm, 9 * mm, W - 13 * mm, 9 * mm)
        canvas.setFont("Helvetica", 7)
        canvas.setFillColor(GREY)
        canvas.drawString(13 * mm, 5.5 * mm, contact)
        canvas.drawRightString(W - 13 * mm, 5.5 * mm, f"Page {document.page}")
        canvas.restoreState()
    return decorate


def _kv_table(data, col_widths, label_cols=(0, 2), font=8.5, pad=7):
    t = Table(data, colWidths=col_widths)
    style = [
        ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
        ("FONTSIZE", (0, 0), (-1, -1), font),
        ("GRID", (0, 0), (-1, -1), .4, LINE),
        ("PADDING", (0, 0), (-1, -1), pad),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TEXTCOLOR", (0, 0), (-1, -1), NAVY),
    ]
    for c in label_cols:
        style += [("BACKGROUND", (c, 0), (c, -1), LIGHT),
                  ("TEXTCOLOR", (c, 0), (c, -1), GREY),
                  ("FONTNAME", (c, 0), (c, -1), "Helvetica-Bold")]
    t.setStyle(TableStyle(style))
    return t


# ============================================================
# CUSTOMER QUOTATION PDF  (NO RATES, NO CHARGES)
# ============================================================
def build_customer_pdf(d, comparison, brand, recommended_year, show_total_repayment):
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=A4, rightMargin=14 * mm, leftMargin=14 * mm,
        topMargin=34 * mm, bottomMargin=16 * mm,
        title="Finance Quotation", author=brand["company"]
    )
    st_ = _styles()
    story = []
    story.append(Paragraph(
        f"Dear <b>{d['customer_name'] or 'Valued Customer'}</b>,<br/>"
        "Thank you for choosing us. Please find below the monthly installment options "
        "prepared for your vehicle. Choose the period that suits your budget best.",
        st_["Body"]))
    story.append(Spacer(1, 8))

    vehicle = d["vehicle_model"] or d["vehicle_category"]
    info = [
        ["CUSTOMER", d["customer_name"] or "-", "DATE", d["quote_date"].strftime("%d %B %Y")],
        ["CONTACT", d["phone"] or "-", "VALID UNTIL", d["valid_until"].strftime("%d %B %Y")],
        ["VEHICLE", vehicle, "CONDITION", d["condition"]],
        ["YEAR / COLOUR", d["year_colour"] or "-", "PREPARED BY", d["officer"] or "-"],
    ]
    story.append(_kv_table(info, [30 * mm, 62 * mm, 30 * mm, 60 * mm]))

    story.append(Paragraph("YOUR VEHICLE PURCHASE", st_["Sec"]))
    summ = Table([
        ["VEHICLE VALUE", "YOUR DOWN PAYMENT", "AMOUNT TO BE FINANCED"],
        [money0(d["vehicle_price"]), money0(d["down_payment"]), money0(d["base_finance"])],
    ], colWidths=[60 * mm, 60 * mm, 62 * mm])
    summ.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), LIGHT),
        ("TEXTCOLOR", (0, 0), (-1, 0), GREY),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), 7.5),
        ("FONTNAME", (0, 1), (-1, 1), "Helvetica-Bold"),
        ("FONTSIZE", (0, 1), (-1, 1), 13),
        ("TEXTCOLOR", (0, 1), (-1, 1), NAVY),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("GRID", (0, 0), (-1, -1), .4, LINE),
        ("PADDING", (0, 0), (-1, -1), 9),
    ]))
    story.append(summ)

    story.append(Paragraph("MONTHLY INSTALLMENT OPTIONS", st_["Sec"]))
    header = ["PLAN", "DURATION", "MONTHLY INSTALLMENT"]
    widths = [50 * mm, 45 * mm, 87 * mm]
    if show_total_repayment:
        header.append("TOTAL REPAYMENT")
        widths = [34 * mm, 34 * mm, 62 * mm, 52 * mm]
    data = [header]
    rec_row = None
    for i, (_, r) in enumerate(comparison.iterrows(), start=1):
        label = r["Period"]
        if recommended_year and int(r["Years"]) == int(recommended_year):
            label += "  (Recommended)"
            rec_row = i
        row = [label, f"{int(r['Years']) * 12} months", money0(r["Total Monthly"])]
        if show_total_repayment:
            row.append(money0(r["Total Repayment"]))
        data.append(row)
    t = Table(data, colWidths=widths, repeatRows=1)
    ts = [
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), 8),
        ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
        ("FONTSIZE", (0, 1), (-1, -1), 11),
        ("FONTNAME", (2, 1), (2, -1), "Helvetica-Bold"),
        ("TEXTCOLOR", (2, 1), (2, -1), GREEN),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT]),
        ("GRID", (0, 0), (-1, -1), .45, LINE),
        ("PADDING", (0, 0), (-1, -1), 11),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]
    if rec_row:
        ts += [("BACKGROUND", (0, rec_row), (-1, rec_row), PALE_GREEN),
               ("BOX", (0, rec_row), (-1, rec_row), 1.4, GREEN),
               ("FONTNAME", (0, rec_row), (0, rec_row), "Helvetica-Bold")]
    t.setStyle(TableStyle(ts))
    story.append(t)

    if d.get("budget") and d["budget"] > 0:
        story.append(Spacer(1, 5))
        story.append(Paragraph(
            f"Based on your preferred monthly budget of <b>{money0(d['budget'])}</b>, "
            "the highlighted plan is recommended.", st_["Note"]))

    story.append(Paragraph("TERMS & NOTES", st_["Sec"]))
    for line in [x.strip() for x in brand["terms"].splitlines() if x.strip()]:
        story.append(Paragraph(f"&bull; {line}", st_["Note"]))

    story.append(Spacer(1, 22))
    sig = Table([
        ["_______________________", "", "_______________________"],
        ["Customer Signature", "", "Authorized Officer"],
    ], colWidths=[70 * mm, 42 * mm, 70 * mm])
    sig.setStyle(TableStyle([
        ("FONTSIZE", (0, 0), (-1, -1), 8), ("TEXTCOLOR", (0, 0), (-1, -1), GREY),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"), ("FONTNAME", (0, 1), (-1, 1), "Helvetica-Bold"),
    ]))
    story.append(KeepTogether(sig))

    deco = _page_decor(brand["company"], brand["tagline"], brand["contact"],
                       "FINANCE QUOTATION", "Monthly installment options", d["quote_no"])
    doc.build(story, onFirstPage=deco, onLaterPages=deco)
    return buffer.getvalue()


# ============================================================
# SALES RATE SHEET PDF  (INTERNAL, FULL BREAKDOWN, RATES OPTIONAL)
# ============================================================
def build_sales_pdf(d, comparison, settings, brand, show_rates):
    buffer = BytesIO()
    ps = landscape(A4)
    doc = SimpleDocTemplate(
        buffer, pagesize=ps, rightMargin=13 * mm, leftMargin=13 * mm,
        topMargin=32 * mm, bottomMargin=17 * mm,
        title="Sales Rate Sheet", author=brand["company"]
    )
    st_ = _styles()
    story = []
    vehicle = d["vehicle_model"] or d["vehicle_category"]

    info = [
        ["CUSTOMER", d["customer_name"] or "Walk-in Customer", "VEHICLE", vehicle],
        ["CONTACT", d["phone"] or "-", "SALES OFFICER", d["officer"] or "-"],
        ["VEHICLE VALUE", money(d["vehicle_price"]), "DOWN PAYMENT",
         f"{money(d['down_payment'])}  ({d['down_pct']:.1f}%)"],
        ["FINANCE METHOD", settings["method"], "CONDITION", d["condition"]],
    ]
    story.append(_kv_table(info, [32 * mm, 95 * mm, 32 * mm, 95 * mm], font=8, pad=6))

    story.append(Paragraph("FINANCE STRUCTURE", st_["Sec"]))
    rate_cells = []
    if show_rates:
        rate_cells = [
            ["Lease Rate", f'{settings["lease_rate"]:.2f}% p.a.',
             "Loan Rate", f'{settings["loan_rate"]:.2f}% p.a.',
             "Interest Method", settings["method"]],
        ]
    struct = rate_cells + [
        ["Base Finance", money(d["base_finance"]),
         "Lease Portion", money(d["lease_base"]),
         "Loan Principal", money(d["loan_base"])],
        ["Document Charge", money(settings["document_charge"]),
         "Commission", money(d["commission"]),
         "Insurance", money(settings["insurance"])],
        ["Total Charges", money(d["charges"]),
         "Lease Amount (2-5 yrs)", money(d["lease_amount"]),
         "1 Year Handling", "All-lease" if settings["one_year_all_lease"] else "Lease portion only"],
    ]
    t = Table(struct, colWidths=[32 * mm, 48 * mm, 38 * mm, 46 * mm, 40 * mm, 56 * mm])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), PALE_GREEN),
        ("BACKGROUND", (2, 0), (2, -1), PALE_BLUE),
        ("BACKGROUND", (4, 0), (4, -1), LIGHT),
        ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
        ("FONTNAME", (4, 0), (4, -1), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 7.8),
        ("GRID", (0, 0), (-1, -1), .4, LINE),
        ("PADDING", (0, 0), (-1, -1), 5.5),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    story.append(t)

    story.append(Paragraph("1-5 YEAR INSTALLMENT BREAKDOWN", st_["Sec"]))
    data = [["PERIOD", "LEASE\nPERIOD", "LOAN\nPERIOD", "LEASE\nAMOUNT", "LOAN\nAMOUNT",
             "MONTHLY\nLEASE", "MONTHLY\nLOAN", "TOTAL\nMONTHLY", "TOTAL\nREPAYMENT",
             "FINANCE\nCOST"]]
    for _, r in comparison.iterrows():
        data.append([
            r["Period"], r["Lease Period"],
            r["Loan Period"].replace(" (Lease only)", "\nLease only"),
            money0(r["Lease Amount"]),
            money0(r["Loan Amount"]) if r["Loan Amount"] else "-",
            money0(r["Lease Installment"]),
            money0(r["Loan Installment"]) if r["Loan Installment"] else "-",
            money0(r["Total Monthly"]),
            money0(r["Total Repayment"]), money0(r["Finance Cost"]),
        ])
    rt = Table(data, colWidths=[20 * mm, 22 * mm, 24 * mm, 27 * mm, 25 * mm,
                                27 * mm, 25 * mm, 29 * mm, 31 * mm, 27 * mm], repeatRows=1)
    rt.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
        ("FONTSIZE", (0, 0), (-1, 0), 7),
        ("FONTSIZE", (0, 1), (-1, -1), 7.8),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("ALIGN", (3, 1), (-1, -1), "RIGHT"),
        ("BACKGROUND", (5, 1), (5, -1), PALE_GREEN),
        ("BACKGROUND", (6, 1), (6, -1), PALE_BLUE),
        ("BACKGROUND", (7, 1), (7, -1), PALE_AMBER),
        ("FONTNAME", (7, 1), (7, -1), "Helvetica-Bold"),
        ("GRID", (0, 0), (-1, -1), .45, LINE),
        ("PADDING", (0, 0), (-1, -1), 6.5),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    story.append(rt)
    story.append(Spacer(1, 7))
    story.append(Paragraph(
        "<b>Structure:</b> 1 year = lease only (no loan). 2-5 years = lease over the full term plus "
        "loan over (term - 1 year). Finance Cost = total repayment less financed principal "
        "(includes interest and any charges rolled into the lease). Estimates only; final approval, "
        "rates and terms are subject to the finance provider's policy.",
        st_["Note"]))

    deco = _page_decor(brand["company"], brand["tagline"], brand["contact"],
                       "SALES RATE SHEET", "Full 1-5 year internal breakdown | Prepared "
                       + d["quote_date"].strftime("%d %B %Y"),
                       d["quote_no"], internal=True, pagesize=ps)
    doc.build(story, onFirstPage=deco, onLaterPages=deco)
    return buffer.getvalue()


# ============================================================
# UI
# ============================================================
st.markdown("""
<div class="hero">
  <h1>🚘 Vehicle Finance Rate Sheet Pro</h1>
  <p>Instant 1–5 year installment quotations · Customer-ready PDF · Internal sales sheet</p>
  <span class="pill">1 Year = Lease Only</span>
  <span class="pill">Lease + Loan 2–5 Years</span>
  <span class="pill">Customer PDF · No rates shown</span>
  <span class="pill">Sales PDF · Full breakdown</span>
</div>
""", unsafe_allow_html=True)

tab_inputs, tab_results, tab_settings = st.tabs(
    ["① Quotation Inputs", "② Results & PDFs", "③ Company Settings"])

# ---------------- SETTINGS TAB ----------------
with tab_settings:
    st.markdown('<div class="panel"><h3>Company branding (appears on PDFs)</h3>'
                '<div class="muted">Set once. Customer PDF shows only these details, never the rates.</div></div>',
                unsafe_allow_html=True)
    s1, s2 = st.columns(2)
    with s1:
        company = st.text_input("COMPANY NAME", value="Your Finance Company")
        tagline = st.text_input("TAGLINE", value="Vehicle Leasing & Finance")
    with s2:
        contact = st.text_input("CONTACT LINE (footer)", value="Hotline: 011-XXXXXXX  |  www.example.lk")
        validity_days = st.number_input("QUOTATION VALID FOR (days)", 1, 90, 7)
    terms = st.text_area("CUSTOMER PDF TERMS & NOTES (one per line)", height=150, value=(
        "This quotation is an estimate and is valid until the date shown.\n"
        "Final approval is subject to the company's credit evaluation and policy.\n"
        "Installment amounts may change if the vehicle value or down payment changes.\n"
        "Insurance, registration and other applicable requirements will be explained at approval."))
    st.markdown("##### Calculation options")
    o1, o2, o3 = st.columns(3)
    with o1:
        rounding = st.selectbox("ROUND INSTALLMENTS TO", [0, 10, 50, 100], index=3,
                                format_func=lambda x: "No rounding" if x == 0 else f"Nearest Rs. {x}")
    with o2:
        one_year_all_lease = st.checkbox(
            "1 Year: move the loan portion into the lease", value=True,
            help="1 year has no loan, so the full finance amount is covered by the lease. "
                 "Untick to drop the loan portion instead.")
    with o3:
        show_rates_sales = st.checkbox("Show interest rates on Sales PDF", value=False)
        show_total_repay_customer = st.checkbox("Show total repayment on Customer PDF", value=False)

brand = {"company": company, "tagline": tagline, "contact": contact, "terms": terms}

# ---------------- INPUTS TAB ----------------
with tab_inputs:
    st.markdown('<div class="panel"><h3>01 · Customer & Vehicle</h3>'
                '<div class="muted">These appear on both PDFs.</div></div>', unsafe_allow_html=True)
    c1, c2, c3 = st.columns(3)
    with c1:
        vehicle_category = st.selectbox("VEHICLE CATEGORY", ["Motorcycle", "Three Wheeler", "Car / Van", "Other"])
        vehicle_model = st.text_input("VEHICLE MODEL", placeholder="e.g. Yamaha FZ / Bajaj RE / Toyota Aqua")
        year_colour = st.text_input("YEAR / COLOUR (optional)", placeholder="e.g. 2024 · Pearl White")
    with c2:
        customer_name = st.text_input("CUSTOMER NAME", placeholder="Customer name (optional)")
        phone = st.text_input("CONTACT NUMBER", placeholder="07XXXXXXXX")
        condition = st.selectbox("CONDITION", ["Brand New", "Registered / Used", "Reconditioned"])
    with c3:
        officer = st.text_input("SALES OFFICER", placeholder="Officer name")
        quote_date = st.date_input("DATE", value=date.today())
        budget = st.number_input("CUSTOMER MONTHLY BUDGET (Rs., optional)", min_value=0.0,
                                 value=0.0, step=5_000.0,
                                 help="If set, the shortest plan within budget is highlighted as Recommended.")

    st.markdown('<div class="panel"><h3>02 · Vehicle & Charges</h3>'
                '<div class="muted">Charges are added to the lease but are never shown on the customer PDF.</div></div>',
                unsafe_allow_html=True)
    a, b, c = st.columns(3)
    with a:
        vehicle_price = st.number_input("VEHICLE VALUE (Rs.)", min_value=1.0, value=1_000_000.0, step=10_000.0, format="%.2f")
        dp_mode = st.radio("DOWN PAYMENT AS", ["Amount (Rs.)", "Percentage (%)"], horizontal=True)
        if dp_mode == "Amount (Rs.)":
            down_payment = st.number_input("DOWN PAYMENT (Rs.)", min_value=0.0, value=400_000.0, step=10_000.0, format="%.2f")
        else:
            dp_pct_in = st.number_input("DOWN PAYMENT (%)", min_value=0.0, max_value=100.0, value=40.0, step=1.0)
            down_payment = vehicle_price * dp_pct_in / 100
            st.caption(f"= {money(down_payment)}")
    with b:
        insurance = st.number_input("INSURANCE (Rs.)", min_value=0.0, value=0.0, step=1_000.0, format="%.2f")
        document_charge = st.number_input("DOCUMENT CHARGE (Rs.)", min_value=0.0, value=9_500.0, step=500.0, format="%.2f")
    with c:
        commission_pct = st.number_input("COMMISSION (%)", min_value=0.0, max_value=30.0, value=3.0, step=0.25, format="%.2f")
        max_finance_pct = st.number_input("MAXIMUM BASE FINANCE (%)", min_value=1.0, max_value=100.0, value=60.0, step=1.0)

    st.markdown('<div class="panel"><h3>03 · Lease & Loan Rates</h3>'
                '<div class="muted">Internal only. Not printed on the customer quotation.</div></div>',
                unsafe_allow_html=True)
    r1, r2, r3 = st.columns(3)
    with r1:
        lease_rate = st.number_input("LEASE RATE (% p.a.)", min_value=0.0, max_value=100.0, value=26.0, step=0.25, format="%.2f")
        lease_split_pct = st.number_input("LEASE PORTION (% OF VEHICLE VALUE)", min_value=0.0, max_value=100.0, value=40.0, step=1.0)
    with r2:
        loan_rate = st.number_input("LOAN RATE (% p.a.)", min_value=0.0, max_value=100.0, value=28.0, step=0.25, format="%.2f")
        method = st.selectbox("INTEREST METHOD", ["Reducing Balance", "Flat Rate"])
    with r3:
        st.markdown('<div class="only-box"><b>🟡 1 YEAR</b><br><span class="muted">Lease only · no loan</span></div>', unsafe_allow_html=True)
        st.markdown('<div style="height:8px"></div><div class="lease-box"><b>🟢 LEASE</b> <span class="muted">· all periods</span></div>', unsafe_allow_html=True)
        st.markdown('<div style="height:8px"></div><div class="loan-box"><b>🔵 LOAN</b> <span class="muted">· 2–5 years only</span></div>', unsafe_allow_html=True)

# ---------------- RESULTS TAB ----------------
with tab_results:
    errors = []
    if down_payment >= vehicle_price:
        errors.append("Down payment must be lower than vehicle value.")
    if lease_split_pct > max_finance_pct:
        errors.append("Lease portion cannot exceed maximum base finance percentage.")

    if errors:
        for e in errors:
            st.error(e)
    else:
        comparison, details = make_comparison(
            vehicle_price, down_payment, insurance, lease_rate, loan_rate,
            lease_split_pct, document_charge, commission_pct, max_finance_pct,
            method, rounding, one_year_all_lease)

        if details["base_finance"] > details["max_finance"] + 0.01:
            st.error(
                f"Finance amount exceeds the maximum {max_finance_pct:.1f}% limit. "
                f"Minimum down payment required: {money(vehicle_price - details['max_finance'])}")
        else:
            # recommended plan
            recommended = None
            if budget > 0:
                fits = comparison[comparison["Total Monthly"] <= budget]
                recommended = int(fits["Years"].min()) if not fits.empty else None
                if recommended is None:
                    st.warning("No plan fits the customer's budget. Try a higher down payment.")
            else:
                recommended = None

            st.markdown('<div class="panel"><h3>Finance Summary</h3></div>', unsafe_allow_html=True)
            m = st.columns(5)
            down_pct = down_payment / vehicle_price * 100
            for col, (lbl, val) in zip(m, [
                ("VEHICLE VALUE", money0(vehicle_price)),
                ("DOWN PAYMENT", f"{money0(down_payment)} · {down_pct:.0f}%"),
                ("BASE FINANCE", money0(details["base_finance"])),
                ("LEASE AMOUNT", money0(details["lease_amount"])),
                ("LOAN PRINCIPAL", money0(details["loan_base"])),
            ]):
                with col:
                    st.markdown(f'<div class="metric"><small>{lbl}</small><strong>{val}</strong></div>',
                                unsafe_allow_html=True)

            st.markdown('<div class="panel"><h3>Plan overview</h3>'
                        '<div class="muted">Total monthly installment for each period.</div></div>',
                        unsafe_allow_html=True)
            pc = st.columns(5)
            for col, (_, r) in zip(pc, comparison.iterrows()):
                best = recommended is not None and int(r["Years"]) == recommended
                with col:
                    st.markdown(
                        f'<div class="plan-card {"best" if best else ""}">'
                        f'<div class="yr">{r["Period"].upper()}</div>'
                        f'<div class="amt">{money0(r["Total Monthly"])}</div>'
                        f'<div class="muted">{int(r["Years"])*12} months</div>'
                        f'{"<span class=tag>RECOMMENDED</span>" if best else ""}</div>',
                        unsafe_allow_html=True)

            st.markdown('<div class="panel"><h3>Complete 1–5 Year Rate Sheet</h3>'
                        '<div class="muted">1 year is lease only. Loan starts from 2 years.</div></div>',
                        unsafe_allow_html=True)
            view = comparison[["Period", "Lease Period", "Loan Period", "Lease Installment",
                               "Loan Installment", "Total Monthly", "Total Repayment", "Finance Cost"]].copy()
            for col in ["Lease Installment", "Loan Installment", "Total Monthly",
                        "Total Repayment", "Finance Cost"]:
                view[col] = view[col].map(money)
            st.dataframe(view, width="stretch", hide_index=True)

            chart_df = comparison.set_index("Period")[["Lease Installment", "Loan Installment"]]
            st.bar_chart(chart_df, height=260)

            st.markdown("#### Installment breakdown")
            sel = st.selectbox("Select a period", [1, 2, 3, 4, 5], index=2,
                               format_func=lambda x: f"{x} Year" if x == 1 else f"{x} Years")
            r = comparison.iloc[sel - 1]
            x1, x2 = st.columns(2)
            with x1:
                st.markdown(f"""
                <div class="lease-box"><b>🟢 MONTHLY LEASE INSTALLMENT</b>
                <div style="font-size:26px;font-weight:900;margin:8px 0">{money(r["Lease Installment"])}</div>
                <span class="muted">Lease amount: {money(r["Lease Amount"])}<br>
                Lease period: {r["Lease Period"]}<br>Annual rate: {lease_rate:.2f}%</span></div>
                """, unsafe_allow_html=True)
            with x2:
                if sel == 1:
                    st.markdown("""
                    <div class="only-box"><b>🟡 NO LOAN FOR 1 YEAR</b>
                    <div style="font-size:20px;font-weight:900;margin:8px 0">Lease only</div>
                    <span class="muted">The 1 year option is calculated on the lease alone.</span></div>
                    """, unsafe_allow_html=True)
                else:
                    st.markdown(f"""
                    <div class="loan-box"><b>🔵 MONTHLY LOAN INSTALLMENT</b>
                    <div style="font-size:26px;font-weight:900;margin:8px 0">{money(r["Loan Installment"])}</div>
                    <span class="muted">Loan principal: {money(r["Loan Amount"])}<br>
                    Loan period: {r["Loan Period"]}<br>Annual rate: {loan_rate:.2f}%</span></div>
                    """, unsafe_allow_html=True)
            plus = (f"Lease {money(r['Lease Installment'])}" if sel == 1 else
                    f"Lease {money(r['Lease Installment'])} + Loan {money(r['Loan Installment'])}")
            st.markdown(f"""
            <div class="total-box"><small>TOTAL MONTHLY PAYMENT · {r['Period'].upper()}</small>
            <strong>{money(r["Total Monthly"])}</strong><span>{plus}</span></div>
            """, unsafe_allow_html=True)

            # ---------- PDFs ----------
            now = datetime.now()
            quote_no = "Q" + now.strftime("%y%m%d-%H%M")
            pdf_common = {
                "customer_name": customer_name, "phone": phone,
                "vehicle_model": vehicle_model, "vehicle_category": vehicle_category,
                "year_colour": year_colour, "condition": condition, "officer": officer,
                "quote_date": quote_date, "valid_until": quote_date + timedelta(days=int(validity_days)),
                "quote_no": quote_no, "budget": budget,
                "vehicle_price": vehicle_price, "down_payment": down_payment, "down_pct": down_pct,
                "base_finance": details["base_finance"], "lease_base": details["lease_base"],
                "loan_base": details["loan_base"], "commission": details["commission"],
                "charges": details["charges"], "lease_amount": details["lease_amount"],
            }
            settings = {"lease_rate": lease_rate, "loan_rate": loan_rate, "method": method,
                        "document_charge": document_charge, "insurance": insurance,
                        "one_year_all_lease": one_year_all_lease}

            cust_pdf = build_customer_pdf(pdf_common, comparison, brand, recommended, show_total_repay_customer)
            sales_pdf = build_sales_pdf(pdf_common, comparison, settings, brand, show_rates_sales)

            safe = "".join(ch if ch.isalnum() or ch in "-_" else "_"
                           for ch in (vehicle_model or vehicle_category))
            stamp = quote_date.strftime("%Y%m%d")

            st.markdown('<div class="panel"><h3>Download documents</h3>'
                        '<div class="muted">Customer quotation hides all rates and charges. '
                        'Sales sheet is for internal use only.</div></div>', unsafe_allow_html=True)
            d1, d2, d3 = st.columns(3)
            with d1:
                st.download_button("📄 CUSTOMER QUOTATION (PDF)", data=cust_pdf,
                                   file_name=f"Quotation_{safe}_{stamp}.pdf",
                                   mime="application/pdf", type="primary", width="stretch")
                st.caption("Clean offer for the customer. No rates, no charges.")
            with d2:
                st.download_button("📊 SALES RATE SHEET (PDF)", data=sales_pdf,
                                   file_name=f"SalesSheet_{safe}_{stamp}.pdf",
                                   mime="application/pdf", type="primary", width="stretch")
                st.caption("Internal: charges, structure, lease/loan split.")
            with d3:
                csv = comparison.drop(columns=["Years"]).to_csv(index=False).encode("utf-8")
                st.download_button("⬇ DATA (CSV)", data=csv,
                                   file_name=f"RateData_{safe}_{stamp}.csv",
                                   mime="text/csv", width="stretch")
                st.caption("Raw numbers for Excel.")

st.markdown("""
<div style="text-align:center;color:#7b8794;font-size:10px;padding:24px 0 4px;">
Vehicle Finance Rate Sheet Pro · Sales Team Edition · Verify company rates and charges before issuing
</div>
""", unsafe_allow_html=True)
