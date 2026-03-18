# AQI-Risk-Analyzer
A Streamlit web app that fetches real-time air quality data for Bengaluru, predicts AQI using a trained ML model, and gives personalized health advice based on your age group and health condition.

---

## Features

- **Live AQI Dashboard** — fetches real-time PM2.5, PM10, NO2, CO, SO2 from OpenAQ

- **ML-based AQI Prediction** — uses lag features and a trained model to predict current AQI

- **Personalized Health Risk** — risk level and AI-generated advice based on your profile

- **Health Impact Simulator** — simulate how different AQI levels affect various conditions

- **Ward-Level Hotspot Map** — interactive Folium map of pollution hotspots across Bengaluru

- **Export & Alerts** — download a PDF health report and send SMS alerts via Twilio

- **AQI Chatbot** — ask anything about air quality; includes a Year Explorer (2005–2040) for historical analysis and future forecasts

---

## Project Structure

```

AQI_Personalized_Risk_App/

├── app.py                  # Main page

├── requirements.txt

├── data/

│   └── bengaluru_aqi_predictions.csv

├── models/

│   └── aqi_model.pkl

├── pages/

│   ├── 1_Health_Impact_Simulator.py

│   ├── 2_Ward_Level_Hotspot_Map.py  (needs 3_ prefix if shown as page 3)

│   ├── 3_Ward_Level_Hotspot_Map.py

│   ├── 4_Export_and_Alerts.py

│   └── 5_AQI_Chatbot.py

├── static/

│   └── bg.jpg              # Bangalore background image

└── utils/

    ├── fetch_realtime_data.py

    ├── model_loader.py

    ├── risk_logic.py

    └── theme.py

```

---

## Setup & Run

### 1. Clone the repo

```bash

git clone https://github.com/your-username/AQI_Personalized_Risk_App.git

cd AQI_Personalized_Risk_App

```

### 2. Install dependencies

```bash

pip install -r requirements.txt

```

> If you get a permissions error on Windows, add `--user`:

> ```bash

> pip install -r requirements.txt --user

> ```

### 3. Run the app

```bash

streamlit run app.py

```

If `streamlit` isn't recognized, use:

```bash

python -m streamlit run app.py

```

App opens at `http://localhost:8501`

---

## Dependencies

```

streamlit

pandas

requests

scikit-learn

joblib

matplotlib

folium

streamlit-folium

reportlab

```

---

## API Keys Used

| Service | Purpose |

|--------|---------|

| [OpenAQ](https://openaq.org/) | Live pollutant data |

| [Groq](https://console.groq.com/) | LLM (Llama 3.3) for health advice & chatbot |

| [Twilio](https://console.twilio.com/) | SMS alerts (optional) |

> Groq API is free. Get your key at console.groq.com and replace it in `app.py` and `pages/5_AQI_Chatbot.py`.

---

## Notes

- Visit the **main `app` page first** before using the chatbot — it loads live AQI and pollutant data into session state which the chatbot uses for real-time answers.

- The Year Explorer in the chatbot uses AI to analyse years from 2005 to 2040 (historical + forecast).

- Twilio SMS is optional — the rest of the app works without it.

Folium

