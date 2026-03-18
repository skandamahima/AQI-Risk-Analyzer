import streamlit as st
import requests
from utils.theme import inject_background

st.set_page_config(page_title="AQI Chatbot", layout="centered")

inject_background()

# ── Extra CSS ─────────────────────────────────────────────────────────────────
st.markdown("""
<style>
.user-bubble {
    background: rgba(14, 165, 233, 0.25);
    color: #f1f5f9;
    padding: 12px 18px;
    border-radius: 18px 18px 4px 18px;
    margin: 6px 0 6px 80px;
    font-size: 0.95rem;
    line-height: 1.6;
    border: 1px solid rgba(14,165,233,0.4);
    box-shadow: 0 2px 12px rgba(0,0,0,0.3);
}
.bot-bubble {
    background: rgba(15, 23, 42, 0.6);
    color: #f1f5f9;
    padding: 12px 18px;
    border-radius: 18px 18px 18px 4px;
    margin: 6px 80px 6px 0;
    font-size: 0.95rem;
    line-height: 1.6;
    border: 1px solid rgba(14,165,233,0.2);
    backdrop-filter: blur(10px);
    box-shadow: 0 2px 12px rgba(0,0,0,0.25);
}
.label-user {
    text-align: right;
    font-size: 0.72rem;
    color: #94a3b8 !important;
    margin: 2px 6px;
}
.label-bot {
    font-size: 0.72rem;
    color: #94a3b8 !important;
    margin: 2px 6px;
}
.year-card {
    background: rgba(15, 23, 42, 0.7);
    border: 1px solid rgba(14,165,233,0.35);
    border-radius: 14px;
    padding: 20px 24px;
    backdrop-filter: blur(12px);
    margin-bottom: 8px;
}
.year-badge {
    display: inline-block;
    background: linear-gradient(135deg, #0ea5e9, #6366f1);
    color: white;
    font-size: 1.6rem;
    font-weight: 800;
    padding: 6px 22px;
    border-radius: 30px;
    margin-bottom: 10px;
    letter-spacing: 1px;
}
.year-mode-tag {
    font-size: 0.78rem;
    padding: 3px 12px;
    border-radius: 20px;
    margin-left: 10px;
    font-weight: 600;
}
.tag-past   { background: rgba(100,180,100,0.2); color: #86efac; border: 1px solid #86efac55; }
.tag-now    { background: rgba(14,165,233,0.2);  color: #38bdf8; border: 1px solid #38bdf855; }
.tag-future { background: rgba(239,68,68,0.2);   color: #fca5a5; border: 1px solid #fca5a555; }
</style>
""", unsafe_allow_html=True)

# ── Header ────────────────────────────────────────────────────────────────────
st.title("🌬️ AQI Chatbot")
st.markdown("Ask me anything about air quality, pollutants, and health impacts in Bengaluru.")
st.divider()

# ══════════════════════════════════════════════════════════════════════════════
# SECTION 1 — YEAR EXPLORER
# ══════════════════════════════════════════════════════════════════════════════
st.subheader("📅 Bengaluru AQI Year Explorer")
st.markdown("Drag the slider to explore historical data or future predictions for any year.")

selected_year = st.slider(
    "Select Year",
    min_value=2005,
    max_value=2040,
    value=2024,
    step=1,
    help="Years before 2026 = historical analysis. 2026 = live. After 2026 = AI forecast."
)

# Determine mode
CURRENT_YEAR = 2026
if selected_year < CURRENT_YEAR:
    mode = "past"
    mode_label = "Historical Analysis"
    mode_tag = "tag-past"
elif selected_year == CURRENT_YEAR:
    mode = "now"
    mode_label = "Live / Current"
    mode_tag = "tag-now"
else:
    mode = "future"
    mode_label = "AI Forecast"
    mode_tag = "tag-future"

# Show the year badge
st.markdown(f"""
<div class="year-card">
    <div>
        <span class="year-badge">{selected_year}</span>
        <span class="year-mode-tag {mode_tag}">{mode_label}</span>
    </div>
</div>
""", unsafe_allow_html=True)

# Cache key so we don't re-call API on every widget interaction
year_cache_key = f"year_analysis_{selected_year}"

if st.button("🔍 Analyse This Year", key="analyse_year"):
    st.session_state[year_cache_key] = None  # force refresh

if year_cache_key not in st.session_state or st.session_state[year_cache_key] is None:

    # Build current live context
    live_snippet = ""
    if "predicted_aqi" in st.session_state:
        live_snippet = f"For reference, today's (2026) live predicted AQI in Bengaluru is {round(st.session_state['predicted_aqi'], 1)}."

    if mode == "past":
        prompt = f"""You are an expert air quality data analyst for Indian cities.
Provide a detailed year-in-review of Bengaluru's air quality for the year {selected_year}.
Cover: approximate average AQI range, dominant pollutants (PM2.5, PM10, NO2, CO, SO2),
key pollution events or seasons, major contributing factors (traffic, industry, construction, weather),
and how it compared to the years just before it.
{live_snippet}
Write in 5–6 warm, factual, flowing sentences. No bullet points. No disclaimers."""

    elif mode == "now":
        prompt = f"""You are an expert air quality advisor for Bengaluru.
{live_snippet}
Describe Bengaluru's current (2026) air quality situation in detail —
dominant pollutants, typical seasonal patterns right now, health advisory,
and what residents should be doing today to protect themselves.
Write in 5–6 warm, factual, flowing sentences. No bullet points. No disclaimers."""

    else:  # future
        years_ahead = selected_year - CURRENT_YEAR
        prompt = f"""You are a predictive air quality modelling expert specializing in Indian megacities.
Based on current pollution trends, urban growth projections, EV adoption rates, policy interventions,
and climate change trajectories for Bengaluru, forecast what the city's air quality will likely look like in {selected_year}
({years_ahead} years from now).
Cover: predicted AQI range, which pollutants will be dominant, what will have improved vs worsened,
impact of expected population growth and infrastructure changes, and what health risks residents may face.
{live_snippet}
Be specific and data-driven. Write in 5–6 flowing sentences. No bullet points. No disclaimers. Frame it as a confident expert forecast."""

    with st.spinner(f"Analysing {selected_year}..."):
        GROQ_API_KEY = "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"
        try:
            resp = requests.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers={"Authorization": f"Bearer {GROQ_API_KEY}", "Content-Type": "application/json"},
                json={
                    "model": "llama-3.3-70b-versatile",
                    "max_tokens": 600,
                    "messages": [
                        {"role": "system", "content": "You are a world-class air quality expert for Indian cities. Give precise, warm, insightful analysis."},
                        {"role": "user", "content": prompt}
                    ]
                }
            )
            result = resp.json()["choices"][0]["message"]["content"].strip()
        except Exception as e:
            result = f"⚠️ Could not generate analysis: {e}"

    st.session_state[year_cache_key] = result

# Display cached result
if st.session_state.get(year_cache_key):
    st.markdown(
        f'<div class="bot-bubble" style="margin: 12px 0;">{st.session_state[year_cache_key]}</div>',
        unsafe_allow_html=True
    )

st.divider()

# ══════════════════════════════════════════════════════════════════════════════
# SECTION 2 — FREE CHAT
# ══════════════════════════════════════════════════════════════════════════════
st.subheader("💬 Ask the AQI Bot")

# Session state
if "chat_history" not in st.session_state:
    st.session_state.chat_history = []
if "pending_question" not in st.session_state:
    st.session_state.pending_question = ""

# Quick questions
st.markdown("**💡 Quick Questions**")
quick_questions = [
    "Which gas contributes most to pollution?",
    "What does PM2.5 do to lungs?",
    "Is NO2 dangerous indoors?",
    "Safe AQI level for children?",
    "How does CO affect the body?",
    "What is AQI and how is it calculated?",
]
cols = st.columns(3)
for i, q in enumerate(quick_questions):
    if cols[i % 3].button(q, key=f"quick_{i}"):
        st.session_state.pending_question = q

st.divider()

# Chat history display
for msg in st.session_state.chat_history:
    if msg["role"] == "user":
        st.markdown(
            f'<div class="label-user">You</div><div class="user-bubble">{msg["content"]}</div>',
            unsafe_allow_html=True
        )
    else:
        st.markdown(
            f'<div class="label-bot">🤖 AQI Bot</div><div class="bot-bubble">{msg["content"]}</div>',
            unsafe_allow_html=True
        )

# Input
user_input = st.chat_input("Ask about any gas, pollutant, or AQI topic...")
question = st.session_state.pending_question or user_input


def ask_bot(question, history):
    GROQ_API_KEY = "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"

    live_context = ""
    if "predicted_aqi" in st.session_state:
        aqi = round(st.session_state["predicted_aqi"], 1)
        if aqi <= 50:    cat = "Good"
        elif aqi <= 100: cat = "Satisfactory"
        elif aqi <= 200: cat = "Moderate"
        elif aqi <= 300: cat = "Poor"
        elif aqi <= 400: cat = "Very Poor"
        else:            cat = "Severe"
        live_context += f"\n\nLIVE DATA (fetched right now from OpenAQ sensors in Bengaluru):"
        live_context += f"\n- Predicted AQI: {aqi} — Category: {cat}"

    if "pollutants" in st.session_state:
        p = st.session_state["pollutants"]
        live_context += f"\n- PM2.5 : {round(p.get('PM2.5', 0), 2)} µg/m³"
        live_context += f"\n- PM10  : {round(p.get('PM10',  0), 2)} µg/m³"
        live_context += f"\n- NO2   : {round(p.get('NO2',   0), 2)} µg/m³"
        live_context += f"\n- CO    : {round(p.get('CO',    0), 2)} mg/m³"
        live_context += f"\n- SO2   : {round(p.get('SO2',   0), 2)} µg/m³"
        live_context += "\n\nIMPORTANT: When the user asks about current or today's air quality, ALWAYS use this live data. Never say you lack real-time data."

    system_prompt = f"""You are an expert air quality scientist and public health advisor specializing in Indian cities, especially Bengaluru.
You have deep knowledge of all air pollutants (PM2.5, PM10, NO2, SO2, CO, O3), India's CPCB AQI standard,
health impacts by age group, seasonal pollution patterns, and practical protection tips.
{live_context}

Keep responses concise (3-5 sentences), warm, and scientifically accurate.
Use simple language. If unrelated to air quality or health, politely redirect.
Never use bullet points. Write in flowing natural sentences."""

    messages = [{"role": "system", "content": system_prompt}]
    for h in history[-6:]:
        messages.append({"role": h["role"], "content": h["content"]})
    messages.append({"role": "user", "content": question})

    try:
        response = requests.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={"Authorization": f"Bearer {GROQ_API_KEY}", "Content-Type": "application/json"},
            json={"model": "llama-3.3-70b-versatile", "max_tokens": 400, "messages": messages}
        )
        if response.status_code != 200:
            return f"⚠️ API Error {response.status_code}: {response.text}"
        return response.json()["choices"][0]["message"]["content"].strip()
    except Exception as e:
        return f"⚠️ Could not reach the assistant: {e}"


if question:
    st.session_state.chat_history.append({"role": "user", "content": question})
    st.session_state.pending_question = ""
    with st.spinner("Thinking..."):
        reply = ask_bot(question, st.session_state.chat_history[:-1])
    st.session_state.chat_history.append({"role": "assistant", "content": reply})
    st.rerun()

if st.session_state.chat_history:
    if st.button("🗑️ Clear Chat"):
        st.session_state.chat_history = []
        st.rerun()

st.markdown("""
<div style="text-align:center; color:#94a3b8; font-size:0.78rem; margin-top:32px;">
    Powered by Llama 3.3 · Groq API · Bengaluru AQI data
</div>
""", unsafe_allow_html=True)