# pages/4_Export_and_Alerts.py

import io
import requests
import pandas as pd
from datetime import datetime
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.lib.enums import TA_CENTER
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer,
    Table, TableStyle, HRFlowable
)
import streamlit as st
from utils.fetch_realtime_data import fetch_realtime_pollutants
from utils.risk_logic import get_risk_level
from utils.model_loader import load_model
from utils.theme import inject_background

st.set_page_config(page_title="Export & Alerts", layout="centered")
inject_background()

st.title("📤 Export & Alert System")
st.markdown("Send real SMS alerts to any Indian number and download your personalized AQI PDF report.")
st.divider()

# ══════════════════════════════════════════════════════════════════════════════
# CONFIG
# ══════════════════════════════════════════════════════════════════════════════
GROQ_API_KEY  = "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"
TWILIO_SID      = "AC986e3ae1508513fadc21848c6d5f1742"
TWILIO_TOKEN    = "c2f31278dbbdc564517a64a07dc5f5f5"
TWILIO_FROM     = "(931) 340-8640"   # e.g. "+12015551234"

# ══════════════════════════════════════════════════════════════════════════════
# HELPERS
# ══════════════════════════════════════════════════════════════════════════════
def aqi_label(v):
    if v <= 50:    return "Good"
    elif v <= 100: return "Satisfactory"
    elif v <= 200: return "Moderate"
    elif v <= 300: return "Poor"
    elif v <= 400: return "Very Poor"
    else:          return "Severe"

def aqi_color_hex(v):
    if v <= 50:    return "#22c55e"
    elif v <= 100: return "#86efac"
    elif v <= 200: return "#facc15"
    elif v <= 300: return "#f97316"
    elif v <= 400: return "#ef4444"
    else:          return "#7f1d1d"

def aqi_color_rl(v):
    return colors.HexColor(aqi_color_hex(v))

def risk_color(r):
    return {
        "Low Risk":      "#22c55e",
        "Moderate Risk": "#f97316",
        "High Risk":     "#ef4444"
    }[r]

def risk_icon(r):
    return {
        "Low Risk":      "✅",
        "Moderate Risk": "⚠️",
        "High Risk":     "🚨"
    }[r]


def call_groq(prompt, max_tokens=300):
    try:
        resp = requests.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {GROQ_API_KEY}",
                "Content-Type":  "application/json"
            },
            json={
                "model":      "llama-3.3-70b-versatile",
                "max_tokens": max_tokens,
                "messages": [
                    {
                        "role":    "system",
                        "content": (
                            "You are a public health advisor for Bengaluru air quality. "
                            "Be concise, warm, and practical. No bullet points."
                        )
                    },
                    {"role": "user", "content": prompt}
                ]
            },
            timeout=15
        )
        if resp.status_code != 200:
            return "AI advice currently unavailable."
        return resp.json()["choices"][0]["message"]["content"].strip()
    except Exception:
        return "AI advice currently unavailable."


def send_twilio_sms(to_number, message):
    try:
        resp = requests.post(
            f"https://api.twilio.com/2010-04-01/Accounts/{TWILIO_SID}/Messages.json",
            auth=(TWILIO_SID, TWILIO_TOKEN),
            data={"From": TWILIO_FROM, "To": to_number, "Body": message},
            timeout=15
        )
        result = resp.json()
        if resp.status_code == 201:
            return True, result.get("sid", "sent")
        else:
            return False, result.get("message", "Unknown error")
    except Exception as e:
        return False, str(e)


# ══════════════════════════════════════════════════════════════════════════════
# LOAD LIVE DATA
# ══════════════════════════════════════════════════════════════════════════════
@st.cache_data(ttl=300)
def load_live_data():
    try:
        pollutants = fetch_realtime_pollutants()
        df         = pd.read_csv("data/bengaluru_aqi_predictions.csv")
        aqi_series = df["AQI"].dropna().values
        input_data = {
            "AQI_lag1":  float(aqi_series[-1]),
            "AQI_lag2":  float(aqi_series[-2]),
            "AQI_roll3": float(aqi_series[-3:].mean()),
            "AQI_roll7": float(aqi_series[-7:].mean()),
            "PM2.5": pollutants["PM2.5"], "PM10": pollutants["PM10"],
            "NO2":   pollutants["NO2"],   "CO":   pollutants["CO"],
            "SO2":   pollutants["SO2"],
        }
        model, feature_names = load_model()
        inp_df        = pd.DataFrame([input_data])[feature_names]
        predicted_aqi = round(float(model.predict(inp_df)[0]), 1)
        return predicted_aqi, pollutants, df, None
    except Exception as e:
        fallback = {
            "PM2.5": 45.87, "PM10": 214.28,
            "NO2":   8.91,  "CO":   0.57,  "SO2": 1.21
        }
        return 163.0, fallback, None, str(e)


with st.spinner("🔄 Loading live AQI..."):
    predicted_aqi, pollutants, hist_df, load_err = load_live_data()

if load_err:
    st.warning(f"⚠️ Using fallback data — {load_err}")
else:
    st.success(
        f"✅ Live data loaded — "
        f"Predicted AQI: **{predicted_aqi}** ({aqi_label(predicted_aqi)})"
    )

st.divider()

# ══════════════════════════════════════════════════════════════════════════════
# SECTION 1 — USER PROFILE
# ══════════════════════════════════════════════════════════════════════════════
st.subheader("👤 Your Profile")

c1, c2, c3 = st.columns(3)
with c1:
    user_name = st.text_input("Your Name", value="Bengaluru Resident")
with c2:
    age_group = st.selectbox("Age Group", [
        "Infant (0–2 yrs)", "Child (3–12 yrs)", "Teen (13–17 yrs)",
        "Adult (18–60 yrs)", "Elderly (60+ yrs)"
    ], index=3)
with c3:
    health_condition = st.selectbox("Health Condition", [
        "None", "Asthma", "COPD", "Bronchitis", "Lung Cancer",
        "Heart Disease", "Diabetes", "Pregnancy", "Allergic Rhinitis"
    ])

risk = get_risk_level(predicted_aqi, age_group, health_condition)
rc   = risk_color(risk)
ri   = risk_icon(risk)

st.markdown(f"""
<div style="background:{rc}22; border-left:4px solid {rc};
     border-radius:8px; padding:12px 16px; margin-top:8px;">
  <span style="color:{rc}; font-weight:700; font-size:16px;">
    {ri} Risk Level for {user_name}: {risk}
  </span>
  <span style="color:#94a3b8; font-size:13px; margin-left:12px;">
    AQI {predicted_aqi} · {aqi_label(predicted_aqi)}
  </span>
</div>
""", unsafe_allow_html=True)

st.divider()

# ══════════════════════════════════════════════════════════════════════════════
# SECTION 2 — SEND REAL SMS via Twilio
# ══════════════════════════════════════════════════════════════════════════════
st.subheader("📲 Send Real SMS Alert (Twilio)")

st.info(
    "**Setup:** Fill in `TWILIO_SID`, `TWILIO_TOKEN`, and `TWILIO_FROM` "
    "at the top of this file with values from "
    "[console.twilio.com](https://console.twilio.com).\n\n"
    "⚠️ Trial accounts can only send to your **verified number**. "
    "Verify extra numbers at Twilio → Phone Numbers → Verified Caller IDs."
)

# Auto-generate SMS text from AI
sms_cache_key = f"sms_{round(predicted_aqi)}_{age_group}_{health_condition}"
if st.session_state.get("sms_cache_key") != sms_cache_key:
    with st.spinner("🤖 Generating alert message..."):
        sms_text = call_groq(
            f"""Write a short SMS health alert (strictly under 160 characters total).
Name: {user_name}, Age: {age_group}, Condition: {health_condition},
AQI: {predicted_aqi} ({aqi_label(predicted_aqi)}), Risk: {risk}.
Start with 'AQI Alert Bengaluru:'. Give 1 key precaution. End 'Stay safe!'
IMPORTANT: Total must be under 160 characters.""",
            max_tokens=80
        )
    st.session_state["sms_cache_key"] = sms_cache_key
    st.session_state["sms_text"]      = sms_text
else:
    sms_text = st.session_state["sms_text"]

with st.form("sms_form"):
    to_number = st.text_input(
        "Recipient Phone Number (verified in Twilio)",
        placeholder="+919876543210",
        help="Must include +91 country code and be verified in your Twilio console."
    )

    custom_msg = st.text_area(
        "Message",
        value=sms_text,
        max_chars=160,
        help="Keep under 160 characters for a single SMS."
    )

    char_count  = len(custom_msg)
    char_color  = "#ef4444" if char_count > 140 else "#64748b"
    st.markdown(
        f'<span style="color:{char_color}; font-size:12px;">'
        f'{char_count}/160 characters</span>',
        unsafe_allow_html=True
    )

    send_btn = st.form_submit_button(
        "📲 Send SMS Now", type="primary", use_container_width=True
    )

if send_btn:
    if "YOUR_TWILIO" in TWILIO_SID:
        st.error(
            "❌ Twilio credentials not configured. "
            "Fill in TWILIO_SID, TWILIO_TOKEN, TWILIO_FROM at the top of this file."
        )
    elif not to_number.strip().startswith("+"):
        st.error("❌ Phone number must start with + and country code. E.g. +919876543210")
    elif len(to_number.strip()) < 12:
        st.error("❌ Please enter a valid phone number with country code.")
    else:
        with st.spinner(f"📤 Sending SMS to {to_number}..."):
            success, result = send_twilio_sms(to_number.strip(), custom_msg)
        if success:
            st.success(f"✅ SMS sent successfully! Message SID: `{result}`")
            st.balloons()
        else:
            st.error(f"❌ SMS failed: {result}")
            if "unverified" in result.lower():
                st.warning(
                    "Go to your Twilio console → Phone Numbers → "
                    "Verified Caller IDs → add and verify this number first."
                )

st.divider()

# ══════════════════════════════════════════════════════════════════════════════
# SECTION 3 — PDF REPORT
# ══════════════════════════════════════════════════════════════════════════════
st.subheader("📄 Download Weekly AQI Report (PDF)")

# Generate AI health advice for PDF
advice_cache_key = f"pdf_{round(predicted_aqi)}_{age_group}_{health_condition}"
if st.session_state.get("advice_cache_key") != advice_cache_key:
    with st.spinner("🤖 Generating health advice for report..."):
        ai_advice = call_groq(
            f"""Write a 4-sentence personalized health advisory for a PDF report.
User: {user_name}, Age: {age_group}, Condition: {health_condition}.
AQI: {predicted_aqi} ({aqi_label(predicted_aqi)}), Risk: {risk}.
PM2.5: {round(pollutants['PM2.5'],1)} µg/m3, PM10: {round(pollutants['PM10'],1)} µg/m3.
Mention the most dangerous pollutant for their condition.
Give 2-3 specific precautions. End with when to seek medical help.
No bullet points. No preamble.""",
            max_tokens=300
        )
    st.session_state["advice_cache_key"] = advice_cache_key
    st.session_state["ai_advice"]        = ai_advice
else:
    ai_advice = st.session_state["ai_advice"]


def build_pdf():
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=A4,
        rightMargin=2*cm, leftMargin=2*cm,
        topMargin=2*cm,   bottomMargin=2*cm
    )
    styles = getSampleStyleSheet()

    S = {
        "title": ParagraphStyle("T", parent=styles["Title"],
            fontSize=20, textColor=colors.HexColor("#0f172a"),
            alignment=TA_CENTER, spaceAfter=3),
        "sub": ParagraphStyle("S", parent=styles["Normal"],
            fontSize=10, textColor=colors.HexColor("#64748b"),
            alignment=TA_CENTER, spaceAfter=10),
        "h2": ParagraphStyle("H2", parent=styles["Heading2"],
            fontSize=12, textColor=colors.HexColor("#1e293b"),
            spaceBefore=12, spaceAfter=5),
        "body": ParagraphStyle("B", parent=styles["Normal"],
            fontSize=9, textColor=colors.HexColor("#334155"),
            leading=14, spaceAfter=5),
        "foot": ParagraphStyle("F", parent=styles["Normal"],
            fontSize=7, textColor=colors.HexColor("#94a3b8"),
            alignment=TA_CENTER),
    }

    def HR():
        return HRFlowable(
            width="100%", thickness=1,
            color=colors.HexColor("#e2e8f0"),
            spaceAfter=8, spaceBefore=4
        )
    def SP(h=0.3):
        return Spacer(1, h * cm)

    story = []

    # Title
    story += [
        SP(0.2),
        Paragraph("Bengaluru AQI Health Report", S["title"]),
        Paragraph(
            f"Generated: {datetime.now().strftime('%d %B %Y, %I:%M %p')} | "
            f"Personalized for: <b>{user_name}</b>",
            S["sub"]
        ),
        HR(), SP(0.2),
    ]

    # Profile
    story.append(Paragraph("Your Profile", S["h2"]))
    p_tbl = Table([
        ["Name",      user_name,         "Age Group",  age_group],
        ["Condition", health_condition,   "Risk Level",
         Paragraph(
             f'<font color="{risk_color(risk)}"><b>{risk}</b></font>',
             S["body"]
         )],
    ], colWidths=[3*cm, 6.5*cm, 3*cm, 4.5*cm])
    p_tbl.setStyle(TableStyle([
        ("FONTNAME",       (0,0), (-1,-1), "Helvetica"),
        ("FONTNAME",       (0,0), (0,-1),  "Helvetica-Bold"),
        ("FONTNAME",       (2,0), (2,-1),  "Helvetica-Bold"),
        ("FONTSIZE",       (0,0), (-1,-1), 9),
        ("GRID",           (0,0), (-1,-1), 0.4, colors.HexColor("#e2e8f0")),
        ("PADDING",        (0,0), (-1,-1), 7),
        ("ROWBACKGROUNDS", (0,0), (-1,-1),
         [colors.HexColor("#f8fafc"), colors.HexColor("#f1f5f9")]),
    ]))
    story += [p_tbl, SP()]

    # Today's AQI
    story.append(Paragraph("Today's Predicted AQI — Bengaluru", S["h2"]))
    a_tbl = Table([
        ["Predicted AQI", "Category",
         "PM2.5",         "PM10",
         "NO2",           "CO",   "SO2"],
        [
            str(predicted_aqi), aqi_label(predicted_aqi),
            f"{round(pollutants['PM2.5'],1)}",
            f"{round(pollutants['PM10'],1)}",
            f"{round(pollutants['NO2'],1)}",
            f"{round(pollutants['CO'],2)}",
            f"{round(pollutants['SO2'],1)}",
        ],
    ], colWidths=[2.7*cm] * 7)
    a_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,0), colors.HexColor("#1e293b")),
        ("TEXTCOLOR",  (0,0), (-1,0), colors.white),
        ("FONTNAME",   (0,0), (-1,0), "Helvetica-Bold"),
        ("BACKGROUND", (0,1), (1,1),  aqi_color_rl(predicted_aqi)),
        ("TEXTCOLOR",  (0,1), (1,1),  colors.white),
        ("FONTNAME",   (0,1), (1,1),  "Helvetica-Bold"),
        ("FONTSIZE",   (0,1), (0,1),  13),
        ("BACKGROUND", (2,1), (-1,1), colors.HexColor("#f8fafc")),
        ("FONTSIZE",   (0,0), (-1,-1), 9),
        ("ALIGN",      (0,0), (-1,-1), "CENTER"),
        ("GRID",       (0,0), (-1,-1), 0.4, colors.HexColor("#e2e8f0")),
        ("PADDING",    (0,0), (-1,-1), 7),
    ]))
    story += [a_tbl, SP()]

    # 7-Day Trend
    story.append(Paragraph("7-Day AQI Trend (Historical)", S["h2"]))
    if hist_df is not None and "AQI" in hist_df.columns:
        last7 = hist_df.tail(7)[["Date","AQI","Predicted_AQI"]].copy()
        last7["Date"] = pd.to_datetime(last7["Date"]).dt.strftime("%d %b")
        rows = [["Date","Actual AQI","Predicted AQI","Category"]]
        for _, r in last7.iterrows():
            rows.append([
                str(r["Date"]),
                str(round(float(r["AQI"]),1)),
                str(round(float(r["Predicted_AQI"]),1)),
                aqi_label(float(r["AQI"]))
            ])
        rows.append([
            f"{datetime.now().strftime('%d %b')} (Today)",
            "Live", str(predicted_aqi), aqi_label(predicted_aqi)
        ])
        t = Table(rows, colWidths=[4*cm,4*cm,4*cm,5*cm])
        ts = TableStyle([
            ("BACKGROUND",     (0,0), (-1,0), colors.HexColor("#1e293b")),
            ("TEXTCOLOR",      (0,0), (-1,0), colors.white),
            ("FONTNAME",       (0,0), (-1,0), "Helvetica-Bold"),
            ("FONTSIZE",       (0,0), (-1,-1), 9),
            ("ALIGN",          (0,0), (-1,-1), "CENTER"),
            ("GRID",           (0,0), (-1,-1), 0.4, colors.HexColor("#e2e8f0")),
            ("PADDING",        (0,0), (-1,-1), 6),
            ("ROWBACKGROUNDS", (1,0), (-1,-1),
             [colors.HexColor("#f8fafc"), colors.HexColor("#f1f5f9")]),
        ])
        for i, row in enumerate(rows[1:], 1):
            try:
                val = float(row[1]) if row[1] != "Live" else predicted_aqi
                ts.add("BACKGROUND", (1,i), (1,i), aqi_color_rl(val))
                ts.add("TEXTCOLOR",  (1,i), (1,i), colors.white)
                ts.add("FONTNAME",   (1,i), (1,i), "Helvetica-Bold")
            except Exception:
                pass
        t.setStyle(ts)
        story += [t, SP()]
    else:
        story.append(Paragraph("Historical data not available.", S["body"]))

    # Health advice
    story.append(Paragraph("Personalized Health Advice", S["h2"]))
    story += [Paragraph(ai_advice, S["body"]), SP(0.2)]

    # SMS message sent (for record)
    story.append(Paragraph("Alert Message (Sent via SMS)", S["h2"]))
    box = Table([[Paragraph(sms_text, S["body"])]], colWidths=[17*cm])
    box.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,-1), colors.HexColor("#fef3c7")),
        ("BOX",        (0,0), (-1,-1), 1.5, colors.HexColor("#f97316")),
        ("PADDING",    (0,0), (-1,-1), 10),
    ]))
    story += [box, SP(0.3)]

    # AQI Reference
    story.append(HR())
    story.append(Paragraph("AQI Reference Guide (India Standard)", S["h2"]))
    ref = [
        ["AQI",     "Category",     "Health Impact"],
        ["0-50",    "Good",         "Air quality is satisfactory"],
        ["51-100",  "Satisfactory", "Minor discomfort for sensitive groups"],
        ["101-200", "Moderate",     "Breathing discomfort for some people"],
        ["201-300", "Poor",         "Breathing discomfort for most people"],
        ["301-400", "Very Poor",    "Respiratory illness on prolonged exposure"],
        ["401-500", "Severe",       "Affects healthy people, serious risk"],
    ]
    ref_bgs = ["#22c55e","#86efac","#facc15","#f97316","#ef4444","#7f1d1d"]
    r_t = Table(ref, colWidths=[2.5*cm,4*cm,10.5*cm])
    rs  = TableStyle([
        ("BACKGROUND", (0,0), (-1,0), colors.HexColor("#1e293b")),
        ("TEXTCOLOR",  (0,0), (-1,0), colors.white),
        ("FONTNAME",   (0,0), (-1,0), "Helvetica-Bold"),
        ("FONTSIZE",   (0,0), (-1,-1), 9),
        ("ALIGN",      (0,0), (1,-1),  "CENTER"),
        ("ALIGN",      (2,1), (2,-1),  "LEFT"),
        ("GRID",       (0,0), (-1,-1), 0.4, colors.HexColor("#e2e8f0")),
        ("PADDING",    (0,0), (-1,-1), 6),
        ("ROWBACKGROUNDS", (0,1), (-1,-1),
         [colors.HexColor("#f8fafc"), colors.HexColor("#f1f5f9")]),
    ])
    for i, bg in enumerate(ref_bgs):
        rs.add("BACKGROUND", (0,i+1), (1,i+1), colors.HexColor(bg))
        rs.add("TEXTCOLOR",  (0,i+1), (1,i+1), colors.white)
        rs.add("FONTNAME",   (0,i+1), (1,i+1), "Helvetica-Bold")
    r_t.setStyle(rs)
    story += [r_t, SP(0.4)]

    # Footer
    story.append(HR())
    story.append(Paragraph(
        f"Bengaluru AQI Prediction System | "
        f"Data Sources: OpenAQ, CPCB, WHO | "
        f"Report Date: {datetime.now().strftime('%d %B %Y')}",
        S["foot"]
    ))
    story.append(Paragraph(
        "Disclaimer: This report is for awareness purposes only. "
        "Consult a medical professional for health decisions.",
        S["foot"]
    ))

    doc.build(story)
    buf.seek(0)
    return buf


# PDF UI
st.markdown(f"""
Your report will include:
- ✅ Profile: **{user_name}** · {age_group} · {health_condition}
- 📊 Today's AQI: **{predicted_aqi}** ({aqi_label(predicted_aqi)}) · Risk: **{risk}**
- 📅 7-day historical AQI trend with color-coded values
- 💡 AI-generated personalized health advice
- 🔔 Alert message (same as SMS sent)
- 📖 AQI reference guide
""")

if st.button("🔄 Generate PDF Report", type="primary", use_container_width=True):
    with st.spinner("📄 Building your PDF..."):
        pdf_buf = build_pdf()
    st.download_button(
        label="📥 Download AQI Report PDF",
        data=pdf_buf,
        file_name=f"Bengaluru_AQI_Report_{datetime.now().strftime('%Y%m%d_%H%M')}.pdf",
        mime="application/pdf",
        use_container_width=True
    )
    st.success("✅ PDF ready — click Download above!")

st.divider()

with st.expander("🚀 Real Deployment Architecture"):
    st.markdown("""
    | Feature | Tool | Status |
    |---|---|---|
    | SMS Alerts | Twilio API | ✅ Integrated — add credentials to send |
    | PDF Report | ReportLab | ✅ Working |
    | AI Alert + Advice | Groq (Llama 3.3) | ✅ Working |
    | Daily Scheduler | APScheduler | Would auto-run at 7 AM daily |
    | Email Alerts | SendGrid / SMTP | Future feature |
    | User Database | SQLite / Firebase | Future feature |
    """)