import streamlit as st
import pandas as pd
from io import BytesIO
from datetime import date, datetime
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    KeepTogether, PageBreak
)

# ============================================================
# VEHICLE FINANCE RATE SHEET PRO
# 1–5 year comparison | Separate Lease & Loan installments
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
    background: radial-gradient(850px 450px at -5% -5%, rgba(16,185,129,.12), transparent 60%),
                radial-gradient(750px 430px at 105% 0%, rgba(37,99,235,.10), transparent 62%),
                #f4f7fa;
}
.block-container { max-width: 1250px; padding-top: 1.2rem; padding-bottom: 3rem; }
.hero {
    padding: 28px; border-radius: 24px; color: white; margin-bottom: 18px;
    background: linear-gradient(130deg,#06101e,#123653 60%,#087748);
    box-shadow: 0 18px 45px rgba(7,17,31,.15);
}
.hero h1 { font-size: 29px; font-weight: 900; margin: 0; }
.hero p { color: #d0dfeb; margin: 7px 0 0; font-size: 13px; }
.panel {
    background: white; border: 1px solid #e5eaf0; border-radius: 18px;
    padding: 19px; margin-bottom: 14px; box-shadow: 0 8px 25px rgba(7,17,31,.04);
}
.panel h3 { margin: 0 0 5px; font-weight: 850; color: #101828; }
.muted { color: #667085; font-size: 12px; }
.metric {
    background: white; border: 1px solid #e4e9ef; border-radius: 16px;
    padding: 15px; min-height: 88px;
}
.metric small { color: #667085; font-size: 10px; font-weight: 800; }
.metric strong { display: block; color: #101828; font-size: 19px; margin-top: 6px; }
.lease-box { background: #effcf6; border: 1px solid #bce9d2; border-radius: 15px; padding: 14px; }
.loan-box { background: #f1f5ff; border: 1px solid #d3dfff; border-radius: 15px; padding: 14px; }
.total-box {
    background: linear-gradient(130deg,#06101e,#123653);
    color: white; padding: 20px; border-radius: 18px; text-align: center;
}
.total-box small { color: #cbd8e3; font-weight: 800; }
.total-box strong { display: block; font-size: 29px; margin-top: 4px; }
.stButton button, .stDownloadButton button { border-radius: 12px; min-height: 44px; font-weight: 800; }
.stDownloadButton button, .stButton button[kind="primary"] {
    background: #07111f !important; color: white !important;
}
[data-testid="stDataFrame"] { background: white; border-radius: 14px; }
@media(max-width:700px) {
    .hero { padding: 20px; }
    .hero h1 { font-size: 23px; }
}
</style>
""", unsafe_allow_html=True)


def money(value):
    return f"Rs. {float(value):,.2f}"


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
                    max_finance_pct, method):
    base_finance = max(0.0, vehicle_price - down_payment)
    max_finance = vehicle_price * max_finance_pct / 100
    lease_base = min(base_finance, vehicle_price * lease_split_pct / 100)
    loan_base = max(0.0, base_finance - lease_base)
    commission = vehicle_price * commission_pct / 100
    lease_amount = lease_base + document_charge + commission + insurance

    rows = []
    for years in range(1, 6):
        # Existing finance structure: loan term is one year shorter than lease term,
        # with a minimum loan term of one year.
        loan_years = max(1, years - 1)
        lease_monthly = monthly_installment(lease_amount, lease_rate, years, method)
        loan_monthly = monthly_installment(loan_base, loan_rate, loan_years, method)
        rows.append({
            "Period": f"{years} Year" if years == 1 else f"{years} Years",
            "Lease Period": f"{years * 12} months",
            "Loan Period": f"{loan_years * 12} months",
            "Lease Installment": lease_monthly,
            "Loan Installment": loan_monthly,
            "Total Monthly": lease_monthly + loan_monthly,
            "Lease Amount": lease_amount,
            "Loan Amount": loan_base,
        })
    return pd.DataFrame(rows), {
        "base_finance": base_finance,
        "max_finance": max_finance,
        "lease_base": lease_base,
        "loan_base": loan_base,
        "commission": commission,
        "lease_amount": lease_amount,
    }


def build_pdf(details, comparison, settings):
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=landscape(A4),
        rightMargin=13*mm, leftMargin=13*mm,
        topMargin=12*mm, bottomMargin=13*mm
    )
    navy = colors.HexColor("#07111f")
    green = colors.HexColor("#087748")
    pale_green = colors.HexColor("#eaf8f0")
    pale_blue = colors.HexColor("#edf2ff")
    light = colors.HexColor("#f3f6f9")
    grey = colors.HexColor("#667085")

    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(
        name="MainTitle", parent=styles["Title"], fontName="Helvetica-Bold",
        fontSize=21, leading=25, textColor=navy, alignment=TA_LEFT, spaceAfter=3
    ))
    styles.add(ParagraphStyle(
        name="Sub", parent=styles["Normal"], fontSize=9, leading=13,
        textColor=grey, spaceAfter=8
    ))
    styles.add(ParagraphStyle(
        name="Section", parent=styles["Heading2"], fontName="Helvetica-Bold",
        fontSize=11, leading=14, textColor=navy, spaceBefore=8, spaceAfter=6
    ))
    styles.add(ParagraphStyle(
        name="SmallNote", parent=styles["Normal"], fontSize=7.5,
        leading=10, textColor=grey
    ))

    story = []
    story.append(Paragraph("VEHICLE FINANCE RATE SHEET", styles["MainTitle"]))
    story.append(Paragraph(
        "1–5 YEAR INSTALLMENT COMPARISON  |  Prepared: " + date.today().strftime("%d %B %Y"),
        styles["Sub"]
    ))

    customer = details.get("customer_name") or "Walk-in Customer"
    vehicle = details.get("vehicle_model") or details.get("vehicle_category") or "Selected Vehicle"
    info_data = [
        ["CUSTOMER", customer, "VEHICLE", vehicle],
        ["VEHICLE VALUE", money(details["vehicle_price"]), "DOWN PAYMENT", money(details["down_payment"])],
        ["FINANCE METHOD", settings["method"], "REFERENCE", details.get("reference") or "-"],
    ]
    info_table = Table(info_data, colWidths=[32*mm, 95*mm, 32*mm, 95*mm])
    info_table.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (0,-1), light), ("BACKGROUND", (2,0), (2,-1), light),
        ("TEXTCOLOR", (0,0), (0,-1), grey), ("TEXTCOLOR", (2,0), (2,-1), grey),
        ("FONTNAME", (0,0), (-1,-1), "Helvetica"),
        ("FONTNAME", (0,0), (0,-1), "Helvetica-Bold"),
        ("FONTNAME", (2,0), (2,-1), "Helvetica-Bold"),
        ("FONTSIZE", (0,0), (-1,-1), 8),
        ("GRID", (0,0), (-1,-1), .4, colors.HexColor("#e1e7ed")),
        ("PADDING", (0,0), (-1,-1), 7),
        ("VALIGN", (0,0), (-1,-1), "MIDDLE"),
    ]))
    story.append(info_table)
    story.append(Paragraph("FINANCE STRUCTURE", styles["Section"]))

    structure_data = [
        ["Lease Rate", f'{settings["lease_rate"]:.2f}% p.a.',
         "Loan Rate", f'{settings["loan_rate"]:.2f}% p.a.',
         "Interest Method", settings["method"]],
        ["Lease Base", money(details["lease_base"]),
         "Loan Principal", money(details["loan_base"]),
         "Lease Amount incl. charges", money(details["lease_amount"])],
        ["Document Charge", money(settings["document_charge"]),
         "Commission", money(details["commission"]),
         "Insurance", money(settings["insurance"])],
    ]
    structure_table = Table(structure_data, colWidths=[30*mm, 48*mm, 30*mm, 48*mm, 42*mm, 56*mm])
    structure_table.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (0,-1), pale_green),
        ("BACKGROUND", (2,0), (2,-1), pale_blue),
        ("BACKGROUND", (4,0), (4,-1), light),
        ("FONTNAME", (0,0), (-1,-1), "Helvetica"),
        ("FONTNAME", (0,0), (0,-1), "Helvetica-Bold"),
        ("FONTNAME", (2,0), (2,-1), "Helvetica-Bold"),
        ("FONTNAME", (4,0), (4,-1), "Helvetica-Bold"),
        ("FONTSIZE", (0,0), (-1,-1), 7.5),
        ("GRID", (0,0), (-1,-1), .4, colors.HexColor("#e1e7ed")),
        ("PADDING", (0,0), (-1,-1), 6),
        ("VALIGN", (0,0), (-1,-1), "MIDDLE"),
    ]))
    story.append(structure_table)
    story.append(Paragraph("1–5 YEAR MONTHLY INSTALLMENT COMPARISON", styles["Section"]))

    table_data = [[
        "PERIOD", "LEASE PERIOD", "LOAN PERIOD",
        "MONTHLY LEASE", "MONTHLY LOAN", "TOTAL MONTHLY"
    ]]
    for _, row in comparison.iterrows():
        table_data.append([
            row["Period"], row["Lease Period"], row["Loan Period"],
            money(row["Lease Installment"]), money(row["Loan Installment"]),
            money(row["Total Monthly"])
        ])
    rate_table = Table(
        table_data,
        colWidths=[32*mm, 34*mm, 34*mm, 48*mm, 48*mm, 50*mm],
        repeatRows=1
    )
    rate_table.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,0), navy),
        ("TEXTCOLOR", (0,0), (-1,0), colors.white),
        ("FONTNAME", (0,0), (-1,0), "Helvetica-Bold"),
        ("FONTNAME", (0,1), (-1,-1), "Helvetica"),
        ("FONTSIZE", (0,0), (-1,-1), 8),
        ("ALIGN", (0,0), (-1,-1), "CENTER"),
        ("ALIGN", (3,1), (-1,-1), "RIGHT"),
        ("BACKGROUND", (3,1), (3,-1), pale_green),
        ("BACKGROUND", (4,1), (4,-1), pale_blue),
        ("BACKGROUND", (5,1), (5,-1), light),
        ("ROWBACKGROUNDS", (0,1), (2,-1), [colors.white, light]),
        ("GRID", (0,0), (-1,-1), .45, colors.HexColor("#dce3ea")),
        ("FONTNAME", (5,1), (5,-1), "Helvetica-Bold"),
        ("PADDING", (0,0), (-1,-1), 9),
        ("VALIGN", (0,0), (-1,-1), "MIDDLE"),
    ]))
    story.append(rate_table)
    story.append(Spacer(1, 8))
    story.append(Paragraph(
        "<b>Important:</b> This is an estimated rate sheet for discussion purposes only. "
        "Monthly installments are calculated using the selected interest method. "
        "The loan period follows the existing structure (one year shorter than the lease period, "
        "minimum one year). Final approval, rates, insurance, charges and terms are subject to "
        "the finance provider's official policy.",
        styles["SmallNote"]
    ))
    story.append(Spacer(1, 5))
    story.append(Paragraph(
        "VEHICLE FINANCE RATE SHEET PRO  |  Please verify all figures before issuing to a customer.",
        styles["SmallNote"]
    ))

    def footer(canvas, document):
        canvas.saveState()
        canvas.setStrokeColor(colors.HexColor("#dce3ea"))
        canvas.line(13*mm, 9*mm, landscape(A4)[0]-13*mm, 9*mm)
        canvas.setFont("Helvetica", 7)
        canvas.setFillColor(grey)
        canvas.drawRightString(landscape(A4)[0]-13*mm, 5.5*mm, f"Page {document.page}")
        canvas.restoreState()

    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    buffer.seek(0)
    return buffer.getvalue()


# -------------------- HEADER --------------------
st.markdown("""
<div class="hero">
  <h1>🚘 Vehicle Finance Rate Sheet Pro</h1>
  <p>Professional sales rate sheet • 1 to 5 years • Separate lease & loan installments • PDF export</p>
</div>
""", unsafe_allow_html=True)

# -------------------- CUSTOMER / VEHICLE --------------------
st.markdown('<div class="panel"><h3>01 · Customer & Vehicle Details</h3><div class="muted">Enter the details that should appear on the customer PDF.</div></div>', unsafe_allow_html=True)
c1, c2, c3 = st.columns(3)
with c1:
    vehicle_category = st.selectbox("VEHICLE CATEGORY", ["Motorcycle", "Three Wheeler", "Car / Van", "Other"])
    vehicle_model = st.text_input("VEHICLE MODEL", placeholder="e.g. Yamaha FZ / Bajaj RE / Toyota Aqua")
with c2:
    customer_name = st.text_input("CUSTOMER NAME", placeholder="Customer name (optional)")
    phone = st.text_input("CONTACT NUMBER", placeholder="07XXXXXXXX")
with c3:
    reference = st.text_input("REFERENCE / SALES OFFICER", placeholder="Optional reference")
    quote_date = st.date_input("DATE", value=date.today())

st.markdown('<div class="panel"><h3>02 · Vehicle & Finance Inputs</h3><div class="muted">Use the actual approved company rates and charges before sharing the quotation.</div></div>', unsafe_allow_html=True)
a, b, c = st.columns(3)
with a:
    vehicle_price = st.number_input("VEHICLE VALUE (Rs.)", min_value=1.0, value=1_000_000.0, step=10_000.0, format="%.2f")
    down_payment = st.number_input("DOWN PAYMENT (Rs.)", min_value=0.0, value=400_000.0, step=10_000.0, format="%.2f")
with b:
    insurance = st.number_input("INSURANCE (Rs.)", min_value=0.0, value=0.0, step=1_000.0, format="%.2f")
    document_charge = st.number_input("DOCUMENT CHARGE (Rs.)", min_value=0.0, value=9_500.0, step=500.0, format="%.2f")
with c:
    commission_pct = st.number_input("COMMISSION (%)", min_value=0.0, max_value=30.0, value=3.0, step=0.25, format="%.2f")
    max_finance_pct = st.number_input("MAXIMUM BASE FINANCE (%)", min_value=1.0, max_value=100.0, value=60.0, step=1.0)

st.markdown('<div class="panel"><h3>03 · Lease & Loan Rates</h3><div class="muted">Lease and loan rates are calculated and displayed separately.</div></div>', unsafe_allow_html=True)
r1, r2, r3 = st.columns(3)
with r1:
    lease_rate = st.number_input("LEASE RATE (% p.a.)", min_value=0.0, max_value=100.0, value=26.0, step=0.25, format="%.2f")
    lease_split_pct = st.number_input("LEASE PORTION (% OF VEHICLE VALUE)", min_value=0.0, max_value=100.0, value=40.0, step=1.0)
with r2:
    loan_rate = st.number_input("LOAN RATE (% p.a.)", min_value=0.0, max_value=100.0, value=28.0, step=0.25, format="%.2f")
    method = st.selectbox("INTEREST METHOD", ["Reducing Balance", "Flat Rate"])
with r3:
    st.markdown('<div class="lease-box"><b>🟢 LEASE</b><br><span class="muted">Separate monthly lease installment</span></div>', unsafe_allow_html=True)
    st.markdown('<div style="height:8px"></div><div class="loan-box"><b>🔵 LOAN</b><br><span class="muted">Separate monthly loan installment</span></div>', unsafe_allow_html=True)

# -------------------- CALCULATE --------------------
errors = []
if down_payment >= vehicle_price:
    errors.append("Down payment must be lower than vehicle value.")
if lease_split_pct > max_finance_pct:
    errors.append("Lease portion cannot exceed maximum base finance percentage.")

if errors:
    for error in errors:
        st.error(error)
else:
    comparison, details = make_comparison(
        vehicle_price, down_payment, insurance, lease_rate, loan_rate,
        lease_split_pct, document_charge, commission_pct, max_finance_pct, method
    )
    if details["base_finance"] > details["max_finance"] + 0.01:
        st.error(
            f"Finance amount exceeds the maximum {max_finance_pct:.1f}% limit. "
            f"Minimum down payment required: {money(vehicle_price-details['max_finance'])}"
        )
    else:
        st.markdown('<div class="panel"><h3>04 · Finance Summary</h3><div class="muted">The lease and loan components are shown separately below.</div></div>', unsafe_allow_html=True)
        m1, m2, m3, m4 = st.columns(4)
        metrics = [
            ("VEHICLE VALUE", money(vehicle_price)),
            ("DOWN PAYMENT", money(down_payment)),
            ("LEASE AMOUNT", money(details["lease_amount"])),
            ("LOAN PRINCIPAL", money(details["loan_base"])),
        ]
        for col, (label, value) in zip([m1, m2, m3, m4], metrics):
            with col:
                st.markdown(f'<div class="metric"><small>{label}</small><strong>{value}</strong></div>', unsafe_allow_html=True)

        st.markdown('<div class="panel"><h3>05 · Complete 1–5 Year Rate Sheet</h3><div class="muted">Compare every available period in one view. Lease and loan installments are not combined until the total column.</div></div>', unsafe_allow_html=True)
        view = comparison[[
            "Period", "Lease Period", "Loan Period",
            "Lease Installment", "Loan Installment", "Total Monthly"
        ]].copy()
        for col in ["Lease Installment", "Loan Installment", "Total Monthly"]:
            view[col] = view[col].map(money)
        st.dataframe(view, use_container_width=True, hide_index=True)

        st.markdown("#### Installment breakdown")
        selected_year = st.selectbox("Select a period to view its installment breakdown", [1, 2, 3, 4, 5], index=4, format_func=lambda x: f"{x} Year" if x == 1 else f"{x} Years")
        selected = comparison.iloc[selected_year - 1]
        x1, x2 = st.columns(2)
        with x1:
            st.markdown(f"""
            <div class="lease-box">
              <b>🟢 MONTHLY LEASE INSTALLMENT</b>
              <div style="font-size:26px;font-weight:900;margin:8px 0">{money(selected["Lease Installment"])}</div>
              <span class="muted">Lease amount: {money(selected["Lease Amount"])}<br>
              Lease period: {selected["Lease Period"]}<br>Annual rate: {lease_rate:.2f}%</span>
            </div>
            """, unsafe_allow_html=True)
        with x2:
            st.markdown(f"""
            <div class="loan-box">
              <b>🔵 MONTHLY LOAN INSTALLMENT</b>
              <div style="font-size:26px;font-weight:900;margin:8px 0">{money(selected["Loan Installment"])}</div>
              <span class="muted">Loan principal: {money(selected["Loan Amount"])}<br>
              Loan period: {selected["Loan Period"]}<br>Annual rate: {loan_rate:.2f}%</span>
            </div>
            """, unsafe_allow_html=True)
        st.markdown(f"""
        <div class="total-box">
          <small>TOTAL MONTHLY PAYMENT · {selected['Period'].upper()}</small>
          <strong>{money(selected["Total Monthly"])}</strong>
          <span>Lease {money(selected["Lease Installment"])} + Loan {money(selected["Loan Installment"])}</span>
        </div>
        """, unsafe_allow_html=True)

        settings = {
            "lease_rate": lease_rate,
            "loan_rate": loan_rate,
            "method": method,
            "document_charge": document_charge,
            "insurance": insurance,
        }
        pdf_details = {
            "customer_name": customer_name,
            "phone": phone,
            "vehicle_model": vehicle_model,
            "vehicle_category": vehicle_category,
            "reference": reference,
            "vehicle_price": vehicle_price,
            "down_payment": down_payment,
            "lease_base": details["lease_base"],
            "loan_base": details["loan_base"],
            "commission": details["commission"],
            "lease_amount": details["lease_amount"],
        }
        pdf_bytes = build_pdf(pdf_details, comparison, settings)
        safe_model = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in (vehicle_model or vehicle_category))
        filename = f"Vehicle_Rate_Sheet_{safe_model}_{quote_date.strftime('%Y%m%d')}.pdf"
        st.download_button(
            "📄 DOWNLOAD PROFESSIONAL 1–5 YEAR PDF RATE SHEET",
            data=pdf_bytes,
            file_name=filename,
            mime="application/pdf",
            type="primary",
            use_container_width=True,
        )
        st.caption("PDF includes customer/vehicle details, finance structure, separate lease and loan installments, and all 1–5 year options.")

st.markdown("""
<div style="text-align:center;color:#7b8794;font-size:10px;padding:24px 0 4px;">
Vehicle Finance Rate Sheet Pro · Sales Team Edition · Verify company rates and charges before issuing
</div>
""", unsafe_allow_html=True)
