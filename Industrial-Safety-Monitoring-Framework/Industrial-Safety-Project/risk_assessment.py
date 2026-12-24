"""Risk & XAI demonstration page; no live prediction or hardware actuation."""

import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

ARTIFACTS = Path(__file__).resolve().parent / "risk_demo_artifacts"
MODEL_PATH = ARTIFACTS / "risk_demo_model.joblib"
FEATURES = [
    "temperature", "humidity", "simulated_gas_event",
    "vibration_event", "helmet_violations",
]
LABELS = ["Low", "Medium", "High"]
NAMES = [
    "Temperature", "Humidity", "Simulated gas event",
    "Vibration event", "Helmet violations",
]
PRESETS = {
    "Low scenario": [25.0, 50.0, 0, 0, 0],
    "Medium scenario": [30.0, 60.0, 0, 0, 1],
    "High scenario": [40.0, 90.0, 1, 1, 2],
}
TIMEZONE = "Asia/Kuala_Lumpur"
STALE_SECONDS = 30


def make_input(values):
    return pd.DataFrame([values], columns=FEATURES)


def load_resources(path, modified_ns):
    # Only load the local artifact created by our own training script.
    # modified_ns is a cache key so retraining reloads the artifact.
    import shap

    bundle = joblib.load(path)
    if bundle.get("source") != "synthetic_demo":
        raise ValueError("Unexpected model source.")
    if bundle.get("features") != FEATURES:
        raise ValueError("Model input fields do not match the demo.")
    model = bundle["model"]
    if set(model.classes_) != set(LABELS):
        raise ValueError("Unexpected model classes.")
    explainer = shap.TreeExplainer(
        model, feature_perturbation="tree_path_dependent"
    )
    return model, explainer


def predict_scenario(model, row):
    probabilities = model.predict_proba(row)[0]
    scores = dict(zip(model.classes_, map(float, probabilities)))
    predicted = str(model.predict(row)[0])
    return predicted, scores


def explain_class(model, explainer, row, label):
    """Return signed contributions to the selected class's model score."""
    class_index = list(model.classes_).index(label)
    raw = explainer.shap_values(row)

    # SHAP >=0.45 returns samples x features x classes.
    # Older SHAP versions return one array per class.
    if isinstance(raw, list):
        contributions = np.asarray(raw[class_index])[0]
    else:
        raw = np.asarray(raw)
        if raw.shape != (1, len(FEATURES), len(model.classes_)):
            raise ValueError(f"Unexpected SHAP output shape: {raw.shape}")
        contributions = raw[0, :, class_index]

    base_values = np.asarray(explainer.expected_value).reshape(-1)
    baseline = float(base_values[class_index])
    contributions = np.asarray(contributions, dtype=float)

    if contributions.shape != (len(FEATURES),):
        raise ValueError("Unexpected SHAP feature count.")

    score = float(model.predict_proba(row)[0, class_index])
    reconstructed = baseline + float(contributions.sum())
    if not np.isclose(reconstructed, score, atol=1e-5):
        raise ValueError("SHAP contributions do not reconstruct model score.")
    return baseline, contributions, score


def demo_rule(values):
    t, h, gas, vibration, violations = values
    points = (
        int(t >= 35) + int(h >= 80)
        + 2 * int(gas) + int(vibration)
        + 2 * int(violations > 0)
    )
    return points, "Low" if points <= 1 else "Medium" if points <= 3 else "High"


def scenario_recommendations(values):
    t, h, gas, vibration, violations = values
    result = []
    if gas:
        result.append("Review the simulated gas event; real gas assessment requires calibrated measurement.")
    if vibration:
        result.append("Review the simulated vibration event; the switch does not measure vibration intensity.")
    if violations:
        result.append("Review the simulated helmet violation with the responsible safety supervisor.")
    if t >= 35 or h >= 80:
        result.append("Review the simulated environmental conditions against site-approved assessment criteria.")
    if not result:
        result.append("No fictional rule factor was triggered. This does not certify a safe environment.")
    return result


def display_value(value, unit="", decimals=1):
    if pd.isna(value):
        return "Unavailable"
    return f"{float(value):.{decimals}f}{unit}"


def recent_record(frame):
    if frame.empty:
        return False
    stamp = frame.iloc[0]["recorded_at"]
    if pd.isna(stamp):
        return False
    age = (pd.Timestamp.now(tz=TIMEZONE) - stamp).total_seconds()
    return 0 <= age <= STALE_SECONDS


def show_live_inputs(st, sensor_df, ppe_df):
    from ui_style import render, section, kpis_html, strip_html, myt
    render(st,strip_html("Live risk status","Not assessed","Unavailable","neutral"))
    st.warning("Live risk is not validated. Use scenario analysis for the synthetic model; live readings are informational.")
    section(st,"Available sensor readings",tag="Recent" if recent_record(sensor_df) else "Unavailable / stale",tone="live" if recent_record(sensor_df) else "limited")
    if sensor_df.empty:
        render(st,kpis_html([(name,"—","No record") for name in ("Temperature","Humidity","Gas signal (ADC)","Vibration")]))
    else:
        latest=sensor_df.iloc[0]
        gas=latest["gas_raw"]
        render(st,kpis_html([
            ("Temperature",display_value(latest["temperature"]," °C"),"Latest record"),
            ("Humidity",display_value(latest["humidity"],"%"),"Latest record"),
            ("Gas signal (ADC)",display_value(gas,decimals=0),"Measurement limited" if pd.isna(gas) or gas==0 else "Uncalibrated"),
            ("Vibration",display_value(latest["vibration"],decimals=0),"Event flag")
        ]))
        st.caption(f"Last recorded · {myt(latest['recorded_at'])} MYT")
    section(st,"PPE · last saved",tag="Historical",tone="neutral")
    if ppe_df.empty:
        st.info("No saved PPE record.")
    else:
        latest=ppe_df.iloc[0]
        render(st,kpis_html([("Helmet compliant",str(latest["compliant_count"]),"Last saved count"),("Helmet violations",str(latest["violation_count"]),"Last saved count")]))
        st.caption(f"Recorded · {myt(latest['recorded_at'])} MYT. Camera activity not verified.")
    st.caption("Select Test records to access scenario classification and SHAP.")
    with st.expander("Model scope"):
        st.write("The model was trained on synthetic scenarios. Raw gas ADC is not ppm; zero does not establish safety. Vibration is a digital event, not a severity measurement. A PPE record is historical and zero detections do not establish compliance.")

def show_risk_page(mode, sensor_df, ppe_df):
    import streamlit as st
    from ui_style import page_header, section, render, kpis_html, result_html, shap_html, strip_html, scoreline_html, context_html
    page_header(st,"Risk Assessment","Scenario classification and model explainability","Live records" if mode!="Simulation Test" else "Simulated model","live" if mode!="Simulation Test" else "test")
    render(st,context_html(mode))
    if mode != "Simulation Test":
        show_live_inputs(st,sensor_df,ppe_df)
        return
    st.caption("Synthetic scenario classification · not validated workplace risk · no indicator commands on this page.")
    if not MODEL_PATH.is_file():
        st.error("Model file missing. Run python train_risk_model.py first.")
        return
    try:
        model, explainer=st.cache_resource(load_resources)(str(MODEL_PATH),MODEL_PATH.stat().st_mtime_ns)
    except Exception as exc:
        st.error(f"Unable to load risk model or SHAP: {exc}")
        return
    left,right=st.columns([.92,1.2])
    with left, st.container(border=True,key="risk_scenario_form"):
        section(st,"Scenario configuration",tag="Simulated",tone="test")
        preset=st.selectbox("Scenario",[*PRESETS,"Custom scenario"],key="risk_demo_preset",format_func=lambda s:s.replace(" scenario","").capitalize())
        if preset=="Custom scenario":
            a,b=st.columns(2,gap="medium")
            t=a.slider("Temperature (°C)",20.,45.,30.,.1,key="risk_demo_t",format="%.1f")
            h=b.slider("Humidity (%)",35.,95.,60.,.1,key="risk_demo_h",format="%.1f")
            c,d=st.columns(2,gap="medium")
            gas=int(c.checkbox("Gas event",key="risk_demo_gas"))
            vibration=int(d.checkbox("Vibration event",key="risk_demo_vibration"))
            violations=st.number_input("Helmet violations",0,3,0,key="risk_demo_ppe")
            values=[t,h,gas,vibration,int(violations)]
        else:
            values=PRESETS[preset]
        render(st,strip_html("Environment",f"{values[0]:.1f} °C · {values[1]:.1f}% RH"))
        render(st,strip_html("Events",f"Gas {'yes' if values[2] else 'no'} · vibration {'yes' if values[3] else 'no'} · PPE violations {values[4]}"))
        compliant_count=int(st.number_input("Simulated compliant people",0,20,1,key="risk_demo_compliant",help="Saved as scenario context; not a model feature."))
        row=make_input(values)
        try:
            prediction,scores=predict_scenario(model,row)
        except Exception as exc:
            st.error(f"Unable to classify scenario: {exc}")
            return
        if st.button("Save scenario",key="risk_demo_log_alert",type="primary",use_container_width=True):
            try:
                import database
                base,contrib,explained_score=explain_class(model,explainer,row,prediction)
                points,reference_label=demo_rule(values)
                explanation={"source":"synthetic_demo","explained_class":prediction,"baseline":base,
                            "contributions":dict(zip(FEATURES,map(float,contrib))),
                            "explained_class_score":explained_score,"class_scores":scores,
                            "fictional_rule_points":points,"fictional_rule_label":reference_label}
                database.initialize_database(database.TEST_DB)
                run_id,alert_id,reading_id,detection_id=database.save_simulation_run(values,compliant_count,prediction,scores,explanation)
                st.session_state["risk_last_saved"]=f"Scenario #{run_id} saved · "+(f"alert #{alert_id}" if alert_id is not None else "no separate Low alert")
            except Exception as exc:
                st.error(f"Unable to save scenario: {exc}")
        if st.session_state.get("risk_last_saved"):
            st.success(st.session_state["risk_last_saved"])
        section(st,"Classification",tag="Simulated",tone="test")
        render(st,result_html(prediction,"Predicted Risk Level","Synthetic scenario",scores[prediction]))
        render(st,scoreline_html(scores))
    explanation_values=None
    with right, st.container(border=True):
        section(st,"Model Explanation")
        target_options=[prediction]+[x for x in LABELS if x!=prediction]
        target=st.selectbox("Explain class",target_options,key=f"risk_explain_{preset}_{prediction}")
        try:
            baseline,contributions,score=explain_class(model,explainer,row,target)
            render(st,shap_html(NAMES,contributions,target))
            st.caption("Class scores are not accident probabilities. Positive SHAP values increase the selected class score.")
            explanation_values=(baseline,contributions,score,target)
        except Exception as exc:
            st.error(f"SHAP explanation unavailable: {exc}")
    # Keep long details full-width below both panels so there is no empty column.
    if explanation_values is not None:
        baseline,contributions,score,target=explanation_values
        with st.expander("Explanation values"):
            render(st,kpis_html([("Baseline",f"{baseline:.1%}","Model reference"),("Net contribution",f"{contributions.sum()*100:+.1f} pp","Signed sum"),("Explained score",f"{score:.1%}",target+" class")]))
            table=pd.DataFrame({"Factor":NAMES,"Scenario value":[str(v) for v in values],"Contribution (pp)":(contributions*100).round(2)})
            table["_magnitude"]=table["Contribution (pp)"].abs()
            st.dataframe(table.sort_values("_magnitude",ascending=False).drop(columns="_magnitude"),width="stretch",hide_index=True)
    with st.expander("Example review actions"):
        for item in scenario_recommendations(values): st.markdown("- "+item)
        st.caption("Illustrative only; not a workplace safety assessment.")
    with st.expander("Synthetic Training and Evaluation"):
        points,expected=demo_rule(values)
        st.write(f"Fictional rule score: {points}/7 · rule class: {expected}")
        st.write("Illustrative points: temperature ≥35 (1); humidity ≥80 (1); simulated gas event (2); vibration event (1); any helmet violation (2). Low: 0–1; Medium: 2–3; High: 4–7.")
        st.caption("Arbitrary demonstration assumptions, not literature-validated safety limits.")
        metrics_path=ARTIFACTS/"risk_demo_metrics.json"
        try:
            metrics=json.loads(metrics_path.read_text(encoding="utf-8"))
            if metrics.get("data_source")!="synthetic_demo": raise ValueError("Unexpected evaluation source.")
            render(st,kpis_html([("Synthetic test cases",metrics["test_count"],"Test dataset"),("Rule agreement",f"{metrics['accuracy']:.1%}","Synthetic labels"),("Macro F1",f"{metrics['macro_f1']:.3f}","Synthetic labels")]))
            labels=metrics["confusion_matrix_labels"]
            st.dataframe(pd.DataFrame(metrics["confusion_matrix"],index=labels,columns=labels),width="stretch")
            st.caption("Rows: fictional rule labels; columns: predicted labels. Not a measure of field accuracy.")
        except Exception as exc:
            st.caption(f"Synthetic evaluation metrics unavailable: {exc}")


if __name__ == "__main__":
    model, explainer = load_resources(str(MODEL_PATH), MODEL_PATH.stat().st_mtime_ns)
    for name, values in PRESETS.items():
        row = make_input(values)
        prediction, scores = predict_scenario(model, row)
        baseline, contributions, score = explain_class(model, explainer, row, prediction)
        print(f"{name}: {prediction} | class score {score:.1%}")
        print(f"  SHAP baseline {baseline:.6f} + contributions {contributions.sum():.6f} = {score:.6f}")
    print("Risk and SHAP demonstration test completed successfully!")
