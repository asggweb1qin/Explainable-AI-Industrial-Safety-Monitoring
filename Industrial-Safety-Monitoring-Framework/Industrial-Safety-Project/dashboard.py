import streamlit as st
import serial
import cv2
import time

st.set_page_config(
    page_title="Industrial Safety Monitoring",
    page_icon="🦺",
    layout="wide"
)

st.title("🦺 Industrial Safety Monitoring System")

# -------------------------
# Connect ESP32
# -------------------------
@st.cache_resource
def connect_esp32():
    return serial.Serial("COM3", 115200, timeout=1)

# -------------------------
# Connect Camera
# -------------------------
@st.cache_resource
def connect_camera():
    return cv2.VideoCapture(0, cv2.CAP_DSHOW)

esp32 = connect_esp32()
camera = connect_camera()

# -------------------------
# Read DHT22 values
# -------------------------
temperature = "--"
humidity = "--"

line = esp32.readline().decode(errors="ignore").strip()

if line.startswith("TEMP:"):
    try:
        parts = line.split(",")
        temperature = parts[0].split(":")[1]
        humidity = parts[1].split(":")[1]
    except:
        pass

# -------------------------
# Top information cards
# -------------------------
col1, col2, col3, col4 = st.columns(4)

with col1:
    st.metric("🌡 Temperature",
              f"{temperature} °C" if temperature != "--" else "--")

with col2:
    st.metric("💧 Humidity",
              f"{humidity} %" if humidity != "--" else "--")

with col3:
    st.metric("💨 Gas / Smoke", "Waiting for MQ-2")

with col4:
    st.metric("⚠ Risk Level", "Pending")

st.divider()

# -------------------------
# Camera + System Status
# -------------------------
left, right = st.columns([2, 1])

with left:
    st.subheader("📹 PPE Monitoring Camera")

    ret, frame = camera.read()

    if ret:
        frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

        st.image(
            frame,
            channels="RGB",
            use_container_width=True
        )
    else:
        st.error("Camera unavailable")

with right:
    st.subheader("System Status")

    st.success("ESP32: Connected")
    st.success("DHT22: Active")
    st.info("MQ-2: Waiting for sensor")
    st.info("PPE Detection: Not integrated yet")
    st.info("Risk Prediction: Not integrated yet")

    st.subheader("Safety Recommendation")
    st.write("Recommendation will appear here later.")

time.sleep(1)
st.rerun()
