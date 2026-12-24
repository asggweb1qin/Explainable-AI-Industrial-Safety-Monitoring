"""Single-station CP2 presentation. All automatic outputs are bounded bench tests.

Never interprets a raw gas reading or vibration switch as a real safety limit.
Live bench rules and fictional AI results remain distinct in test history.
"""
import json
import math
import time
from datetime import datetime, timezone
from threading import Event

import database
from gas_signal import GAS_LABEL, gas_kpi

FRESH_SECONDS = 10
SAMPLE_SECONDS = 3  # Confirm against the uploaded sketch's report interval.
MAX_GAP = 5
COMMANDS = {"Low": "g", "Medium": "y", "High": "r", "Off": "o"}
COLORS = {"Low": "Green", "Medium": "Yellow", "High": "Red + brief buzzer", "Off": "Off"}
SIGNALS = ("Vibration windows", "Temperature (°C)", "Humidity (%)", "MQ-2 raw ADC")
SIGNAL_CODES = dict(zip(SIGNALS, ("v", "t", "h", "g")))
ACK = "Broker acknowledged command; verify the physical indicator"


def command_payload(level, source="manual", signal=None):
    """One atomic message identifies command and context; OFF stays legacy."""
    command = COMMANDS[level]
    if level == "Off" or source == "manual":
        return command
    if source == "live_bench":
        return "V" + SIGNAL_CODES[signal] + command
    if source == "synthetic_demo":
        return "S" + command
    raise ValueError("Unknown hardware test source")


def utc_time(row):
    stamp = datetime.fromisoformat(str(row[5]).replace("Z", "+00:00"))
    return stamp.replace(tzinfo=timezone.utc) if stamp.tzinfo is None else stamp.astimezone(timezone.utc)


def fresh(row, now):
    try:
        age = (now - utc_time(row)).total_seconds()
        return 0 <= age <= FRESH_SECONDS
    except (ValueError, TypeError, IndexError, OverflowError):
        return False


def vibration_windows(rows):
    """Count consecutive positive received windows, newest first; break at gaps."""
    count = 0
    prior = None
    for row in rows:
        if row[4] != 1:
            break
        try:
            stamp = utc_time(row)
        except (ValueError, TypeError, IndexError):
            break
        if prior is not None:
            gap = (prior - stamp).total_seconds()
            if not 0 < gap <= MAX_GAP:
                break
        count += 1
        prior = stamp
    return count


def bench_result(rows, signal, medium, high, now):
    """Return (demo level or None, observed value), never a hazard classification."""
    if not rows or not fresh(rows[0], now) or not 0 <= medium < high:
        return None, None
    row = rows[0]
    if signal == SIGNALS[0]:
        if row[4] not in (0, 1):
            return None, None
        value = vibration_windows(rows)
        if row[4] == 1 and value == 0:
            return None, None
    else:
        index = {SIGNALS[1]: 1, SIGNALS[2]: 2, SIGNALS[3]: 3}[signal]
        try:
            value = float(row[index])
        except (TypeError, ValueError):
            return None, None
        if not math.isfinite(value):
            return None, None
        if index == 3 and value <= 0:  # zero is measurement-limited, not evidence of safety
            return None, value
    return ("High" if value >= high else "Medium" if value >= medium else "Low"), value


def publish_command(level, source="manual", signal=None):
    """Publish a non-retained QoS 1 test request to the existing local broker."""
    import paho.mqtt.client as mqtt
    received = Event()
    accepted = []
    if hasattr(mqtt, "CallbackAPIVersion"):
        client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, protocol=mqtt.MQTTv311)
    else:
        client = mqtt.Client(protocol=mqtt.MQTTv311)
    def on_connect(client, userdata, flags, reason_code, *rest):
        accepted.append(reason_code == 0)
        received.set()
    client.on_connect = on_connect
    if hasattr(client, "connect_timeout"):
        client.connect_timeout = 3
    started = False
    try:
        client.connect("127.0.0.1", 1883, 10)
        client.loop_start()
        started = True
        if not received.wait(3) or not accepted[0]:
            raise RuntimeError("Local broker did not accept the connection")
        info = client.publish("industrial/control/test", command_payload(level, source, signal), qos=1, retain=False)
        if info.rc != mqtt.MQTT_ERR_SUCCESS:
            raise RuntimeError(f"Publish request failed: {info.rc}")
        info.wait_for_publish(timeout=3)
        if not info.is_published():
            raise RuntimeError("No broker acknowledgement")
        return ACK
    finally:
        if started:
            client.disconnect()
            client.loop_stop()


def record_demo(source, level, details, enabled, ready):
    """Log first, request one output, then log request outcome (not ESP32 acknowledgement)."""
    entry = dict(source=source, demo_level=level, **details)
    event_id = database.insert_alert(
        "Presentation demo event", level,
        "DEMO ONLY: " + json.dumps(entry, allow_nan=False),
        status="Test", db_path=database.TEST_DB)
    if not enabled:
        outcome = "Not requested — physical test disabled"
    elif not ready and level != "Off":
        outcome = "Not requested — live data unavailable or stale"
    else:
        try:
            outcome = publish_command(level, source, details.get("signal"))
        except Exception as exc:
            outcome = "Publish not confirmed: " + str(exc)
    if enabled:
        database.insert_alert(
            "Demo indicator request", "Info",
            f"DEMO ONLY: event #{event_id}; {COLORS[level]}; {outcome}",
            status="Test", db_path=database.TEST_DB)
    return outcome


def advance_validation(state, rows, now, monotonic_now):
    """Advance an active bench session once; renew lease on fresh new readings.

    A classification transition gets a test event; identical readings refresh
    the local firmware watchdog without duplicate event records.
    """
    if monotonic_now >= state["deadline"]:
        return None, None, None, "Validation time limit reached"
    level, value = bench_result(rows, state["signal"], state["medium"], state["high"], now)
    if level is None:
        return None, level, value, "Selected signal unavailable or stale"
    if rows[0][0] == state["last_id"]:
        return state, level, value, None
    windows = vibration_windows(rows)
    detail = {
        "reading_id": rows[0][0], "signal": state["signal"], "value": value,
        "yellow_cutoff": state["medium"], "red_cutoff": state["high"],
        "active_windows": windows, "approx_window_seconds": windows*SAMPLE_SECONDS,
        "previous_active_window_seconds": state["last_windows"]*SAMPLE_SECONDS,
    }
    try:
        if level != state["last_level"]:
            outcome = record_demo("live_bench", level, detail, True, True)
        else:
            outcome = publish_command(level, "live_bench", state["signal"])
    except Exception as exc:
        outcome = "Publish not confirmed: " + str(exc)
    if outcome != ACK:
        return None, level, value, outcome
    state = dict(state, last_id=rows[0][0], last_level=level, last_windows=windows)
    return state, level, value, outcome


def show_presentation_demo(auto_refresh):
    import pandas as pd
    import streamlit as st
    from risk_assessment import (PRESETS, LABELS, FEATURES, NAMES, MODEL_PATH,
                                 load_resources, make_input, predict_scenario,
                                 explain_class, demo_rule)
    from ui_style import (render, page_header, section, kpis_html, strip_html,
                          result_html, shap_html, show_events, myt, response_html, context_html, summary_html)

    rows = database.get_sensor_readings(limit=100, db_path=database.LIVE_DB)
    now = datetime.now(timezone.utc)
    ready = bool(rows and fresh(rows[0], now))
    page_header(st, "Operations Centre", "Live monitoring and controlled response testing", "Prototype", "test")
    render(st,context_html("Live Monitoring","Live sensor and camera records · response tests are explicitly separated below."))
    ppe = database.get_ppe_detections(limit=1, db_path=database.LIVE_DB)
    render(st,summary_html(rows,ppe,stale_after=FRESH_SECONDS))

    section(st, "Environmental telemetry", tag="Receiving data" if ready else "Data unavailable", tone="live" if ready else "limited")
    if ready:
        row = rows[0]
        def val(x, unit, decimals=1):
            return "—" if x is None else f"{float(x):.{decimals}f}{unit}"
        windows = vibration_windows(rows)
        vibration = "Detected" if row[4] == 1 else "No event" if row[4] == 0 else "Unknown"
        render(st,kpis_html([
            ("Temperature", val(row[1], " °C"), "DHT22 · live"),
            ("Relative humidity", val(row[2], "%"), "DHT22 · live"),
            gas_kpi(row[3]),
            ("Vibration activity", vibration, f"{windows} windows · ~{windows*SAMPLE_SECONDS}s estimated" if row[4] in (0,1) else "No valid event flag"),
        ]))
        telemetry = strip_html("ESP32", f"#{row[0]} · {myt(row[5],False)} MYT", "Live", "live")
    else:
        render(st,kpis_html([(label,"—","Awaiting fresh telemetry") for label in ("Temperature","Relative humidity",GAS_LABEL,"Vibration activity")]))
        telemetry = strip_html("ESP32", "No fresh readings · activation blocked", "Offline / stale", "limited")

    st.caption("Gas response: relative 12-bit ADC scale, not concentration. Zero is measurement-limited.")

    if ppe:
        ppe_meta = strip_html("PPE", f"{ppe[0][1]} compliant · {ppe[0][2]} violations · {myt(ppe[0][3])} MYT", "Last saved", "neutral")
    else:
        ppe_meta = strip_html("PPE", "No camera observation recorded", "Unavailable", "neutral")
    render(st,'<div class="is-meta-grid">'+telemetry+ppe_meta+'</div>')

    section(st,"Response control")
    # Mode, enable switch and stop are on one row on desktop.
    mode_col, enable_col, stop_col = st.columns([1.65,1.15,.8])
    with mode_col:
        source = st.radio("Control mode", ["Live sensor bench test", "AI scenario test"], horizontal=True,
                          format_func=lambda s: "Sensor Validation" if s == "Live sensor bench test" else "Scenario Analysis",
                          label_visibility="collapsed",key="cp2_demo_source")
    with enable_col:
        enabled = st.checkbox("Enable hardware response", key="cp2_demo_enable",
                              help="Controlled prototype test only. No machinery is controlled. Firmware timeout applies; broker acknowledgement is not device acknowledgement.")
    with stop_col:
        stop = st.button("Stop validation / indicators", key="cp2_demo_stop", use_container_width=True)
    state = st.session_state.get("cp2_bench_run")
    if state and not stop and (source != "Live sensor bench test" or not enabled or not ready or not auto_refresh or time.monotonic() >= state["deadline"]):
        st.session_state.pop("cp2_bench_run", None)
        st.session_state["cp2_demo_outcome"] = record_demo(
            "live_bench", "Off", {"reason": "Bench run ended, unavailable, or disabled"}, True, ready)
        state = None
    scenario_deadline = st.session_state.get("cp2_scenario_indicator_until")
    if scenario_deadline is not None and not stop:
        if source != "AI scenario test" or not enabled or not ready or time.monotonic() >= scenario_deadline:
            st.session_state.pop("cp2_scenario_indicator_until", None)
            st.session_state["cp2_demo_outcome"] = record_demo(
                "synthetic_demo", "Off", {"reason": "Scenario indicator test ended"}, True, ready)
    if stop:
        st.session_state.pop("cp2_scenario_indicator_until", None)
        st.session_state.pop("cp2_bench_run", None)
        st.session_state["cp2_demo_outcome"] = record_demo("manual_demo_stop", "Off", {}, True, ready)
        state = None

    if source == "Live sensor bench test":
        inputs, output = st.columns([1,1.15])
        with inputs, st.container(border=True):
            section(st,"Sensor Validation", tag="Test thresholds",tone="test")
            signal = st.selectbox("Signal", SIGNALS, disabled=bool(state), key="cp2_bench_signal",
                                  format_func=lambda s: "Vibration event windows" if s==SIGNALS[0] else s)
            defaults = {SIGNALS[0]: (1, 2), SIGNALS[1]: (30., 32.), SIGNALS[2]: (79., 81.), SIGNALS[3]: (20., 40.)}
            a, b = st.columns(2)
            d1, d2 = defaults[signal]
            if signal == SIGNALS[0]:
                medium = a.number_input("Yellow · windows", min_value=1, value=d1, step=1, disabled=bool(state), key="cp2_med_windows")
                high = b.number_input("Red · windows", min_value=2, value=d2, step=1, disabled=bool(state), key="cp2_high_windows")
            else:
                medium = a.number_input("Yellow cutoff", min_value=0., value=d1, step=1., disabled=bool(state), key=f"cp2_med_{signal}")
                high = b.number_input("Red cutoff", min_value=0., value=d2, step=1., disabled=bool(state), key=f"cp2_high_{signal}")
            if medium >= high:
                st.error("Red cutoff must exceed yellow.")
            if signal == SIGNALS[3]:
                st.caption("Cutoffs use raw ADC counts (not the displayed percentage).")
            st.caption("User-defined test cutoffs, not workplace safety limits.")
            level, value = bench_result(rows, signal, medium, high, now)
            if st.button("Start validation · 60 s", key="cp2_bench_start", type="primary",use_container_width=True,
                         disabled=bool(state) or not (enabled and ready and auto_refresh and level is not None and medium < high) or stop):
                state = {"deadline": time.monotonic() + 60, "last_id": None, "last_level": None,
                         "signal": signal, "medium": medium, "high": high, "last_windows": 0}
                st.session_state["cp2_bench_run"] = state
            if state:
                st.caption(f"Validation active · {max(0, math.ceil(state['deadline']-time.monotonic()))} s remaining")
            elif not enabled:
                st.caption("Enable physical indicators to start.")
        failure = None
        if state and not stop:
            state, level, value, outcome = advance_validation(
                state, rows, datetime.now(timezone.utc), time.monotonic())
            if state is None:
                failure = outcome
                st.session_state.pop("cp2_bench_run", None)
                # Always attempt explicit OFF; the local firmware also times out.
                try:
                    stopped = record_demo("live_bench", "Off", {"reason": failure}, True, False)
                except Exception as exc:
                    stopped = "Stop not confirmed: " + str(exc)
                st.session_state["cp2_demo_outcome"] = f"{failure} · {stopped}"
            else:
                if outcome is not None:
                    st.session_state["cp2_demo_outcome"] = outcome
                st.session_state["cp2_bench_run"] = state
        with output, st.container(border=True):
            section(st,"Response status",tag="Validation active" if state else "Standby",tone="live" if state else "neutral")
            display_value = "Unavailable" if value is None else str(value)
            render(st,result_html(level,"Test classification",f"{signal} · {display_value}"))
            expected=COLORS.get(level,"None")
            render(st,response_html(level,expected))
            if failure:
                st.warning(f"Validation ended: {failure}. Verify the physical indicators are off.")
            if state:
                st.caption("Commands refresh on new live readings; only classification changes are logged. Device state is unverified.")
            else:
                st.caption("Preview only · start validation to request physical indicator output.")

    else:
        render(st,context_html("Simulation Test","Synthetic scenario input and classification · indicator requests are controlled prototype tests only."))
        inputs, output = st.columns([1,1.1])
        with inputs, st.container(border=True,key="cp2_scenario_form"):
            section(st,"Scenario configuration",tag="Simulated",tone="test")
            st.caption("Synthetic scenario inputs")
            selected = st.selectbox("Scenario", [*PRESETS, "Custom scenario"], key="cp2_scenario",
                                    format_func=lambda s: s.replace(" scenario","").capitalize())
            if selected == "Custom scenario":
                # Spacious two-column sliders; CSS wraps when the panel is narrow.
                a,b=st.columns(2,gap="medium")
                t=a.slider("Temperature (°C)",20.,45.,30.,.1,key="cp2_custom_t",format="%.1f")
                h=b.slider("Humidity (%)",35.,95.,60.,.1,key="cp2_custom_h",format="%.1f")
                c,d=st.columns(2,gap="medium")
                g=int(c.checkbox("Gas event",key="cp2_custom_g"))
                v=int(d.checkbox("Vibration event",key="cp2_custom_v"))
                n=int(st.number_input("Helmet violations",0,3,0,key="cp2_custom_n"))
                values=[t,h,g,v,n]
            else:
                values = PRESETS[selected]
            render(st,strip_html("Inputs",f"{values[0]:.1f} °C · {values[1]:.1f}% RH"))
            render(st,strip_html("Events",f"Gas {'yes' if values[2] else 'no'} · vibration {'yes' if values[3] else 'no'} · PPE violations {values[4]}"))
            if st.button("Run Analysis", key="cp2_run_scenario", type="primary", use_container_width=True):
                try:
                    cached = st.cache_resource(load_resources)
                    model, explainer = cached(str(MODEL_PATH), MODEL_PATH.stat().st_mtime_ns)
                    row = make_input(values)
                    level, scores = predict_scenario(model, row)
                    base, contrib, score = explain_class(model, explainer, row, level)
                    points, label = demo_rule(values)
                    explanation = {"source": "synthetic_demo", "explained_class": level, "baseline": base,
                        "contributions": dict(zip(FEATURES, map(float, contrib))), "explained_class_score": score,
                        "class_scores": scores, "fictional_rule_points": points, "fictional_rule_label": label}
                    run_id, alert_id, _, _ = database.save_simulation_run(values, 1, level, scores, explanation)
                    st.session_state["cp2_scenario_result"] = dict(level=level, run_id=run_id, inputs=list(values), scores=scores, contributions=list(map(float, contrib)))
                    # Recheck current live data before requesting an indicator after model execution.
                    latest = database.get_sensor_readings(limit=1, db_path=database.LIVE_DB)
                    ready_now = bool(latest and fresh(latest[0],datetime.now(timezone.utc)))
                    st.session_state["cp2_demo_outcome"] = record_demo("synthetic_demo", level, {"run_id": run_id, "risk_alert_id": alert_id}, enabled, ready_now)
                    if st.session_state["cp2_demo_outcome"] == ACK:
                        st.session_state["cp2_scenario_indicator_until"] = time.monotonic() + 10
                except Exception as exc:
                    st.error(f"Scenario could not complete: {exc}")
            st.caption("Run saves the scenario and requests the matching indicator for a brief test (up to 10 s) if enabled and telemetry is fresh.")
            saved_result=st.session_state.get("cp2_scenario_result")
            if saved_result:
                render(st,response_html(saved_result["level"],COLORS[saved_result["level"]]))
                if list(values)!=saved_result["inputs"]:
                    st.caption("Expected output for the last saved scenario.")
        with output, st.container(border=True):
            section(st,"Analysis result",tag="Simulated",tone="test")
            result = st.session_state.get("cp2_scenario_result")
            if result:
                rlevel=result["level"]
                render(st,result_html(rlevel,f"Scenario #{result['run_id']} · saved", "Synthetic classification",result["scores"][rlevel]))
                if list(values)!=result["inputs"]:
                    st.caption("Showing the last completed run. Run the selected inputs to update.")
                render(st,shap_html(NAMES,result["contributions"],rlevel))
                st.caption("SHAP explains the model class, not real-world accident probability.")
            else:
                render(st,result_html(None,"Analysis result","No scenario has been run in this session"))
                st.caption("Run a scenario to display its model class, score and feature contributions.")

    outcome=st.session_state.get("cp2_demo_outcome")
    if outcome:
        summary=outcome.replace("Broker acknowledged command; verify the physical indicator", "Broker acknowledged · device state unverified")
        render(st,strip_html("Last indicator request",summary))

    with st.expander("Recent event activity · live and test",expanded=False):
        data=[]
        for label,path in [("Live",database.LIVE_DB),("Test",database.TEST_DB)]:
            for row in database.get_alerts(limit=30,db_path=path):
                data.append([label,*row])
        show_events(st,data,"cp2_activity",limit=8)
    with st.expander("System Scope and Technical Information"):
        st.markdown(
            "- **Live telemetry:** informational prototype observations. MQ-2 display shows raw ADC and its relative 12-bit scale, not gas concentration; zero does not establish safety.\n"
            "- **Vibration:** each active reporting window is nominally 3 s. Consecutive windows estimate reporting time, not continuous vibration duration or intensity.\n"
            "- **PPE:** displayed count is the last saved observation, not proof that the camera is currently running.\n"
            "- **Sensor Validation:** illustrative user-defined cutoffs only. An attended test lasts up to 60 s, ends on stale data, and refreshes the indicator request on each new received reading; classification changes are logged.\n"
            "- **Scenario Analysis:** synthetic model and fictional inputs. SHAP describes class scores, not causality or validated workplace risk. Test records remain separate from live records.\n"
            "- **Indicators:** request via local MQTT; broker acknowledgement does not verify the ESP32 output. The firmware switches off after 10 s without a renewed request (or on connection loss) and sounds a brief buzzer pulse on entry into red. This is not a certified safety system."
        )
