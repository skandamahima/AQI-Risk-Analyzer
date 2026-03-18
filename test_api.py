# pages/3_Ward_Level_Hotspot_Map.py

import streamlit as st
import pandas as pd
import numpy as np
import folium
import random
import requests
from streamlit_folium import st_folium
from sklearn.ensemble import RandomForestRegressor
from utils.model_loader import load_model
from utils.fetch_realtime_data import fetch_realtime_pollutants
from utils.theme import inject_background

st.set_page_config(page_title="Ward Level AQI Hotspot Map", layout="wide")
inject_background()

st.title("🗺️ Ward-Level AQI Hotspot Map — Bengaluru")
st.markdown(
    "Predicted AQI across **72 areas** of Bengaluru — Industrial, Residential, and Market zones. "
    "Uses live pollutant data as base + area-type adjustments to simulate ward-level predictions."
)
st.info(
    "📌 **Note:** Ward-level pollutant values are simulated based on area type "
    "(Industrial / Residential / Market) since Bengaluru does not have per-ward CPCB sensors. "
    "Base pollutant readings are anchored to today's live OpenAQ data."
)

st.divider()

# ── Groq API ──────────────────────────────────────────────────────────────────
GROQ_API_KEY = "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"   # ← same key as in app.py

def call_groq(prompt):
    try:
        response = requests.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {GROQ_API_KEY}",
                "Content-Type": "application/json",
            },
            json={
                "model": "llama-3.3-70b-versatile",
                "max_tokens": 300,
                "messages": [
                    {"role": "system", "content": "You are a concise urban air quality analyst for Bengaluru. Summarize findings in 3–4 sentences. No bullet points. No preamble."},
                    {"role": "user",   "content": prompt}
                ]
            }
        )
        if response.status_code != 200:
            return f"⚠️ AI summary unavailable."
        return response.json()["choices"][0]["message"]["content"].strip()
    except Exception as e:
        return f"⚠️ AI summary unavailable: {e}"


# ── Area classification (from notebook cells 80 / 101 / 102) ─────────────────
AREA_CLASSIFICATION = {
    # INDUSTRIAL
    "Peenya Industrial Area":                    "Industrial",
    "Attibele Industrial Area":                  "Industrial",
    "Bommasandra Industrial Area":               "Industrial",
    "Doddanakundi Industrial Area":              "Industrial",
    "EPIP / Electronics City Industrial Area":   "Industrial",
    "EOI Ghad Industrial Estate":               "Industrial",
    "Jigani Industrial Area":                    "Industrial",
    "Kadugodi-Sadaramangala Industrial Area":    "Industrial",
    "Kumbalgodu Industrial Area":                "Industrial",
    "Weerasandra Industrial Area":               "Industrial",
    "Yarandahalli Industrial Area":              "Industrial",
    "Kachanayakanahalli Industrial Estate":      "Industrial",
    "Dyavasandra Industrial Area":               "Industrial",
    "Aerospace Park / Hardware Park / IT Parks": "Industrial",
    # RESIDENTIAL
    "Indiranagar": "Residential", "Koramangala": "Residential",
    "Jayanagar": "Residential",   "BTM Layout": "Residential",
    "Basavanagudi": "Residential","Malleswaram": "Residential",
    "Banashankari": "Residential","Bannerghatta Road": "Residential",
    "HSR Layout": "Residential",  "Frazer Town": "Residential",
    "Cooke Town": "Residential",  "Whitefield": "Residential",
    "KR Puram": "Residential",    "Jeevanbimanagar": "Residential",
    "Brookefield": "Residential", "Varthur": "Residential",
    "Mahadevapura": "Residential","Rajajinagar": "Residential",
    "Mahalakshmi Layout": "Residential","Basaveshwaranagar": "Residential",
    "Nagarbhavi": "Residential",  "Nandini Layout": "Residential",
    "Kengeri": "Residential",     "Vijayanagar": "Residential",
    "Uttarahalli": "Residential", "Kamakshipalya": "Residential",
    "Hebbal": "Residential",      "Yelahanka": "Residential",
    "Thanisandra": "Residential", "Ganganagar": "Residential",
    "Hennur": "Residential",      "Sanjay Nagar": "Residential",
    "RMV Layout": "Residential",  "Sarjapur Road": "Residential",
    "Bellandur": "Residential",   "Devanahalli": "Residential",
    "Kanakapura Road": "Residential","Hosur Road": "Residential",
    "Tumkur Road": "Residential",
    # MARKET
    "Commercial Street": "Market", "Chickpet Market": "Market",
    "KR Market": "Market",         "Gandhi Bazaar": "Market",
    "Jayanagar 4th Block": "Market","SP Road": "Market",
    "Avenue Road": "Market",        "Brigade Road": "Market",
    "Residency Road": "Market",     "MG Road": "Market",
    "Majestic Market": "Market",    "Malleshwaram Market": "Market",
    "Yeshwanthpur Market": "Market","Hebbal Flyover Market": "Market",
    "APMC Yard": "Market",          "Orion Mall": "Market",
    "Phoenix Marketcity": "Market", "UB City Mall": "Market",
    "Forum Koramangala": "Market",
}

# ── Coordinates (from notebook cell 103) ─────────────────────────────────────
AREA_COORDINATES = {
    "Peenya Industrial Area": [13.0285, 77.5195],
    "Attibele Industrial Area": [12.7836, 77.7725],
    "Bommasandra Industrial Area": [12.8167, 77.6900],
    "Doddanakundi Industrial Area": [12.9719, 77.6974],
    "EPIP / Electronics City Industrial Area": [12.8399, 77.6770],
    "EOI Ghad Industrial Estate": [13.0300, 77.5400],
    "Jigani Industrial Area": [12.7765, 77.6323],
    "Kadugodi-Sadaramangala Industrial Area": [12.9986, 77.7608],
    "Kumbalgodu Industrial Area": [12.9013, 77.3940],
    "Weerasandra Industrial Area": [12.8342, 77.6633],
    "Yarandahalli Industrial Area": [12.8120, 77.6985],
    "Kachanayakanahalli Industrial Estate": [12.8327, 77.6889],
    "Dyavasandra Industrial Area": [12.9994, 77.6905],
    "Aerospace Park / Hardware Park / IT Parks": [13.0943, 77.6456],
    "Indiranagar": [12.9719, 77.6412],   "Koramangala": [12.9279, 77.6271],
    "Jayanagar": [12.9250, 77.5938],     "BTM Layout": [12.9166, 77.6101],
    "Basavanagudi": [12.9417, 77.5730],  "Malleswaram": [13.0035, 77.5690],
    "Banashankari": [12.9255, 77.5468],  "Bannerghatta Road": [12.8937, 77.5970],
    "HSR Layout": [12.9116, 77.6474],    "Frazer Town": [13.0003, 77.6156],
    "Cooke Town": [13.0025, 77.6173],    "Whitefield": [12.9698, 77.7500],
    "KR Puram": [13.0080, 77.6950],      "Jeevanbimanagar": [12.9688, 77.6592],
    "Brookefield": [12.9692, 77.7120],   "Varthur": [12.9400, 77.7500],
    "Mahadevapura": [12.9920, 77.6890],  "Rajajinagar": [12.9916, 77.5553],
    "Mahalakshmi Layout": [13.0143, 77.5468],"Basaveshwaranagar": [12.9970, 77.5383],
    "Nagarbhavi": [12.9650, 77.5070],    "Nandini Layout": [13.0104, 77.5250],
    "Kengeri": [12.9141, 77.4871],       "Vijayanagar": [12.9719, 77.5360],
    "Uttarahalli": [12.9030, 77.5456],   "Kamakshipalya": [12.9814, 77.5250],
    "Hebbal": [13.0352, 77.5970],        "Yelahanka": [13.1007, 77.5963],
    "Thanisandra": [13.0491, 77.6235],   "Ganganagar": [13.0210, 77.5950],
    "Hennur": [13.0418, 77.6420],        "Sanjay Nagar": [13.0252, 77.5749],
    "RMV Layout": [13.0426, 77.5750],    "Sarjapur Road": [12.9022, 77.7044],
    "Bellandur": [12.9255, 77.6762],     "Devanahalli": [13.2475, 77.7139],
    "Kanakapura Road": [12.8850, 77.5660],"Hosur Road": [12.8777, 77.6320],
    "Tumkur Road": [13.0280, 77.4850],
    "Commercial Street": [12.9820, 77.6080],"Chickpet Market": [12.9661, 77.5736],
    "KR Market": [12.9655, 77.5760],     "Gandhi Bazaar": [12.9457, 77.5703],
    "Jayanagar 4th Block": [12.9256, 77.5820],"SP Road": [12.9672, 77.5820],
    "Avenue Road": [12.9675, 77.5767],   "Brigade Road": [12.9716, 77.6068],
    "Residency Road": [12.9669, 77.6005],"MG Road": [12.9756, 77.6046],
    "Majestic Market": [12.9767, 77.5713],"Malleshwaram Market": [13.0040, 77.5690],
    "Yeshwanthpur Market": [13.0287, 77.5510],"Hebbal Flyover Market": [13.0358, 77.5970],
    "APMC Yard": [13.0278, 77.5734],     "Orion Mall": [13.0116, 77.5550],
    "Phoenix Marketcity": [12.9977, 77.6964],"UB City Mall": [12.9716, 77.5952],
    "Forum Koramangala": [12.9344, 77.6110],
}


# ── Fetch live base pollutants ────────────────────────────────────────────────
@st.cache_data(ttl=300)
def get_live_pollutants():
    try:
        return fetch_realtime_pollutants(), None
    except Exception as e:
        # fallback values if API fails
        return {"PM2.5": 45.87, "PM10": 214.28, "NO2": 8.91, "CO": 0.57, "SO2": 1.21}, str(e)

with st.spinner("🔄 Fetching live pollutant data..."):
    live_pollutants, poll_error = get_live_pollutants()

if poll_error:
    st.warning(f"⚠️ Using fallback pollutant values. ({poll_error})")
else:
    st.success("✅ Live pollutant data loaded — ward predictions anchored to today's Bengaluru readings.")


# ── Generate ward-level pollutants anchored to live data ─────────────────────
def generate_ward_pollutants(area_name, area_type, live_base):
    """
    Generate UNIQUE pollutant values per area by seeding on area NAME (not type).
    This ensures each ward gets different values while staying realistic
    for its zone type. Values are anchored to today's live OpenAQ data.
    """
    # Seed on area name so each area always gets the same unique values
    # but different from every other area
    rng = np.random.default_rng(seed=abs(hash(area_name)) % (2**31))

    if area_type == "Industrial":
        # Industrial zones: significantly higher pollution
        # Each pollutant has its own independent random factor
        pm25 = live_base["PM2.5"] * rng.uniform(1.5, 2.8)
        pm10 = live_base["PM10"]  * rng.uniform(1.3, 2.2)
        no2  = live_base["NO2"]   * rng.uniform(1.8, 4.0)
        so2  = live_base["SO2"]   * rng.uniform(2.0, 5.0)
        co   = live_base["CO"]    * rng.uniform(1.8, 3.5)

    elif area_type == "Market":
        # Market/commercial zones: moderate-high due to traffic + crowd
        pm25 = live_base["PM2.5"] * rng.uniform(1.1, 1.9)
        pm10 = live_base["PM10"]  * rng.uniform(1.0, 1.7)
        no2  = live_base["NO2"]   * rng.uniform(1.3, 2.8)
        so2  = live_base["SO2"]   * rng.uniform(1.0, 2.2)
        co   = live_base["CO"]    * rng.uniform(1.2, 2.2)

    else:  # Residential
        # Residential: lower but still varies by location (proximity to roads etc)
        pm25 = live_base["PM2.5"] * rng.uniform(0.5, 1.3)
        pm10 = live_base["PM10"]  * rng.uniform(0.4, 1.2)
        no2  = live_base["NO2"]   * rng.uniform(0.6, 1.5)
        so2  = live_base["SO2"]   * rng.uniform(0.5, 1.4)
        co   = live_base["CO"]    * rng.uniform(0.4, 1.2)

    return round(pm25, 2), round(pm10, 2), round(no2, 2), round(so2, 2), round(co, 2)


# ── AQI helper functions ──────────────────────────────────────────────────────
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

def marker_color(v):
    if v <= 50:    return "green"
    elif v <= 100: return "lightgreen"
    elif v <= 200: return "orange"
    elif v <= 300: return "red"
    else:          return "darkred"


# ── Predict AQI for all areas using the SAME model as app.py ─────────────────
@st.cache_data(ttl=300)
def predict_all_wards(live_pollutants_tuple):
    live_p = dict(zip(["PM2.5","PM10","NO2","SO2","CO"], live_pollutants_tuple))

    # Load the same trained Random Forest model
    df_hist   = pd.read_csv("data/bengaluru_aqi_predictions.csv")
    aqi_series = df_hist["AQI"].dropna().values
    aqi_lag1  = float(aqi_series[-1])
    aqi_lag2  = float(aqi_series[-2])
    aqi_roll3 = float(aqi_series[-3:].mean())
    aqi_roll7 = float(aqi_series[-7:].mean())

    model, feature_names = load_model()

    results = []
    np.random.seed(42)

    for area, area_type in AREA_CLASSIFICATION.items():
        pm25, pm10, no2, so2, co = generate_ward_pollutants(area, area_type, live_p)

        # Use same 9 features as main model
        input_data = {
            "AQI_lag1":  aqi_lag1,
            "AQI_lag2":  aqi_lag2,
            "AQI_roll3": aqi_roll3,
            "AQI_roll7": aqi_roll7,
            "PM2.5": pm25, "PM10": pm10,
            "NO2": no2,    "CO": co,
            "SO2": so2,
        }
        input_df      = pd.DataFrame([input_data])[feature_names]
        predicted_aqi = round(float(model.predict(input_df)[0]), 1)

        results.append({
            "Area":          area,
            "Type":          area_type,
            "PM2.5":         pm25,
            "PM10":          pm10,
            "NO2":           no2,
            "SO2":           so2,
            "CO":            co,
            "Predicted AQI": predicted_aqi,
            "Category":      aqi_label(predicted_aqi),
        })

    return pd.DataFrame(results).sort_values("Predicted AQI", ascending=False).reset_index(drop=True)


# Convert live_pollutants dict to tuple for caching
poll_tuple = (
    live_pollutants["PM2.5"], live_pollutants["PM10"],
    live_pollutants["NO2"],   live_pollutants["SO2"],
    live_pollutants["CO"]
)

with st.spinner("🔮 Predicting AQI for all 72 Bengaluru areas..."):
    results_df = predict_all_wards(poll_tuple)

st.divider()

# ── Filters ───────────────────────────────────────────────────────────────────
st.subheader("🔍 Filter Areas")
fcol1, fcol2 = st.columns(2)

with fcol1:
    type_filter = st.multiselect(
        "Filter by Area Type",
        ["Industrial", "Residential", "Market"],
        default=["Industrial", "Residential", "Market"]
    )
with fcol2:
    aqi_range = st.slider(
        "Filter by Predicted AQI Range",
        min_value=0, max_value=500,
        value=(0, 500), step=10
    )

filtered_df = results_df[
    (results_df["Type"].isin(type_filter)) &
    (results_df["Predicted AQI"] >= aqi_range[0]) &
    (results_df["Predicted AQI"] <= aqi_range[1])
]

# ── Summary metrics ───────────────────────────────────────────────────────────
st.divider()
st.subheader("📊 Summary")

m1, m2, m3, m4, m5 = st.columns(5)
m1.metric("Total Areas",      len(filtered_df))
m2.metric("Highest AQI",      f"{filtered_df['Predicted AQI'].max()}", delta=filtered_df.iloc[0]['Area'] if len(filtered_df) else "-")
m3.metric("Lowest AQI",       f"{filtered_df['Predicted AQI'].min()}")
m4.metric("Average AQI",      f"{round(filtered_df['Predicted AQI'].mean(), 1)}")
m5.metric("Severe/Very Poor", len(filtered_df[filtered_df["Predicted AQI"] > 200]))

st.divider()

# ── Folium Map ────────────────────────────────────────────────────────────────
st.subheader("🗺️ Interactive AQI Hotspot Map")
st.caption("Click on any marker to see area name, type, and predicted AQI.")

bangalore_map = folium.Map(location=[12.9716, 77.5946], zoom_start=11)

# Color legend
legend_html = """
<div style="position: fixed; bottom: 30px; left: 30px; z-index: 1000;
     background: white; padding: 12px; border-radius: 8px; font-size: 13px;
     border: 2px solid #ccc; box-shadow: 2px 2px 6px rgba(0,0,0,0.3);">
<b>AQI Legend</b><br>
🟢 Good (0–50)<br>
🟡 Satisfactory (51–100)<br>
🟠 Moderate (101–200)<br>
🔴 Poor (201–300)<br>
⚫ Very Poor / Severe (300+)
</div>
"""
bangalore_map.get_root().html.add_child(folium.Element(legend_html))

for _, row in filtered_df.iterrows():
    area = row["Area"]
    if area not in AREA_COORDINATES:
        continue
    lat, lon = AREA_COORDINATES[area]

    popup_html = f"""
    <div style='font-family:sans-serif; min-width:180px'>
        <b style='font-size:14px'>{area}</b><br>
        <span style='color:gray'>Type: {row['Type']}</span><br><br>
        <b>Predicted AQI: <span style='color:{aqi_color_hex(row["Predicted AQI"])}'>{row['Predicted AQI']}</span></b>
        &nbsp;({row['Category']})<br><br>
        PM2.5: {row['PM2.5']} µg/m³ &nbsp;|&nbsp; PM10: {row['PM10']} µg/m³<br>
        NO2: {row['NO2']} µg/m³ &nbsp;|&nbsp; SO2: {row['SO2']} µg/m³ &nbsp;|&nbsp; CO: {row['CO']} mg/m³
    </div>
    """

    folium.CircleMarker(
        location=[lat, lon],
        radius=10,
        color=aqi_color_hex(row["Predicted AQI"]),
        fill=True,
        fill_color=aqi_color_hex(row["Predicted AQI"]),
        fill_opacity=0.8,
        popup=folium.Popup(popup_html, max_width=250),
        tooltip=f"{area} | AQI: {row['Predicted AQI']} ({row['Category']})"
    ).add_to(bangalore_map)

st_folium(bangalore_map, width=1200, height=580)

st.divider()

# ── Top 10 Most Polluted ──────────────────────────────────────────────────────
st.subheader("🚨 Top 10 Most Polluted Areas")
top10 = filtered_df.head(10)[["Area", "Type", "Predicted AQI", "Category", "PM2.5", "PM10"]]
st.dataframe(
    top10.style.background_gradient(subset=["Predicted AQI"], cmap="RdYlGn_r"),
    use_container_width=True, hide_index=True
)

# ── Full data table ───────────────────────────────────────────────────────────
with st.expander("📋 View All Area Predictions"):
    st.dataframe(
        filtered_df.style.background_gradient(subset=["Predicted AQI"], cmap="RdYlGn_r"),
        use_container_width=True, hide_index=True
    )

st.divider()

# ── AI Summary ────────────────────────────────────────────────────────────────
st.subheader("🤖 AI Hotspot Analysis")

top3  = results_df.head(3)["Area"].tolist()
bot3  = results_df.tail(3)["Area"].tolist()
avg   = round(results_df["Predicted AQI"].mean(), 1)
worst = results_df.iloc[0]

cache_key = f"ward_{round(avg)}_{worst['Area']}"
if st.session_state.get("ward_cache_key") != cache_key:
    with st.spinner("🤖 Generating AI hotspot analysis..."):
        prompt = f"""Today's ward-level AQI predictions for Bengaluru show:
- Average AQI across all areas: {avg}
- Top 3 most polluted areas: {', '.join(top3)}
- Top 3 cleanest areas: {', '.join(bot3)}
- Most polluted: {worst['Area']} ({worst['Type']} zone) with AQI {worst['Predicted AQI']}
- Number of areas with AQI > 200 (Poor or worse): {len(results_df[results_df['Predicted AQI'] > 200])}
- Industrial zones average AQI: {round(results_df[results_df['Type']=='Industrial']['Predicted AQI'].mean(), 1)}
- Residential zones average AQI: {round(results_df[results_df['Type']=='Residential']['Predicted AQI'].mean(), 1)}
- Market zones average AQI: {round(results_df[results_df['Type']=='Market']['Predicted AQI'].mean(), 1)}

Summarize the key hotspot findings for Bengaluru today. Mention which zone type is most affected, name the worst areas, and suggest which areas residents should avoid or take precautions in."""

        ward_summary = call_groq(prompt)
    st.session_state["ward_cache_key"] = cache_key
    st.session_state["ward_summary"]   = ward_summary
else:
    ward_summary = st.session_state["ward_summary"]

st.info(ward_summary)

# ── Sources ───────────────────────────────────────────────────────────────────
st.divider()
with st.expander("📚 Methodology & Notes"):
    st.markdown("""
    **How ward-level AQI is predicted:**
    1. Live PM2.5, PM10, NO2, SO2, CO values are fetched from OpenAQ for Bengaluru
    2. Each ward is assigned an area type (Industrial / Residential / Market)
    3. Ward-level pollutants are generated by applying area-type multipliers to the live base values
       - Industrial zones: 1.6×–2.5× higher than city average
       - Market zones: 1.2×–1.8× higher than city average
       - Residential zones: 0.7×–1.2× of city average
    4. These ward pollutants + historical AQI lag/rolling features are fed into the **same Random Forest model** used in the main prediction page
    5. The model outputs a predicted AQI for each ward

    **Area coordinates:** Manually verified lat/long for each Bengaluru ward/area.

    **Limitation:** True ward-level prediction requires per-ward sensors (only ~10 exist in Bengaluru via CPCB/OpenAQ). This simulation is a reasonable approximation for demonstration purposes.
    """)