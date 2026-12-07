import streamlit as st
import pandas as pd
import qrcode

from io import BytesIO
from datetime import datetime

from PIL import Image

from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    Image as PDFImage
)

from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.pagesizes import A4

st.set_page_config(
    page_title="Premium Vehicle Finance Quotation",
    page_icon="🚗",
    layout="wide"
)

# ------------------------------------------------
# CUSTOM CSS
# ------------------------------------------------

st.markdown("""
<style>

.stApp{
background:#f4f6f9;
}

.main-title{
font-size:40px;
font-weight:900;
color:#0f172a;
}

.card{
background:white;
padding:20px;
border-radius:15px;
box-shadow:0px 5px 15px rgba(0,0,0,.08);
margin-bottom:15px;
}

.big-number{
font-size:26px;
font-weight:800;
color:#16a34a;
}

</style>
""", unsafe_allow_html=True)

st.markdown(
"""
<div class='main-title'>
🚘 Premium Vehicle Finance Quotation System
</div>
""",
unsafe_allow_html=True
)

# ------------------------------------------------
# SIDEBAR
# ------------------------------------------------

with st.sidebar:

    st.header("Finance Settings")

    lease_rate = st.number_input(
        "Lease Rate %",
        value=26.00
    )

# ------------------------------------------------
# CUSTOMER
# ------------------------------------------------

st.subheader("Customer Information")

col1,col2 = st.columns(2)

with col1:

    customer_name = st.text_input(
        "Customer Name"
    )

    customer_phone = st.text_input(
        "Phone Number"
    )

with col2:

    vehicle_model = st.text_input(
        "Vehicle Model"
    )

    vehicle_value = st.number_input(
        "Vehicle Value",
        value=5000000.0
    )

# ------------------------------------------------
# VEHICLE IMAGE
# ------------------------------------------------

vehicle_image = st.file_uploader(
    "Vehicle Image",
    ["png","jpg","jpeg"]
)

# ------------------------------------------------
# FINANCE
# ------------------------------------------------

st.subheader("Finance Details")

col1,col2 = st.columns(2)

with col1:

    down_payment = st.number_input(
        "Down Payment",
        value=1000000.0
    )

with col2:

    years = st.selectbox(
        "Lease Period",
        [1,2,3,4,5]
    )

# ------------------------------------------------
# MONTHLY CALCULATION
# ------------------------------------------------

finance_amount = vehicle_value - down_payment

months = years * 12

total_interest = (
    finance_amount *
    lease_rate/100 *
    years
)

total_payable = (
    finance_amount +
    total_interest
)

monthly = total_payable / months

# ------------------------------------------------
# SUMMARY
# ------------------------------------------------

st.subheader("Quotation Summary")

c1,c2,c3 = st.columns(3)

with c1:

    st.metric(
        "Vehicle Value",
        f"Rs {vehicle_value:,.0f}"
    )

with c2:

    st.metric(
        "Down Payment",
        f"Rs {down_payment:,.0f}"
    )

with c3:

    st.metric(
        "Monthly Rental",
        f"Rs {monthly:,.0f}"
    )

# ------------------------------------------------
# SHOW IMAGE
# ------------------------------------------------

if vehicle_image:

    st.image(
        vehicle_image,
        use_container_width=True
    )

# ------------------------------------------------
# CUSTOMER PDF
# ------------------------------------------------

def create_customer_pdf():

    pdf_buffer = BytesIO()

    doc = SimpleDocTemplate(
        pdf_buffer,
        pagesize=A4
    )

    styles = getSampleStyleSheet()

    story=[]

    story.append(
        Paragraph(
            "VEHICLE QUOTATION",
            styles['Title']
        )
    )

    story.append(Spacer(1,20))

    story.append(
        Paragraph(
            f"Customer : {customer_name}",
            styles['Normal']
        )
    )

    story.append(
        Paragraph(
            f"Vehicle : {vehicle_model}",
            styles['Normal']
        )
    )

    story.append(
        Paragraph(
            f"Vehicle Value : Rs {vehicle_value:,.0f}",
            styles['Normal']
        )
    )

    story.append(
        Paragraph(
            f"Down Payment : Rs {down_payment:,.0f}",
            styles['Normal']
        )
    )

    story.append(Spacer(1,20))

    story.append(
        Paragraph(
            f"<b>Monthly Rental : Rs {monthly:,.0f}</b>",
            styles['Title']
        )
    )

    story.append(Spacer(1,20))

    table = Table([
        ["Required Documents"],
        ["NIC Copy"],
        ["Utility Bill"],
        ["Bank Statements"]
    ])

    table.setStyle(
        TableStyle([
            ('GRID',(0,0),(-1,-1),1,colors.black),
            ('BACKGROUND',(0,0),(-1,0),colors.lightgrey)
        ])
    )

    story.append(table)

    doc.build(story)

    pdf_buffer.seek(0)

    return pdf_buffer

# ------------------------------------------------
# PDF BUTTON
# ------------------------------------------------

if st.button("Generate Customer Quotation"):

    pdf_file = create_customer_pdf()

    st.download_button(
        "📄 Download Customer PDF",
        data=pdf_file,
        file_name=f"Quotation_{datetime.now().strftime('%Y%m%d')}.pdf",
        mime="application/pdf"
    )

st.success(
    "Customer PDF does NOT show rates, commissions, charges or internal calculations."
)