import cv2
import streamlit as st
import time

from database import insert_ppe_detection, insert_alert
from ultralytics import YOLO
from pathlib import Path
from ppe_warning import classify_warning, send_warning


# Fine-tuned YOLO11n model configuration
MODEL_PATH = (
    Path(__file__).resolve().parent
    / "runs/detect/helmet_finetune_v1/weights/best.pt"
)

DETECTION_THRESHOLD = 0.40
ACCEPTANCE_THRESHOLD = 0.60
IOU_THRESHOLD = 0.45

SAVE_INTERVAL = 10
ALERT_INTERVAL = 60


@st.cache_resource
def load_helmet_model():
    return YOLO(str(MODEL_PATH))


def _stop_ppe_warning():
    if st.session_state.get("ppe_warning_arm_sent", False):
        try:
            send_warning('o')
        except Exception:
            st.warning("PPE stop not acknowledged; device timeout is the fallback.")
        finally:
            st.session_state["ppe_warning_arm_sent"] = False


def show_ppe_camera():

    st.subheader("Live Helmet Detection")

    camera_enabled = st.checkbox(
        "Enable Camera",
        value=False
    )

    if not camera_enabled:
        _stop_ppe_warning()
        st.info("Enable the camera to begin PPE detection.")
        return

    warning_enabled = st.checkbox(
        "Enable automatic PPE hardware warning",
        value=False, key="ppe_warning_enable"
    )
    st.caption("Controlled live prototype only. Disable before manual or sensor/scenario tests. "
               "After leaving the page, a timeout or another hardware test, toggle off and on to rearm. "
               "Keep Auto Refresh enabled; green is a model prediction, not safety clearance.")
    if not warning_enabled:
        _stop_ppe_warning()

    if not MODEL_PATH.exists():
        _stop_ppe_warning()
        st.error("Trained YOLO model not found.")
        return

    model = load_helmet_model()

    # Verify model class mapping
    expected_names = {
        0: "helmet_compliant",
        1: "helmet_violation"
    }

    if model.names != expected_names:
        _stop_ppe_warning()
        st.error("Unexpected model class mapping.")
        st.write(model.names)
        return

    # Capture webcam frame
    camera = cv2.VideoCapture(0, cv2.CAP_DSHOW)

    try:
        if not camera.isOpened():
            _stop_ppe_warning()
            st.error("Unable to open webcam.")
            return

        # Allow camera exposure to adjust
        for _ in range(10):
            ret, frame = camera.read()

        if not ret:
            _stop_ppe_warning()
            st.error("Unable to capture camera image.")
            return

    finally:
        camera.release()

    # Perform helmet detection
    result = model(
        frame,
        conf=DETECTION_THRESHOLD,
        iou=IOU_THRESHOLD,
        agnostic_nms=True,
        verbose=False
    )[0]

    compliant_count = 0
    violation_count = 0
    uncertain_count = 0

    annotated_frame = frame.copy()

    for box in result.boxes:

        class_id = int(box.cls.item())
        class_name = result.names[class_id]
        confidence = float(box.conf.item())

        x1, y1, x2, y2 = map(
            int,
            box.xyxy[0].tolist()
        )

        # Reject low-confidence predictions
        if confidence < ACCEPTANCE_THRESHOLD:

            uncertain_count += 1
            label = f"Uncertain: {confidence:.2f}"
            color = (0, 165, 255)

        elif class_name == "helmet_compliant":

            compliant_count += 1
            label = f"Helmet: {confidence:.2f}"
            color = (0, 180, 0)

        elif class_name == "helmet_violation":

            violation_count += 1
            label = f"No Helmet: {confidence:.2f}"
            color = (0, 0, 255)

        else:
            uncertain_count += 1
            label = "Unknown class"
            color = (0, 165, 255)

        # Draw bounding box
        cv2.rectangle(
            annotated_frame,
            (x1, y1),
            (x2, y2),
            color,
            2
        )

        cv2.putText(
            annotated_frame,
            label,
            (x1, max(20, y1 - 10)),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.6,
            color,
            2
        )

    if warning_enabled:
        command, description = classify_warning(
            compliant_count, violation_count, uncertain_count
        )
        st.caption("Requested PPE output: " + description)
        try:
            if not st.session_state.get("ppe_warning_arm_sent", False):
                send_warning('a')
                st.session_state["ppe_warning_arm_sent"] = True
            # Renew the 10 s lease using a fresh frame, not a cached result.
            send_warning(command)
            st.caption("Broker acknowledged request; ESP32 state unverified. "
                       "Manual/validation controls may inhibit output.")
        except Exception as error:
            _stop_ppe_warning()
            st.error(f"PPE hardware request failed: {error}")

    current_time = time.monotonic()

    accepted_count = (
        compliant_count + violation_count
    )

    # Save accepted detection records
    last_saved = st.session_state.get(
        "last_ppe_saved", None
    )

    # Avoid recording uncertain frames as safe
    if accepted_count > 0 and uncertain_count == 0:

        if (
            last_saved is None
            or current_time - last_saved >= SAVE_INTERVAL
        ):

            insert_ppe_detection(
                compliant_count,
                violation_count
            )

            st.session_state["last_ppe_saved"] = (
                current_time
            )

    # Generate possible PPE violation alert
    last_alert = st.session_state.get(
        "last_ppe_alert", None
    )

    if violation_count > 0:

        if (
            last_alert is None
            or current_time - last_alert >= ALERT_INTERVAL
        ):

            insert_alert(
                "PPE Violation",
                "High",
                f"YOLO predicted {violation_count} "
                "possible helmet violation(s)."
            )

            st.session_state["last_ppe_alert"] = (
                current_time
            )

    # Display detection counters
    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Helmet Compliant",
        compliant_count
    )

    col2.metric(
        "Helmet Violation",
        violation_count
    )

    col3.metric(
        "Uncertain",
        uncertain_count
    )

    # Display annotated camera image
    st.image(
        annotated_frame,
        channels="BGR",
        width=640
    )

    # Display PPE status
    if violation_count > 0:

        st.error(
            "Warning: Possible helmet violation detected!"
        )

    elif uncertain_count > 0:

        st.warning(
            "Low-confidence detection. "
            "Unable to confirm helmet compliance."
        )

    elif compliant_count > 0:

        st.info(
            "Model predicts helmet compliance. "
            "Manual verification may still be required."
        )

    else:

        st.info(
            "No PPE detection. Safety status unknown."
        )

    st.caption(
        "Acceptance threshold: 60%. "
        "Counts represent the current camera frame."
    )