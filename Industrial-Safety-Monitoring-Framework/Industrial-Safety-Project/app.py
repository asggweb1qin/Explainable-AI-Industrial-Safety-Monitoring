"""Industrial Safety console UI. Existing storage, MQTT and model modules remain unchanged."""
import json
from pathlib import Path

import pandas as pd
import streamlit as st
import database
from history_filters import period_controls, load_history
from gas_signal import (GAS_LABEL, PERCENT_COLUMN, INTERPRETATION, gas_kpi, add_gas_percent)
from hardware_control import show_hardware_test
from ppe_camera import show_ppe_camera
from ui_style import (apply_style, render, brand_html, page_header, section,
                      kpis_html, strip_html, myt, show_events, context_html, summary_html, camera_context_html)

st.set_page_config(page_title="Industrial Safety | Explainable AI Monitoring", page_icon=str(Path(__file__).resolve().parent/"console_assets"/"safety_mark.png"), layout="wide", initial_sidebar_state="expanded")
apply_style(st)

TIMEZONE = "Asia/Kuala_Lumpur"
STALE_SECONDS = 30
PAGES = {
    "Presentation Demo": "Operations Centre",
    "Overview": "System Overview",
    "Sensor Monitoring": "Sensor Monitoring",
    "PPE Detection": "PPE Detection",
    "Risk & XAI": "Risk Assessment",
    "Alert History": "Event History",
}

NAV_ICONS = {
    "Presentation Demo": "operations", "Overview": "overview",
    "Sensor Monitoring": "sensors", "PPE Detection": "ppe",
    "Risk & XAI": "risk", "Alert History": "history",
}

@st.cache_resource
def prepare_database(path):
    database.initialize_database(Path(path))
    return True

# Native buttons avoid default radio dots and preserve keyboard navigation.
if "cp2_current_page" not in st.session_state:
    st.session_state["cp2_current_page"] = "Presentation Demo"

def select_page(destination):
    st.session_state["cp2_current_page"] = destination

page=st.session_state["cp2_current_page"]
with st.sidebar.container(key="cp2_fixed_nav"):
    render(st,brand_html())
    for route,label in PAGES.items():
        # Explicit keyed container is a stable CSS target; button's own key
        # remains independent of the visual icon styling.
        with st.container(key="cp2_nav_icon_"+NAV_ICONS[route]):
            st.button(label,key="cp2_nav_"+NAV_ICONS[route],type="primary" if route==page else "secondary",
                      use_container_width=True,on_click=select_page,args=(route,))

# Utility controls do not move when page-specific options change.
st.sidebar.divider()
auto_refresh=st.sidebar.toggle("Auto Refresh",value=True,key="cp2_auto_refresh",
                                  help="Operations updates every 2 s; detail pages every 5 s. Event History uses manual refresh while reviewing.",disabled=page=="Alert History")
st.sidebar.button("Refresh Data",use_container_width=True,key="cp2_refresh")
if page=="Alert History":
    st.sidebar.caption("Review workspace · manual refresh")
with st.sidebar.expander("Display Settings",expanded=False):
    if page=="Presentation Demo":
        mode="Live Monitoring"
        db_path=database.LIVE_DB
        st.caption("Live telemetry with separate scenario testing.")
        prepare_database(str(database.LIVE_DB))
        prepare_database(str(database.TEST_DB))
    else:
        source_key="cp2_source_widget_"+page
        page_sources=st.session_state.setdefault("cp2_page_sources",{})
        desired=page_sources.get(page,"Simulation Test" if page=="Risk & XAI" else "Live Monitoring")
        if source_key not in st.session_state:
            st.session_state[source_key]=desired
        mode=st.selectbox("Data source",["Live Monitoring","Simulation Test"],
                          format_func=lambda s:"Live records" if s=="Live Monitoring" else "Test records",key=source_key)
        page_sources[page]=mode
        db_path=database.TEST_DB if mode=="Simulation Test" else database.LIVE_DB
        prepare_database(str(db_path))
        # Leaving an active test requests OFF; firmware watchdog remains a backup.
        left_bench = st.session_state.pop("cp2_bench_run",None) is not None
        left_scenario = st.session_state.pop("cp2_scenario_indicator_until",None) is not None
        if left_bench or left_scenario:
            from presentation_demo import record_demo
            try:
                st.session_state["cp2_demo_outcome"]=record_demo(
                    "live_bench" if left_bench else "synthetic_demo","Off",
                    {"reason":"Left Operations Centre"},True,False)
            except Exception as exc:
                st.warning(f"Stop request could not be recorded: {exc}. Verify the physical indicator.")
        if mode=="Live Monitoring":
            if st.checkbox("Manual Indicator Controls",value=False,key="cp2_manual_tools"):
                show_hardware_test()

def val(value,unit="",decimals=1):
    return "—" if pd.isna(value) else f"{float(value):.{decimals}f}{unit}"

def frames():
    sensor = pd.DataFrame(database.get_sensor_readings(db_path=db_path),columns=["reading_id","temperature","humidity","gas_raw","vibration","recorded_at"])
    ppe = pd.DataFrame(database.get_ppe_detections(db_path=db_path),columns=["detection_id","compliant_count","violation_count","recorded_at"])
    alert = pd.DataFrame(database.get_alerts(db_path=db_path),columns=["alert_id","alert_type","severity","message","status","recorded_at"])
    for df in (sensor,ppe,alert):
        df["recorded_at"]=pd.to_datetime(df["recorded_at"],utc=True,errors="coerce").dt.tz_convert(TIMEZONE)
        df.sort_values(["recorded_at",df.columns[0]],ascending=False,inplace=True,na_position="last")
    runs=database.get_simulation_runs() if mode=="Simulation Test" else []
    if mode=="Simulation Test":
        ss={r[1]:r[0] for r in runs}; pp={r[2]:r[0] for r in runs}
        sensor["source"]=sensor["reading_id"].map(lambda rid:f"Scenario #{ss[rid]}" if rid in ss else "Test telemetry")
        ppe["source"]=ppe["detection_id"].map(lambda rid:f"Scenario #{pp[rid]}" if rid in pp else "Test record")
    return sensor,ppe,alert,runs

def source_badge():
    return ("Live records","live") if mode=="Live Monitoring" else ("Test records","test")

def source_status(sensor):
    if mode=="Simulation Test":
        return "Test dataset","test"
    if sensor.empty or pd.isna(sensor.iloc[0]["recorded_at"]):
        return "Awaiting data","limited"
    age=(pd.Timestamp.now(tz=TIMEZONE)-sensor.iloc[0]["recorded_at"]).total_seconds()
    return ("Receiving data","live") if 0<=age<=STALE_SECONDS else ("Stale data","limited")

def sensor_cards(sensor):
    if sensor.empty:
        render(st,kpis_html([(name,"—","No reading") for name in ["Temperature","Relative humidity",GAS_LABEL,"Vibration"]]))
        return
    row=sensor.iloc[0]
    gas=row["gas_raw"]
    flag=row["vibration"]
    test_scenario=mode=="Simulation Test" and str(row.get("source","")).startswith("Scenario")
    render(st,kpis_html([
        ("Temperature",val(row["temperature"]," °C"),"DHT22" if mode=="Live Monitoring" else "Test input"),
        ("Relative humidity",val(row["humidity"],"%"),"DHT22" if mode=="Live Monitoring" else "Test input"),
        gas_kpi(gas,scenario=test_scenario,test=mode=="Simulation Test"),
        ("Vibration","Unknown" if pd.isna(flag) else "Detected" if flag==1 else "Inactive","Event flag · 0/1")
    ]))
    st.caption("Gas response: relative 12-bit ADC scale, not concentration. Zero is measurement-limited.")
    st.caption(f"Last recorded · {myt(row['recorded_at'])} MYT"+(f" · {row.get('source')}" if mode=="Simulation Test" else ""))

def data_table(df, mapping, export=None, scope="Latest 100 loaded records (when available)."):
    out=df.copy()
    if "recorded_at" in out:
        out["recorded_at"]=out["recorded_at"].map(myt)
    out=out.rename(columns=mapping)
    if export:
        from export_reports import table_report, export_controls
        title, slug, note = export
        dataset="Live records" if mode=="Live Monitoring" else "Test records"
        export_controls(st,table_report(out,title,slug,dataset,
                        scope,note), "cp2_"+slug)
    st.dataframe(out,hide_index=True,width="stretch")

def historical_frame(kind, period, export_keys):
    if period is None:
        for key in export_keys:
            st.session_state.pop(key+"_prepared_export",None)
        return None, None
    try:
        result=load_history(db_path,kind,period,test_source=(mode=="Simulation Test"))
    except Exception as exc:
        for key in export_keys:
            st.session_state.pop(key+"_prepared_export",None)
        st.error(f"History could not be loaded: {exc}")
        return None, None
    result.show_count(st)
    frame=pd.DataFrame(result.rows,columns=result.columns)
    return frame, result.scope

def records(alert):
    label="Live" if mode=="Live Monitoring" else "Test"
    return [[label,*r] for r in alert.itertuples(index=False,name=None)]

def trend(history, field, label, unit, color, step=False):
    """Compact, readable plots with no synthetic interpolation of absent readings."""
    import matplotlib.pyplot as plt
    import matplotlib.dates as mdates
    section(st,label)
    x=history["recorded_at"]
    y=history[field]
    if y.notna().sum()==0 or x.notna().sum()==0:
        st.info("No readings for this signal.")
        return
    fig,ax=plt.subplots(figsize=(6.4,1.85),dpi=125,facecolor="#ffffff")
    ax.set_facecolor("#ffffff")
    ax.plot(x,y,color=color,lw=1.8,drawstyle="steps-post" if step else "default",marker="o" if y.notna().sum()==1 else None,markersize=4)
    ax.grid(axis="y",color="#e4eaf1",linewidth=.7)
    for spine in ("top","right","left"): ax.spines[spine].set_visible(False)
    ax.spines["bottom"].set_color("#dce4ed")
    ax.tick_params(axis="both",length=0,labelsize=8,colors="#62758a")
    ax.set_ylabel(unit,fontsize=8,color="#62758a")
    locator=mdates.AutoDateLocator(minticks=3,maxticks=5,tz=TIMEZONE)
    ax.xaxis.set_major_locator(locator)
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M:%S",tz=TIMEZONE))
    if step:
        ax.set_ylim(-.15,1.15); ax.set_yticks([0,1])
    if field == PERCENT_COLUMN:
        ax.set_ylim(0,100); ax.set_yticks([0,25,50,75,100])
    if y.notna().sum()==1:
        ax.margins(x=.1)
    fig.tight_layout(pad=.8)
    st.pyplot(fig,use_container_width=True)
    plt.close(fig)
    # The shared chart note below identifies the local time axis.

@st.fragment(run_every=(2 if page=="Presentation Demo" else 5) if auto_refresh and page!="Alert History" else None)
def display_dashboard():
    if page=="Presentation Demo":
        from presentation_demo import show_presentation_demo
        show_presentation_demo(auto_refresh)
        return
    sensor,ppe,alert,runs=frames()
    tag,tone=source_badge()
    if page=="Overview":
        page_header(st,"System Overview","Explainable AI-Driven Industrial Safety Monitoring Framework",tag,tone)
        render(st,context_html(mode))
        render(st,summary_html(database.get_sensor_readings(limit=1,db_path=db_path),
                               database.get_ppe_detections(limit=1,db_path=db_path),mode))
        stat,stat_tone=source_status(sensor)
        section(st,"Latest readings",tag=stat,tone=stat_tone)
        sensor_cards(sensor)
        section(st,"Recent activity")
        show_events(st,records(alert),"cp2_overview_events",limit=5)
        with st.expander("Monitoring scope"):
            st.write("Live readings are informational observations, not validated workplace risk. Gas ADC is uncalibrated; zero does not establish safety. AI scenario records use the separate test dataset.")
    elif page=="Sensor Monitoring":
        page_header(st,"Sensor Monitoring","Time-series telemetry and recorded measurements",tag,tone)
        render(st,context_html(mode))
        stat,stat_tone=source_status(sensor)
        section(st,"Latest readings",tag=stat,tone=stat_tone)
        sensor_cards(sensor)
        if not sensor.empty:
            history=add_gas_percent(sensor.dropna(subset=["recorded_at"]).sort_values("recorded_at"))
            with st.container(border=True):
                a,b=st.columns(2)
                with a: trend(history,"temperature","Temperature","°C","#166b80")
                with b: trend(history,"humidity","Relative humidity","% RH","#4c8fa6")
            with st.container(border=True):
                a,b=st.columns(2)
                with a: trend(history,PERCENT_COLUMN,"Gas sensor response","ADC scale (%)","#167581")
                with b: trend(history,"vibration","Vibration events","Flag","#677ca6",True)
            st.caption("Latest 100 readings · Time: MYT · Gas: relative ADC scale, not ppm or a safety indication · Vibration: event flag, not intensity.")
        with st.expander("Reading history",expanded=False):
            period=period_controls(st,"cp2_sensor_dates")
            selected,scope=historical_frame("sensor",period,["cp2_sensor_history"])
            if selected is not None:
                data_table(add_gas_percent(selected),{"reading_id":"ID","temperature":"Temperature (°C)","humidity":"Humidity (%)","gas_raw":"Raw ADC",PERCENT_COLUMN:"ADC scale (%)","vibration":"Vibration","recorded_at":"Recorded (MYT)","source":"Source"},
                           export=("Sensor Reading History","sensor_history",INTERPRETATION+" Vibration is a binary event flag (0/1), not intensity."),scope=scope)
    elif page=="PPE Detection":
        page_header(st,"PPE Detection","Helmet compliance observations · computer vision",tag,tone)
        render(st,context_html(mode))
        section(st,"Last saved observation",tag="Historical",tone="neutral")
        if ppe.empty:
            render(st,kpis_html([("Helmet compliant","—","No observation"),("Helmet violations","—","No observation")]))
        else:
            row=ppe.iloc[0]
            render(st,kpis_html([("Helmet compliant",str(row["compliant_count"]),"Last saved count"),("Helmet violations",str(row["violation_count"]),"Last saved count")]))
            st.caption(f"Recorded · {myt(row['recorded_at'])} MYT. Historical record; not proof of an active camera.")
        section(st,"Camera monitoring")
        render(st,camera_context_html(mode=="Simulation Test"))
        # The existing camera module owns actual activation; no fabricated image or FPS.
        if mode=="Live Monitoring":
            show_ppe_camera()
        else:
            st.caption("No physical camera is started for test records.")
        with st.expander("Detection history",expanded=False):
            period=period_controls(st,"cp2_ppe_dates")
            selected,scope=historical_frame("ppe",period,["cp2_ppe_history"])
            if selected is not None:
                data_table(selected,{"detection_id":"ID","compliant_count":"Compliant","violation_count":"Violations","recorded_at":"Recorded (MYT)","source":"Source"},
                           export=("PPE Detection History","ppe_history","Recorded helmet compliance and violation predictions are historical observations, not proof of current camera activity or verified compliance. No images or video are exported."),scope=scope)
    elif page=="Risk & XAI":
        from risk_assessment import show_risk_page
        show_risk_page(mode,sensor,ppe)
    elif page=="Alert History":
        page_header(st,"Event History","Timestamped observations and validation records",tag,tone)
        render(st,context_html(mode))
        section(st,"Event log")
        st.caption("Live records are observations; test records are not real hazard alerts.")
        period=period_controls(st,"cp2_event_dates")
        selected,scope=historical_frame("events",period,["cp2_history_export"])
        if selected is not None:
            selected["recorded_at"]=pd.to_datetime(
                selected["recorded_at"].map(lambda v: pd.to_datetime(v,utc=True,errors="coerce")),
                utc=True,errors="coerce").dt.tz_convert(TIMEZONE)
            show_events(st,records(selected),"cp2_history",limit=30,review_workflow=True,history_scope=scope)
        if mode=="Simulation Test":
            section(st,"Scenario runs")
            st.caption("Saved synthetic classifications and linked evidence. Low runs have no separate risk alert.")
            run_df,run_scope=historical_frame("runs",period,["cp2_scenario_history"])
            if run_df is not None and not run_df.empty:
                run_df["alert_id"]=run_df["alert_id"].astype("Int64")
                display=run_df[["run_id","classification","class_score","reading_id","detection_id","alert_id","recorded_at"]].copy()
                display["class_score"]=display["class_score"].map(lambda v:f"{v:.1%}")
                data_table(display,{"run_id":"Run","classification":"Class","class_score":"Model score","reading_id":"Reading","detection_id":"PPE record","alert_id":"Alert","recorded_at":"Recorded (MYT)"})
                with st.expander("Export scenario records"):
                    from export_reports import table_report, export_controls
                    evidence=run_df[["run_id","classification","class_score","reading_id","detection_id","alert_id","recorded_at","inputs_json","explanation_json"]].copy()
                    evidence["recorded_at"]=evidence["recorded_at"].map(myt)
                    evidence=evidence.rename(columns={"run_id":"Run","classification":"Class","class_score":"Model score (0-1)",
                        "reading_id":"Reading","detection_id":"PPE record","alert_id":"Alert","recorded_at":"Recorded (MYT)",
                        "inputs_json":"Inputs JSON","explanation_json":"Explanation JSON"})
                    export_controls(st,table_report(evidence,"Saved Scenario Analysis","scenario_history","Test records",
                        run_scope,"Synthetic model scores are not calibrated accident probabilities. "
                        "Inputs and SHAP explanations are saved test evidence; they are not live gas measurements or workplace hazards.",detailed=True),
                        "cp2_scenario_history")
                with st.expander("Inspect scenario evidence"):
                    run_id=st.selectbox("Select run",run_df["run_id"].tolist(),key="inspect_simulation_run")
                    saved=run_df.loc[run_df["run_id"]==run_id].iloc[0]
                    st.json(json.loads(saved["inputs_json"]))
                    st.json(json.loads(saved["explanation_json"]))
            elif run_df is not None:
                st.session_state.pop("cp2_scenario_history_prepared_export",None)
                st.info("No completed scenario runs in the selected period.")

display_dashboard()
