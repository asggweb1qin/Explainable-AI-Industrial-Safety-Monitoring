import streamlit as st
import pandas as pd
import database
from pathlib import Path
from hardware_control import show_hardware_test
from database import (
    get_sensor_readings,
    get_ppe_detections,
    get_alerts
)

from ppe_camera import show_ppe_camera


# ==========================================
# PAGE CONFIGURATION
# ==========================================

st.set_page_config(
    page_title="Industrial Safety Monitoring",
    page_icon="🛡️",
    layout="wide"
)

BASE_DIR = Path(__file__).resolve().parent

TIMEZONE = "Asia/Kuala_Lumpur"
STALE_SECONDS = 30


# ==========================================
# SIDEBAR
# ==========================================

st.sidebar.title("🛡️ Industrial Safety")
st.sidebar.caption("AI-Driven Safety Monitoring")

mode = st.sidebar.selectbox(
    "Monitoring Mode",
    ["Live Monitoring", "Simulation Test"]
)
if mode == "Live Monitoring":
    show_hardware_test()
    
if mode == "Simulation Test":
    database.DB_NAME = BASE_DIR / "mqtt_test.db"
    st.warning("SIMULATION MODE: Test data only.")

else:
    database.DB_NAME = BASE_DIR / "industrial_safety.db"

page = st.sidebar.radio(
    "Navigation",
    [
        "Overview",
        "Sensor Monitoring",
        "PPE Detection",
        "Risk & XAI",
        "Alert History"
    ]
)

st.sidebar.divider()

st.sidebar.button("Refresh Data")

auto_refresh = st.sidebar.checkbox(
    "Auto Refresh (5 seconds)",
    value=True
)

st.sidebar.caption(
    "Industrial Safety Monitoring System"
)


# ==========================================
# HELPER FUNCTIONS
# ==========================================

def format_value(value, unit="", decimals=1):

    if pd.isna(value):
        return "Unavailable"

    return f"{float(value):.{decimals}f}{unit}"


def format_timestamp(value):

    if pd.isna(value):
        return "Unknown"

    return value.strftime("%d %b %Y, %I:%M:%S %p")


def gas_status(value):

    if pd.isna(value):
        return "Unavailable"

    if value == 0:
        return "Measurement limited"

    return "Raw ADC reading available"


def show_gas_warning(value):

    if pd.isna(value):
        st.warning(
            "Gas sensor data is unavailable."
        )

    elif value == 0:
        st.warning(
            "Gas ADC reading is zero. The signal may "
            "be below the ESP32 ADC measurement range. "
            "This does not confirm a safe environment."
        )

    else:
        st.caption(
            "Gas reading is an uncalibrated raw ADC "
            "value, not a gas concentration in ppm."
        )


def show_data_status(sensor_df):

    if mode == "Simulation Test":
        st.info("Displaying simulation test records.")
        return

    if sensor_df.empty:
        st.warning("Waiting for live sensor data.")
        return

    latest_time = sensor_df.iloc[0]["recorded_at"]

    if pd.isna(latest_time):
        st.warning("Sensor timestamp is unavailable.")
        return

    current_time = pd.Timestamp.now(tz=TIMEZONE)

    age = (
        current_time - latest_time
    ).total_seconds()

    if age < 0:
        st.warning("Check the sensor timestamp or clock.")

    elif age <= STALE_SECONDS:
        st.success("Recent sensor data received.")

    else:
        st.warning(
            f"No recent sensor update. "
            f"Last reading was {int(age)} seconds ago. "
            "Check the ESP32 and MQTT connection."
        )


# ==========================================
# MAIN DASHBOARD
# ==========================================

@st.fragment(run_every=5 if auto_refresh else None)
def display_dashboard():

    # Retrieve environmental sensor records
    sensor_df = pd.DataFrame(
        get_sensor_readings(),
        columns=[
            "reading_id",
            "temperature",
            "humidity",
            "gas_raw",
            "vibration",
            "recorded_at"
        ]
    )

    # Retrieve PPE detection records
    ppe_df = pd.DataFrame(
        get_ppe_detections(),
        columns=[
            "detection_id",
            "compliant_count",
            "violation_count",
            "recorded_at"
        ]
    )

    # Retrieve safety alerts
    alert_df = pd.DataFrame(
        get_alerts(),
        columns=[
            "alert_id",
            "alert_type",
            "severity",
            "message",
            "status",
            "recorded_at"
        ]
    )

    # Convert timestamps to Malaysian time
    for df in [sensor_df, ppe_df, alert_df]:

        df["recorded_at"] = pd.to_datetime(
            df["recorded_at"],
            utc=True,
            errors="coerce"
        ).dt.tz_convert(TIMEZONE)

        df.sort_values(
            "recorded_at",
            ascending=False,
            inplace=True
        )

    st.caption("Database records retrieved")


    # ======================================
    # PAGE 1: OVERVIEW
    # ======================================

    if page == "Overview":

        st.title("System Overview")

        st.caption(
            "Explainable AI-Driven Industrial "
            "Safety Monitoring"
        )

        show_data_status(sensor_df)

        st.subheader("Latest Environmental Readings")

        col1, col2, col3, col4 = st.columns(4)

        if sensor_df.empty:

            col1.metric("Temperature", "—")
            col2.metric("Humidity", "—")
            col3.metric("Gas (Raw ADC)", "—")
            col4.metric("Vibration", "—")

        else:

            latest = sensor_df.iloc[0]

            col1.metric(
                "Temperature",
                format_value(
                    latest["temperature"], " °C"
                )
            )

            col2.metric(
                "Humidity",
                format_value(
                    latest["humidity"], " %"
                )
            )

            col3.metric(
                "Gas (Raw ADC)",
                format_value(
                    latest["gas_raw"],
                    decimals=0
                )
            )

            col3.caption(
                gas_status(latest["gas_raw"])
            )

            if pd.isna(latest["vibration"]):

                col4.metric(
                    "Vibration",
                    "Not connected"
                )

            else:

                col4.metric(
                    "Vibration",
                    format_value(latest["vibration"])
                )

            st.caption(
                "Last recorded: "
                + format_timestamp(
                    latest["recorded_at"]
                )
            )

            show_gas_warning(latest["gas_raw"])

        st.divider()

        st.subheader("Recent Safety Alerts")

        if alert_df.empty:

            st.info(
                "No alert records available."
            )

        else:

            st.dataframe(
                alert_df.head(5),
                width="stretch",
                hide_index=True
            )

        st.caption(
            "AI risk prediction and explainability "
            "integration pending."
        )


    # ======================================
    # PAGE 2: SENSOR MONITORING
    # ======================================

    elif page == "Sensor Monitoring":

        st.title("Environmental Monitoring")

        show_data_status(sensor_df)

        if sensor_df.empty:

            st.info(
                "No sensor readings recorded yet."
            )

        else:

            latest = sensor_df.iloc[0]

            history = sensor_df.sort_values(
                "recorded_at"
            )

            st.subheader("Temperature Trend (°C)")

            st.line_chart(
                history.set_index(
                    "recorded_at"
                )["temperature"]
            )

            st.subheader("Humidity Trend (%)")

            st.line_chart(
                history.set_index(
                    "recorded_at"
                )["humidity"]
            )

            st.subheader("Gas Sensor Trend (Raw ADC)")

            st.line_chart(
                history.set_index(
                    "recorded_at"
                )["gas_raw"]
            )

            show_gas_warning(latest["gas_raw"])

            st.caption(
                "Historical zero readings may represent "
                "signals below the ADC measurement range. "
                "Gas concentration has not been calibrated."
            )

            st.subheader("Sensor Reading History")

            st.dataframe(
                sensor_df,
                width="stretch",
                hide_index=True
            )


    # ======================================
    # PAGE 3: PPE DETECTION
    # ======================================

    elif page == "PPE Detection":

        st.title("PPE Detection")

        st.caption("YOLO11n Helmet Detection")

        if mode == "Live Monitoring":

            show_ppe_camera()

        else:

            st.info(
                "Switch to Live Monitoring "
                "to enable the camera."
            )

        st.divider()

        st.subheader(
            "Latest Recorded PPE Detection"
        )

        col1, col2 = st.columns(2)

        if ppe_df.empty:

            col1.metric("Helmet Compliant", "—")
            col2.metric("Helmet Violation", "—")

        else:

            latest = ppe_df.iloc[0]

            col1.metric(
                "Helmet Compliant",
                int(latest["compliant_count"])
            )

            col2.metric(
                "Helmet Violation",
                int(latest["violation_count"])
            )

            st.caption(
                "Last recorded: "
                + format_timestamp(
                    latest["recorded_at"]
                )
            )

        st.subheader("Detection History")

        if ppe_df.empty:

            st.info(
                "No PPE detection records yet."
            )

        else:

            st.dataframe(
                ppe_df,
                width="stretch",
                hide_index=True
            )


    # ======================================
    # PAGE 4: RISK AND XAI
    # ======================================

    elif page == "Risk & XAI":

        st.title("AI Risk Assessment")

        st.caption(
            "Environmental and PPE-Based "
            "Risk Prediction"
        )

        st.subheader("Current Risk Level")

        st.metric(
            "Predicted Risk",
            "Not assessed"
        )

        st.info(
            "The risk prediction model "
            "has not been integrated yet."
        )

        st.divider()

        st.subheader("Available Input Data")

        col1, col2, col3 = st.columns(3)

        if sensor_df.empty:

            col1.metric("Temperature", "—")
            col2.metric("Humidity", "—")
            col3.metric("Gas ADC", "—")

        else:

            latest = sensor_df.iloc[0]

            col1.metric(
                "Temperature",
                format_value(
                    latest["temperature"], " °C"
                )
            )

            col2.metric(
                "Humidity",
                format_value(
                    latest["humidity"], " %"
                )
            )

            col3.metric(
                "Gas ADC",
                format_value(
                    latest["gas_raw"],
                    decimals=0
                )
            )

            show_gas_warning(latest["gas_raw"])

            show_data_status(sensor_df)

        st.divider()

        st.subheader("Contributing Risk Factors")

        st.info(
            "SHAP explanations will be displayed "
            "after the trained prediction model "
            "is integrated."
        )

        st.subheader("Safety Recommendations")

        st.info(
            "Risk-based safety recommendations "
            "are not available yet."
        )


    # ======================================
    # PAGE 5: ALERT HISTORY
    # ======================================

    elif page == "Alert History":

        st.title("Safety Alert History")

        if alert_df.empty:

            st.info(
                "No safety alerts recorded yet."
            )

        else:

            st.dataframe(
                alert_df,
                width="stretch",
                hide_index=True
            )


# Start dashboard
display_dashboard()