"""Shared visual components for the Industrial Safety console.
All dynamic HTML is escaped. Styling is local/offline and requires no new packages.
"""
from html import escape
from pathlib import Path
import base64
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
import json
import math
import re

CSS = """
<style>
:root{--is-bg:#f2f5f8;--is-paper:#fff;--is-ink:#172b40;--is-muted:#485c70;--is-line:#dbe3ec;--is-brand:#146d80;--is-side:#14263e;--is-font:"Segoe UI",Arial,sans-serif;--is-mono:"Cascadia Mono",Consolas,monospace}
.stApp,[data-testid="stAppViewContainer"],[data-testid="stMain"]{background:var(--is-bg);color:var(--is-ink);font-family:var(--is-font)}
[data-testid="stHeader"]{background:var(--is-bg)}
[data-testid="stHeader"] [data-testid="stToolbarActions"],[data-testid="stHeader"] [data-testid="stMainMenu"],[data-testid="stHeader"] [data-testid="stDeployButton"],[data-testid="stHeader"] .stDeployButton{display:none!important}
[data-testid="stMainBlockContainer"],.main .block-container{width:100%;max-width:1480px;min-width:0;box-sizing:border-box;padding:3.4rem clamp(12px,2.3vw,30px) 28px}
[data-testid="stMain"],[data-testid="stMainBlockContainer"],[data-testid="stVerticalBlock"],[data-testid="stHorizontalBlock"],[data-testid="stColumn"],[data-testid="column"],[data-testid="stElementContainer"],[data-testid="stMarkdownContainer"]{min-width:0}
[data-testid="stMainBlockContainer"] [data-testid="stVerticalBlock"]{gap:14px}
[data-testid="stMainBlockContainer"] [data-testid="stHorizontalBlock"]{gap:16px}
[data-testid="stMainBlockContainer"] [data-testid="stColumn"],[data-testid="stMainBlockContainer"] [data-testid="column"]{min-width:0!important}
[data-testid="stMainBlockContainer"] [data-testid="stMarkdownContainer"]{max-width:100%;overflow-wrap:anywhere}
.stMarkdown,.stMarkdown p,.stMarkdown li,.stCaption,.stCaption p,[data-testid="stWidgetLabel"],[data-testid="stWidgetLabel"] p,.stButton button,.stDownloadButton button{font-family:var(--is-font)}
.stMarkdown h1{font-size:clamp(1.65rem,2.4vw,2.05rem);font-weight:700;color:var(--is-ink)}
.stMarkdown h2,.stMarkdown h3{font-size:1.15rem;font-weight:650;color:var(--is-ink)}
.stMarkdown p{font-size:.875rem;line-height:1.5;color:var(--is-ink)}
.stCaption,.stCaption p,[data-testid="stCaptionContainer"] p{font-size:.81rem!important;color:var(--is-muted)!important;line-height:1.5}
[data-testid="stWidgetLabel"] p{font-size:.84rem;font-weight:600;color:#34495d}
[data-testid="stSlider"] [data-testid="stTickBarMin"],[data-testid="stSlider"] [data-testid="stTickBarMax"]{color:#485c70!important}
[data-testid="stSlider"]{min-width:0}
[data-testid="stMainBlockContainer"] [data-testid="stVerticalBlockBorderWrapper"]>div{border-color:var(--is-line)!important;border-radius:12px!important}
[data-testid="stMainBlockContainer"] [data-testid="stVerticalBlock"]:has(> [data-testid="stElementContainer"] [data-testid="stSlider"]){gap:16px}
[data-testid="stMainBlockContainer"] .st-key-cp2_scenario_form,[data-testid="stMainBlockContainer"] .st-key-risk_scenario_form{container-type:inline-size}
[data-testid="stMainBlockContainer"] .st-key-cp2_scenario_form [data-testid="stHorizontalBlock"],[data-testid="stMainBlockContainer"] .st-key-risk_scenario_form [data-testid="stHorizontalBlock"]{gap:20px;align-items:start}
@container(max-width:350px){.st-key-cp2_scenario_form [data-testid="stHorizontalBlock"],.st-key-risk_scenario_form [data-testid="stHorizontalBlock"]{flex-wrap:wrap!important}.st-key-cp2_scenario_form [data-testid="stHorizontalBlock"]>[data-testid="stColumn"],.st-key-risk_scenario_form [data-testid="stHorizontalBlock"]>[data-testid="stColumn"],.st-key-cp2_scenario_form [data-testid="stHorizontalBlock"]>[data-testid="column"],.st-key-risk_scenario_form [data-testid="stHorizontalBlock"]>[data-testid="column"]{flex:1 1 100%!important;width:100%!important;min-width:0!important}}
[data-testid="stSlider"]{font-variant-numeric:tabular-nums}

[data-testid="stMainBlockContainer"] .st-key-cp2_scenario_form [data-testid="stVerticalBlock"],[data-testid="stMainBlockContainer"] .st-key-risk_scenario_form [data-testid="stVerticalBlock"]{gap:16px}
[data-testid="stMainBlockContainer"] .st-key-cp2_scenario_form [data-testid="stSlider"],[data-testid="stMainBlockContainer"] .st-key-risk_scenario_form [data-testid="stSlider"]{padding-bottom:6px}
[data-testid="stMainBlockContainer"] .st-key-cp2_scenario_form .stButton,[data-testid="stMainBlockContainer"] .st-key-risk_scenario_form .stButton{margin:6px 0}
[data-testid="stDataFrame"]{border:1px solid var(--is-line);border-radius:9px;max-width:100%;background:white}
[data-testid="stExpander"] details{border:1px solid var(--is-line);border-radius:10px;background:white}
[data-testid="stExpander"] summary{padding:12px 14px;min-height:46px}
[data-testid="stExpander"] summary p{font-weight:650;font-size:.84rem;color:var(--is-ink)}
.stButton button,.stDownloadButton button{border-radius:8px!important;font-weight:600;min-height:39px;border:1px solid #c8d5e3;color:#34495d;background:#fff;font-size:.83rem;box-shadow:none}
.stButton button[kind="primary"],.stButton button[data-testid="stBaseButton-primary"]{background:var(--is-brand)!important;border-color:var(--is-brand)!important;color:white!important}
.stButton button[kind="primary"] p,.stButton button[data-testid="stBaseButton-primary"] p{color:white!important}
.stButton button:hover:not(:disabled),.stDownloadButton button:hover:not(:disabled){border-color:var(--is-brand)!important}
.stButton button:focus-visible,.stDownloadButton button:focus-visible{outline:2px solid #218c96;outline-offset:2px}
.stButton button:disabled{opacity:.55}
[data-baseweb="select"]>div,[data-baseweb="input"],[data-baseweb="textarea"]{border-color:#cbd7e3!important;border-radius:8px!important}
[data-baseweb="select"] input,[data-baseweb="input"] input{color:var(--is-ink)!important;font-variant-numeric:tabular-nums}
[data-testid="stRadio"] [role="radiogroup"]{gap:8px;flex-wrap:wrap}
[data-testid="stRadio"] label{border-radius:7px;padding:4px 7px}
[data-testid="stRadio"] label:has(input:checked){background:#e6f3f5}
[data-testid="stSidebar"]{background:var(--is-side)!important;border-right:1px solid #294058}
/* Keep Streamlit's own width, responsive sidebar and collapse behavior. No forced viewport/column widths. */
[data-testid="stSidebar"] [data-testid="stSidebarContent"]{background:var(--is-side);overscroll-behavior:contain;scrollbar-width:thin}
[data-testid="stSidebar"] [data-testid="stSidebarUserContent"]{padding:14px 14px 18px}
[data-testid="stSidebar"] [data-testid="stVerticalBlock"]{gap:6px}
[data-testid="stSidebar"] .st-key-cp2_fixed_nav,[data-testid="stSidebar"] [data-testid="stLayoutWrapper"]:has(> .st-key-cp2_fixed_nav){position:sticky;top:0;z-index:4;background:var(--is-side)}
[data-testid="stSidebar"] .stMarkdown p,[data-testid="stSidebar"] [data-testid="stWidgetLabel"] p,[data-testid="stSidebar"] label p,[data-testid="stSidebar"] h1,[data-testid="stSidebar"] h2,[data-testid="stSidebar"] h3{color:#e1eaf3!important}
[data-testid="stSidebar"] [data-testid="stCaptionContainer"] p{color:#becfe0!important}
[data-testid="stSidebar"] .stButton button{background:#1d354c;color:#edf4fa;border:1px solid #35536c;width:100%;min-height:35px;box-shadow:none}
[data-testid="stSidebar"] .stButton button p{color:#edf4fa!important}
[data-testid="stSidebar"] .st-key-cp2_fixed_nav .stButton button{background:transparent!important;color:#e1eaf3!important;border:1px solid transparent!important;justify-content:flex-start;padding:7px 12px;text-align:left;min-height:37px;border-radius:7px!important}
[data-testid="stSidebar"] .st-key-cp2_fixed_nav .stButton button p{text-align:left;font-size:13px;font-weight:500}
[data-testid="stSidebar"] .st-key-cp2_fixed_nav .stButton button:hover{background:#203e56!important;border-color:#35536c!important}
[data-testid="stSidebar"] .st-key-cp2_fixed_nav .stButton button[kind="primary"],[data-testid="stSidebar"] .st-key-cp2_fixed_nav .stButton button[data-testid="stBaseButton-primary"]{background:#244b61!important;box-shadow:inset 3px 0 #64d4ce!important;border-color:#31566b!important}
[data-testid="stSidebar"] .st-key-cp2_fixed_nav .stButton button[kind="primary"] p,[data-testid="stSidebar"] .st-key-cp2_fixed_nav .stButton button[data-testid="stBaseButton-primary"] p{font-weight:700!important}
[data-testid="stSidebar"] [data-testid="stExpander"] details{background:#1a3047;border-color:#37516a}
[data-testid="stSidebar"] [data-testid="stExpander"] summary p{color:#e1eaf3!important}
[data-testid="stSidebar"] [data-baseweb="select"]>div{background:#fff}
[data-testid="stSidebar"] [data-baseweb="select"] span{color:#172b40!important}
[data-testid="stSidebar"] hr{margin:7px 0;border-color:#31475e}
.is-brand{display:flex;align-items:center;gap:10px;padding:2px 0 11px;border-bottom:1px solid #354c63;margin-bottom:3px;max-width:100%}
.is-mark{width:43px;height:43px;display:flex;align-items:center;justify-content:center;flex-shrink:0}
.is-mark img{width:100%;height:100%;object-fit:contain}
.is-brand-name{font:700 16px/1.25 var(--is-font);color:white;letter-spacing:-.25px}
.is-brand-sub{font:400 11px/1.4 var(--is-font);color:#bacde0;margin-top:2px}
.is-side-note{border-top:1px solid #354c63;padding:9px 2px;color:#b9cbdb;font:400 11px/1.5 var(--is-font)}
.is-header{display:flex;justify-content:space-between;align-items:center;gap:14px;flex-wrap:wrap;max-width:100%;margin:0 0 4px}
.is-header h1{font:700 clamp(1.65rem,2.5vw,2.12rem)/1.18 var(--is-font);color:var(--is-ink);letter-spacing:-.035em;margin:0 0 5px}
.is-header p{font:400 13px/1.5 var(--is-font);color:var(--is-muted);margin:0}
.is-context{box-sizing:border-box;display:flex;align-items:center;gap:10px;flex-wrap:wrap;padding:10px 13px;border:1px solid #c8dfe3;border-radius:9px;background:#eaf4f5;color:#215a68;font:500 12px/1.45 var(--is-font)}
.is-context b{font-weight:700;letter-spacing:.01em}
.is-context.test{border:1px dashed #b68e43;background:#fffaea;color:#704a08}
.is-context.neutral{border-color:#d4e0eb;background:#f7fafc;color:#40576d}
.is-badge{display:inline-flex;align-items:center;gap:5px;border-radius:6px;padding:4px 8px;max-width:100%;font:650 11px/1.35 var(--is-font);border:1px solid #ccd7e3;background:#ecf1f5;color:#384e65}
.is-badge.live{background:#e6f3f5;border-color:#a9d3da;color:#185665}
.is-badge.test{background:#f4effa;border-color:#d9cae8;color:#5e427f}
.is-badge.low,.is-badge.ack{background:#e4f3ea;border-color:#b1d9c1;color:#1f6349}
.is-badge.high{background:#fceaea;border-color:#eab9b9;color:#9a3037}
.is-badge.medium,.is-badge.limited,.is-badge.pending{background:#fff2d9;border-color:#eacb90;color:#754b08}
.is-badge.info{background:#e9f0f8;border-color:#c0d2e7;color:#35587c}
.is-badge .dot{height:7px;width:7px;border-radius:50%;background:currentColor;flex-shrink:0}
.is-section{display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;margin:2px 0}
.is-section h2{margin:0;font:650 16px/1.4 var(--is-font);color:var(--is-ink)}
.is-section small{font:400 12px/1.4 var(--is-font);color:var(--is-muted)}
/* Container-based wrapping: fits the available panel rather than the browser width. */
.is-kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,150px),1fr));gap:12px;width:100%;max-width:100%;min-width:0;box-sizing:border-box}
.is-kpi{box-sizing:border-box;border:1px solid var(--is-line);border-top:3px solid #146d80;border-radius:10px;background:white;padding:12px 13px;min-height:92px;min-width:0;max-width:100%;display:flex;flex-direction:column;justify-content:space-between;gap:5px;overflow-wrap:anywhere}
.is-kpi .label{font:600 12px/1.35 var(--is-font);color:var(--is-muted)}
.is-kpi .value{font:700 clamp(1.2rem,2vw,1.65rem)/1.2 var(--is-font);color:var(--is-ink);font-variant-numeric:tabular-nums;letter-spacing:-.025em;overflow-wrap:anywhere}
.is-kpi .sub{font:400 11.5px/1.4 var(--is-font);color:var(--is-muted)}
.is-kpi .sub.limited{color:#754b08}
.is-kpi .is-gas-meter{width:100%;height:5px;min-height:5px;background:#e1eaf0;border-radius:4px;overflow:hidden;margin:2px 0}
.is-kpi .is-gas-meter span{display:block;height:100%;background:#167581;border-radius:4px}

.is-kpi .sub.live{color:#185665}
.is-summary .is-kpi{min-height:76px;border-top:1px solid var(--is-line);background:#fafdfe;padding:9px 12px}
.is-summary .is-kpi .value{font-size:1.24rem}
.is-summary .is-kpi .sub{font-size:11px}
.is-strip{box-sizing:border-box;background:white;border:1px solid var(--is-line);border-radius:8px;padding:10px 12px;display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap;color:#40576d;font:500 12px/1.5 var(--is-font);max-width:100%;min-width:0;overflow-wrap:anywhere}
.is-strip b{color:var(--is-ink)}
.is-meta-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,230px),1fr));gap:12px;max-width:100%;min-width:0}
.is-result{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;box-sizing:border-box;background:white;border:1px solid var(--is-line);border-left:4px solid #8c9eaf;border-radius:10px;padding:13px 15px}
.is-result.low{background:#f0faf4;border-left-color:#27875d}.is-result.medium{background:#fff9ed;border-left-color:#c59124}.is-result.high{background:#fff4f3;border-left-color:#cb454c}
.is-result .rlabel,.is-result .rsub{font:500 12px/1.4 var(--is-font);color:var(--is-muted)}
.is-result .rvalue{font:700 25px/1.25 var(--is-font);color:var(--is-ink);margin:4px 0}
.is-result .rscore{font:700 24px/1.3 var(--is-font);color:var(--is-ink);font-variant-numeric:tabular-nums;text-align:right}
.is-result .rscore small{display:block;font:500 11px/1.4 var(--is-font);color:var(--is-muted)}
.is-chart{box-sizing:border-box;background:white;border:1px solid var(--is-line);border-radius:10px;padding:14px;max-width:100%;min-width:0;container-type:inline-size}
.is-chart h3{margin:0 0 5px;font:650 14px/1.4 var(--is-font);color:var(--is-ink)}
.is-chart .sub{font:400 11.5px/1.4 var(--is-font);color:var(--is-muted);margin-bottom:12px}
.is-chart-row,.is-axis-label{display:grid;grid-template-columns:minmax(0,1.1fr) minmax(0,1.6fr) minmax(0,73px);align-items:center;gap:8px;margin:8px 0}
.is-chart-row .name{font:500 12px/1.3 var(--is-font);color:#3b5269;overflow-wrap:anywhere}
.is-chart-row .number{font:650 11px/1.3 var(--is-mono);color:#3b5269;text-align:right;white-space:nowrap}
.is-track{height:16px;position:relative;background:#edf2f6;border-radius:4px;min-width:0}
.is-axis{position:absolute;width:1px;height:100%;background:#6e869d;z-index:2}
.is-bar{position:absolute;height:100%;border-radius:3px;background:#147c83}
.is-bar.neg{background:#647ca5}
.is-axis-scale{display:flex;justify-content:space-between;color:var(--is-muted);font:400 10px var(--is-mono)}
.is-legend{display:flex;align-items:center;gap:12px;flex-wrap:wrap;font:400 11.5px/1.45 var(--is-font);color:var(--is-muted);margin-top:12px}
.is-legend i{display:inline-block;width:9px;height:9px;border-radius:2px;background:#147c83;margin-right:4px}
.is-legend .negative i{background:#647ca5}
@container(max-width:300px){.is-chart-row{grid-template-columns:minmax(0,1fr) 75px}.is-chart-row .is-track{grid-column:1/-1;grid-row:2}.is-chart-row .number{grid-column:2;grid-row:1}.is-axis-label{grid-template-columns:1fr}.is-axis-label>span{display:none}}
.is-tablewrap{background:white;border:1px solid var(--is-line);border-radius:10px;overflow:auto;max-height:420px;max-width:100%;min-width:0;scrollbar-width:thin}
.is-table{width:100%;min-width:550px;border-collapse:collapse;text-align:left;color:#34495d;font:400 12px/1.45 var(--is-font)}
.is-table th{position:sticky;top:0;z-index:2;background:#f7f9fb;border-bottom:1px solid var(--is-line);padding:10px;font:650 11px/1.3 var(--is-font);color:var(--is-muted);white-space:nowrap}
.is-table td{padding:10px;border-bottom:1px solid #e7edf3;vertical-align:middle}
.is-table tr:last-child td{border-bottom:0}.is-table tr:hover td{background:#f7fafd}
.is-table .etitle{font-weight:650;color:#213b52}
.is-table .esub{font-size:11.5px;color:var(--is-muted);margin-top:3px;overflow-wrap:anywhere;max-width:420px}
.is-table .etime{white-space:nowrap;font:400 11px/1.4 var(--is-mono);color:var(--is-muted)}
.is-response{display:flex;align-items:center;gap:12px;padding:12px;background:white;border:1px solid var(--is-line);border-radius:9px;min-width:0}
.is-lights{display:flex;gap:5px;background:#24364a;border-radius:6px;padding:7px;flex-shrink:0}
.is-light{width:15px;height:15px;border-radius:50%;background:#536274;border:1px solid #758292}
.is-light.red.on{background:#e45258;border-color:#ffd5d7}.is-light.yellow.on{background:#ecc04d;border-color:#fff0bb}.is-light.green.on{background:#3bc28b;border-color:#c0f5d9}
.is-response b{display:block;font:650 12px/1.3 var(--is-font);color:var(--is-ink)}
.is-response small{display:block;margin-top:3px;font:400 11px/1.45 var(--is-font);color:var(--is-muted)}
.is-scoreline{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,93px),1fr));gap:8px;width:100%;min-width:0}
.is-scoreitem{background:white;border:1px solid var(--is-line);border-radius:8px;padding:9px;min-width:0}
.is-scoreitem b{display:block;font:700 17px/1.35 var(--is-font);color:var(--is-ink);font-variant-numeric:tabular-nums}
.is-scoreitem small{font:600 11px/1.3 var(--is-font);color:var(--is-muted)}
.is-scoretrack{height:4px;background:#e7edf2;border-radius:5px;margin-top:6px;overflow:hidden}
.is-scoretrack i{display:block;height:100%;background:var(--score-color,#146d80)}
.is-camera{display:flex;align-items:center;gap:14px;background:#1c3147;border:1px solid #36536c;border-radius:12px;padding:20px;color:#edf4fa;flex-wrap:wrap}
.is-camera-mark{display:grid;place-items:center;width:54px;height:54px;flex-shrink:0;border:1px solid #5b788f;border-radius:10px;color:#b8dcdf}
.is-camera-mark svg{width:30px;height:30px}
.is-camera b{display:block;font:650 14px/1.4 var(--is-font)}
.is-camera small{display:block;color:#cad9e5;font:400 12px/1.5 var(--is-font);margin-top:4px}
.is-full-message{white-space:pre-wrap;overflow-wrap:anywhere;color:var(--is-ink);background:#f5f8fb;border:1px solid var(--is-line);border-radius:8px;padding:12px;font:400 12px/1.55 var(--is-mono)}
@media(max-width:1000px){[data-testid="stMainBlockContainer"] .st-key-cp2_scenario_form [data-testid="stHorizontalBlock"],[data-testid="stMainBlockContainer"] .st-key-risk_scenario_form [data-testid="stHorizontalBlock"]{gap:16px}}
/* Streamlit handles the sidebar on mobile. Only wrap the main content panels. */
@media(max-width:820px){[data-testid="stMainBlockContainer"] [data-testid="stHorizontalBlock"]{flex-wrap:wrap!important}
[data-testid="stMainBlockContainer"] [data-testid="stHorizontalBlock"]>[data-testid="stColumn"],[data-testid="stMainBlockContainer"] [data-testid="stHorizontalBlock"]>[data-testid="column"]{flex:1 1 100%!important;width:100%!important;min-width:0!important}
.is-header h1{font-size:1.65rem}.is-kpi{min-height:82px}}
@media(max-height:760px){[data-testid="stSidebar"] [data-testid="stSidebarUserContent"]{padding-top:8px}[data-testid="stSidebar"] .st-key-cp2_fixed_nav .stButton button{min-height:32px;padding:5px 10px}}
[data-testid="stSidebar"] [data-testid="stSidebarHeader"]{min-height:2.5rem;padding-block:4px}
[data-testid="stSidebar"] .is-brand{margin-bottom:18px}
.is-mark{width:46px;height:46px}
.is-brand-sub{color:#b8cadb;font-size:12px}
[data-testid="stSidebar"] .st-key-cp2_fixed_nav .stButton button{justify-content:flex-start!important;text-align:left!important;transition:background-color .2s}
[data-testid="stSidebar"] .st-key-cp2_fixed_nav .stButton button>div{width:100%;text-align:left}
[data-testid="stSidebar"] .st-key-cp2_fixed_nav .stButton button p{text-align:left!important;width:100%}
[data-testid="stSidebar"] [data-testid="stExpander"] details summary{background:#1a3047!important;color:#fff!important;transition:background-color .2s}
[data-testid="stSidebar"] [data-testid="stExpander"] details summary:is(:hover,:focus-visible),[data-testid="stSidebar"] .st-key-cp2_fixed_nav .stButton button:hover{background:#23435b!important;color:white!important}
[data-testid="stSidebar"] [data-testid="stExpander"] details summary *,[data-testid="stSidebar"] .st-key-cp2_fixed_nav .stButton button:hover p{color:#fff!important}
[data-testid="stSidebar"] .st-key-cp2_fixed_nav .stButton button:is([kind="primary"],[data-testid="stBaseButton-primary"]){background:#205568!important;box-shadow:inset 3px 0 #58d5c9!important}
[data-testid="stSidebar"] .is-brand ::selection{background:#205568;color:#fff}
@media(prefers-reduced-motion:reduce){[data-testid="stSidebar"] *{transition:none!important}}
</style>
"""


# Offline SVG button backgrounds (original line drawings; native labels remain accessible).
_ICONS = {
    "operations": '<path d="M3 18a9 9 0 1 1 18 0"/><path d="m12 14 5-5M5 18h14"/><circle cx="12" cy="14" r="1.5"/>',
    "overview": '<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/>',
    "sensors": '<circle cx="12" cy="12" r="2"/><path d="M8 8a5.7 5.7 0 0 0 0 8m8-8a5.7 5.7 0 0 1 0 8M5 5a10 10 0 0 0 0 14M19 5a10 10 0 0 1 0 14"/>',
    "ppe": '<path d="M3 16h18v3H3zM5 16v-3a7 7 0 0 1 5-6.7M19 16v-3a7 7 0 0 0-5-6.7M10 5h4v6"/>',
    "risk": '<path d="m12 3 10 18H2L12 3Z"/><path d="M12 9v5m0 3h.01"/>',
    "history": '<path d="M3 12a9 9 0 1 1 2.6 6.4M3 5v7h7M12 7v5l3 2"/>',
    "refresh": '<path d="M20 7a9 9 0 0 0-15-2L2 8m0-5v5h5M4 17a9 9 0 0 0 15 2l3-3m0 5v-5h-5"/>',
    "settings": '<circle cx="12" cy="12" r="3"/><path d="m10 3 4 0 .6 3.1 2 .9 2.8-1.6 2 3.4-2.3 2.1v2.2l2.3 2.1-2 3.4-2.8-1.6-2 .9-.6 3.1h-4l-.6-3.1-2-.9-2.8 1.6-2-3.4 2.3-2.1V11L2.6 8.9l2-3.4 2.8 1.6 2-.9L10 3Z"/>',
    "ack": '<circle cx="12" cy="12" r="9"/><path d="m8 12 3 3 5-6"/>',
    "escalate": '<path d="m12 3 10 18H2L12 3Z"/><path d="M12 9v5m0 3h.01"/>',
    "false": '<circle cx="12" cy="12" r="9"/><path d="m9 9 6 6m0-6-6 6"/>',
    "none": '<circle cx="12" cy="12" r="9"/><path d="M12 11v5m0-9h.01"/>',
}
def _icon_image(mark, color):
    svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="'+color+'" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">'+_ICONS[mark]+'</svg>'
    return 'url("data:image/svg+xml;base64,'+base64.b64encode(svg.encode()).decode()+'")'

_POLISH_CSS = """
<style>
[data-testid="stSidebar"] .is-brand{margin-bottom:9px;padding-bottom:13px}
[data-testid="stSidebar"] [data-testid="stSidebarUserContent"]{padding-inline:16px}
[data-testid="stSidebar"] .st-key-cp2_fixed_nav [data-testid="stVerticalBlock"]{gap:7px}
[data-testid="stSidebar"] .st-key-cp2_fixed_nav .stButton button{background:#1d3045!important;border:1px solid #30465b!important;border-radius:8px!important;min-height:39px;gap:10px;position:relative;padding:8px 12px}
[data-testid="stSidebar"] .st-key-cp2_fixed_nav .stButton button>div{width:auto!important;flex:1;min-width:0}
[data-testid="stSidebar"] .st-key-cp2_fixed_nav .stButton button p{font-size:.82rem!important;line-height:1.3;white-space:normal}
[data-testid="stSidebar"] .st-key-cp2_fixed_nav .stButton button:is([kind="primary"],[data-testid="stBaseButton-primary"]){background:#214b5b!important;border-color:#66b2bc!important;box-shadow:none!important}
[data-testid="stSidebar"] .st-key-cp2_fixed_nav .stButton button:is([kind="primary"],[data-testid="stBaseButton-primary"])::after{content:"";height:8px;width:8px;flex:0 0 8px;border-radius:50%;background:#83d7d3;box-shadow:0 0 0 3px #83d7d329}
[data-testid="stSidebar"] .st-key-cp2_fixed_nav .stButton button:hover{background:#25485c!important;border-color:#5a91a5!important}
/* No generic solid pseudo-element: unmatched keys show text instead of a square. */
[data-testid="stSidebar"] .st-key-cp2_fixed_nav .stButton button{display:flex!important;justify-content:flex-start!important;align-items:center!important;text-align:left!important}
[data-testid="stSidebar"] .st-key-cp2_fixed_nav .stButton button [data-testid="stMarkdownContainer"]{flex:1;min-width:0;text-align:left!important}
[data-testid="stSidebar"] .st-key-cp2_fixed_nav .stButton button p{margin:0;text-align:left!important}
[data-testid="stSidebar"] .st-key-cp2_fixed_nav .stButton button>div{display:flex!important;justify-content:flex-start!important;text-align:left!important}
[data-testid="stSidebar"] .st-key-cp2_refresh button{gap:8px;background:#263d52;border-color:#405b72}
[data-testid="stSidebar"] [data-testid="stToggle"] label p{font-size:.84rem;white-space:normal}
.st-key-cp2_review_actions,.st-key-cp2_review_quick_notes,.st-key-cp2_review_footer{container-type:inline-size}
.st-key-cp2_review_actions [data-testid="stHorizontalBlock"]{gap:10px!important}
.st-key-cp2_review_actions .stButton button{min-height:47px;display:flex;justify-content:flex-start;align-items:center;gap:9px;text-align:left;padding:8px 11px;border:1px solid #cbd7e3!important;background:#fff!important;color:#34495d!important;box-shadow:none!important;font-size:.83rem!important}
.st-key-cp2_review_actions .stButton button p{color:#34495d!important;font-weight:600;white-space:normal;text-align:left}
.st-key-cp2_review_actions .stButton button:is([kind="primary"],[data-testid="stBaseButton-primary"]){color:#146d80!important;background:#e9f5f5!important;border:2px solid #146d80!important}
.st-key-cp2_review_actions .stButton button:is([kind="primary"],[data-testid="stBaseButton-primary"]) p{color:#146d80!important}
.st-key-cp2_review_actions .stButton button:hover{background:#f2fafb!important;border-color:#146d80!important}
.st-key-cp2_review_quick_notes [data-testid="stHorizontalBlock"]{gap:7px!important}
.st-key-cp2_review_quick_notes .stButton button{height:auto;min-height:29px;border-radius:999px!important;font-size:.75rem;padding:4px 7px;background:#fff;border-color:#dbe3ec}
.st-key-cp2_review_quick_notes .stButton button p{font-size:.75rem;font-weight:500;white-space:normal}
.st-key-cp2_review_confirm{background:#f7fafc;border-radius:10px}
.st-key-cp2_review_footer [data-testid="stHorizontalBlock"]{align-items:center}
.is-badge.escalated{background:#fff0d9;border-color:#d8bb83;color:#82510b}
@container(max-width:680px){
.st-key-cp2_review_actions [data-testid="stHorizontalBlock"],.st-key-cp2_review_quick_notes [data-testid="stHorizontalBlock"]{flex-wrap:wrap!important}
.st-key-cp2_review_actions [data-testid="stHorizontalBlock"]>[data-testid="stColumn"],.st-key-cp2_review_actions [data-testid="stHorizontalBlock"]>[data-testid="column"],.st-key-cp2_review_quick_notes [data-testid="stHorizontalBlock"]>[data-testid="stColumn"],.st-key-cp2_review_quick_notes [data-testid="stHorizontalBlock"]>[data-testid="column"]{flex:1 1 calc(50% - 10px)!important;min-width:0!important;width:calc(50% - 10px)!important}
}
@container(max-width:360px){
.st-key-cp2_review_actions [data-testid="stHorizontalBlock"]>[data-testid="stColumn"],.st-key-cp2_review_actions [data-testid="stHorizontalBlock"]>[data-testid="column"]{flex:1 1 100%!important;width:100%!important}
}
@media(max-height:760px){[data-testid="stSidebar"] .st-key-cp2_fixed_nav .stButton button{min-height:34px;padding-block:6px}}
</style>
"""
# Target the explicit new containers, current widget keys and previous app keys.
# A CSS background has no solid rectangle if the asset or selector is absent.
_LEGACY_NAV = {
    "operations": "Presentation-Demo", "overview": "Overview",
    "sensors": "Sensor-Monitoring", "ppe": "PPE-Detection",
    "risk": "Risk---XAI", "history": "Alert-History",
}

def _icon_rule(selector, mark, color, extra=""):
    return (f"{selector}{{content:'';display:inline-block;width:18px;height:18px;"
            f"flex:0 0 18px;background-color:transparent!important;"
            f"background-image:{_icon_image(mark,color)};"
            "background-size:contain;background-repeat:no-repeat;background-position:center;"
            "-webkit-mask:none;mask:none;"+extra+"}")

_generated=[]
for _key,_old in _LEGACY_NAV.items():
    _base='[data-testid="stSidebar"] .st-key-cp2_fixed_nav '
    _variants=[_base+".st-key-cp2_nav_icon_"+_key+" button",
               _base+".st-key-cp2_nav_"+_key+" button",
               _base+".st-key-cp2_nav_"+_old+" button"]
    _generated.append(_icon_rule(",".join(sel+"::before" for sel in _variants),_key,"#b5c9da"))
    _generated.append(_icon_rule(",".join(sel+':is([kind="primary"],[data-testid="stBaseButton-primary"])::before' for sel in _variants),_key,"#83d7d3"))
_generated.append(_icon_rule('.st-key-cp2_refresh button::before',"refresh","#d7e5ed"))
_generated.append(_icon_rule('[data-testid="stSidebar"] [data-testid="stExpander"] summary p::before',"settings","#b5c9da","width:16px;height:16px;vertical-align:-3px;margin-right:8px;"))
for _key in ("ack","escalate","false","none"):
    _sel=".st-key-cp2_review_actions .st-key-cp2_review_card_"+_key+" button"
    _generated.append(_icon_rule(_sel+"::before",_key,"#9a670a" if _key=="escalate" else "#485c70"))
    _generated.append(_icon_rule(_sel+':is([kind="primary"],[data-testid="stBaseButton-primary"])::before',_key,"#146d80"))
_POLISH_CSS+="<style>"+"".join(_generated)+"</style>"
CSS+=_POLISH_CSS


def esc(value):
    return escape(str(value), quote=True)

def badge(label, tone="info", dot=False):
    tone = tone if tone in {"live","test","high","medium","low","limited","info","neutral","pending","ack","escalated"} else "neutral"
    return f'<span class="is-badge {tone}">' + ('<span class="dot"></span>' if dot else '') + esc(label) + '</span>'

def brand_html():
    # Same original shield-and-pulse mark is used as the browser favicon.
    path=Path(__file__).resolve().parent/"console_assets"/"safety_mark.png"
    mark=base64.b64encode(path.read_bytes()).decode("ascii")
    return '<div class="is-brand"><div class="is-mark"><img alt="Industrial Safety shield" src="data:image/png;base64,'+mark+'"></div><div><div class="is-brand-name">Industrial Safety</div><div class="is-brand-sub">Explainable AI Monitoring</div></div></div>'

def context_html(mode, detail=None):
    if mode=="Simulation Test":
        return '<div class="is-context test"><b>SIMULATION / TEST DATA</b><span>'+esc(detail or "Fictional scenarios and test records · not live workplace incidents.")+'</span></div>'
    return '<div class="is-context"><b>LIVE OBSERVATIONS</b><span>'+esc(detail or "Local prototype telemetry and camera records · not validated workplace risk.")+'</span></div>'

def summary_html(rows, ppe, mode="Live Monitoring", stale_after=30):
    """A truthful summary, no claimed camera connection or real hazard status."""
    from event_review import review_counts
    if mode=="Simulation Test":
        return '<div class="is-summary">'+kpis_html([("Data source","Test","Separate test dataset"),("Telemetry","Recorded","Not live telemetry"),("Camera","Not used","Historical test counts"),("Reviews","N/A","Live observations only")])+'</div>'
    try:
        pending,high,escalated=review_counts()
    except Exception:
        pending,high,escalated="—","—","—"
    age="—"; note="No reading recorded"
    if rows:
        try:
            dt=datetime.fromisoformat(str(rows[0][5]).replace("Z","+00:00"))
            if dt.tzinfo is None: dt=dt.replace(tzinfo=timezone.utc)
            seconds=(datetime.now(timezone.utc)-dt).total_seconds()
            if seconds>=0:
                age=f"{int(seconds)} s" if seconds<60 else f"{int(seconds//60)} min" if seconds<3600 else f"{int(seconds//3600)} h"
                note="Fresh telemetry" if seconds<=stale_after else "Stale telemetry"
            else:
                note="Timestamp ahead of clock"
        except (ValueError,TypeError,IndexError,OverflowError):
            note="Timestamp unavailable"
    cam="Last saved" if ppe else "Not recorded"
    cam_note=(myt(ppe[0][3])+" MYT") if ppe else "No camera observation"
    return '<div class="is-summary">'+kpis_html([("High-priority reviews",str(high),"Pending High observations" if high!="—" else "Count unavailable"),("Pending reviews",str(pending),f"Unreviewed · {escalated} escalated" if pending!="—" else "Count unavailable"),("Telemetry age",age,note),("Camera record",cam,cam_note)])+'</div>'

def camera_context_html(test=False):
    detail="Select Live records to open the camera." if test else "Enable Camera below to start the live feed. No saved snapshot or measured FPS/latency is available."
    return '<div class="is-camera"><div class="is-camera-mark"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><rect x="2" y="5" width="15" height="14" rx="2"/><path d="m17 10 5-3v10l-5-3"/></svg></div><div><b>Camera preview</b><small>'+esc(detail)+'</small></div></div>'

def header_html(title, subtitle="", tag="", tone="test"):
    return '<div class="is-header"><div><h1>'+esc(title)+'</h1>'+('<p>'+esc(subtitle)+'</p>' if subtitle else '')+'</div>'+ (badge(tag,tone,True) if tag else '')+'</div>'

def section_html(title, detail="", tag="", tone="info"):
    right = badge(tag,tone,True) if tag else ('<small>'+esc(detail)+'</small>' if detail else '')
    return '<div class="is-section"><h2>'+esc(title)+'</h2>'+right+'</div>'

def kpis_html(items):
    content=[]
    for label,value,sub,*other in items:
        tone = other[0] if other and other[0] in ("limited","live") else ""
        meter = ""
        if len(other) > 1:
            # Optional display-only progress meter. Never a severity colour.
            percent = float(other[1])
            if 0 <= percent <= 100:
                meter = f'<div class="is-gas-meter" role="img" aria-label="{percent:.1f}% of ADC scale"><span style="width:{percent:.4f}%"></span></div>'
        content.append(f'<div class="is-kpi"><div class="label">{esc(label)}</div><div class="value">{esc(value)}</div>{meter}<div class="sub {tone}">{esc(sub)}</div></div>')
    return '<div class="is-kpis">'+''.join(content)+'</div>'

def strip_html(label, detail, tag="", tone="info"):
    return '<div class="is-strip"><div><b>'+esc(label)+'</b> &nbsp; '+esc(detail)+'</div>'+ (badge(tag,tone) if tag else '')+'</div>'

def result_html(level, title, detail, score=None):
    tone = str(level).lower() if level in ("Low","Medium","High") else "neutral"
    value = level if level in ("Low","Medium","High") else "Standby" if level == "Off" else "Unavailable"
    score_html = ''
    if score is not None:
        score_html=f'<div class="rscore">{float(score):.1%}<small>Model class score</small></div>'
    return f'<div class="is-result {tone}"><div><div class="rlabel">{esc(title)}</div><div class="rvalue">{esc(value)}</div><div class="rsub">{esc(detail)}</div></div>{score_html}</div>'

def response_html(level, text):
    """Show the expected test response only, never actual confirmed device state."""
    active = {"Low": "green", "Medium": "yellow", "High": "red"}.get(level)
    lights = "".join(f'<span class="is-light {color}{" on" if active==color else ""}"></span>' for color in ("red","yellow","green"))
    return '<div class="is-response"><div class="is-lights" aria-hidden="true">'+lights+'</div><div><b>Expected test output</b><small>'+esc(text)+' · device state unverified</small></div></div>'

def scoreline_html(scores):
    colors={"Low":"#27875d","Medium":"#c59124","High":"#cb454c"}
    result=[]
    for label in ("Low","Medium","High"):
        value=float(scores[label])
        width=max(0,min(100,value*100))
        result.append(f'<div class="is-scoreitem"><small>{label} class</small><b>{value:.1%}</b><div class="is-scoretrack"><i style="width:{width:.3f}%;--score-color:{colors[label]}"></i></div></div>')
    return '<div class="is-scoreline">'+''.join(result)+'</div>'

def shap_html(names, contributions, label):
    """Plot signed percentage-point contributions on a shared, truthful zero axis."""
    pairs=sorted([(str(n),float(v)*100) for n,v in zip(names,contributions) if math.isfinite(float(v))],key=lambda x:abs(x[1]),reverse=True)
    minimum=min([0.]+[v for _,v in pairs]); maximum=max([0.]+[v for _,v in pairs])
    # Symmetric only when both directions appear; single-direction plots use a zero endpoint.
    step=5
    lo=math.floor(minimum/step)*step; hi=math.ceil(maximum/step)*step
    if lo==hi: hi=5
    zero=(0-lo)/(hi-lo)*100
    lines=[]
    for n,value in pairs:
        end=(value-lo)/(hi-lo)*100
        start=min(zero,end); width=abs(end-zero)
        lines.append(f'<div class="is-chart-row"><div class="name">{esc(n)}</div><div class="is-track"><span class="is-axis" style="left:{zero:.4f}%"></span><span class="is-bar {"neg" if value<0 else ""}" style="left:{start:.4f}%;width:{width:.4f}%"></span></div><div class="number">{value:+.2f} pp</div></div>')
    return '<div class="is-chart"><h3>Feature contributions</h3><div class="sub">SHAP contribution to '+esc(label)+' class score · percentage points</div>'+''.join(lines)+f'<div class="is-axis-label"><span></span><div class="is-axis-scale"><span>{lo:g} pp</span><span>{hi:g} pp</span></div><span></span></div><div class="is-legend"><span><i></i>Increases class score</span><span class="negative"><i></i>Decreases class score</span></div></div>'

def myt(value, full=True):
    try:
        text = str(value)
        dt = datetime.fromisoformat(text.replace("Z","+00:00"))
        if dt.tzinfo is None: dt=dt.replace(tzinfo=timezone.utc)
        # Malaysia has a fixed UTC+8 offset; Windows may lack IANA tz data.
        from datetime import timedelta
        return dt.astimezone(timezone(timedelta(hours=8))).strftime("%d %b %Y, %H:%M:%S" if full else "%H:%M:%S")
    except (ValueError, TypeError, OverflowError):
        return "Unknown"

def _parse_json(message):
    try:
        start=str(message).find("{")
        value=json.loads(str(message)[start:]) if start>=0 else {}
        return value if isinstance(value,dict) else {}
    except (TypeError, ValueError):
        return {}

def event_summary(event, level, message):
    """Compact human-readable summary for the UI; original message is never modified."""
    event=str(event); message=str(message); payload=_parse_json(message)
    if event=="Presentation demo event":
        src=payload.get("source")
        if src=="synthetic_demo":
            return "Scenario completed", f"Run #{payload.get('run_id','—')} · {level} class"
        if src=="live_bench":
            return "Sensor test", f"{payload.get('signal','Test stopped')} · {level}"+(f" · {payload['value']}" if "value" in payload else "")
        if src=="manual_demo_stop": return "Indicator stop", "Stop requested"
        return "Test event", f"{level} classification"
    if event=="Demo indicator request":
        compact=message.replace("DEMO ONLY: ","",1)
        compact=compact.replace("Broker acknowledged command; verify the physical indicator","Broker ACK · device unverified")
        return "Indicator request",compact
    if event=="Simulated Risk":
        score=payload.get("class_score")
        try: suffix=f" · {float(score):.1%} model score"
        except (TypeError,ValueError): suffix=""
        return "Scenario classification",str(payload.get("classification",level))+suffix
    if event=="Vibration Event":
        reading=re.search(r"Reading #\d+",message)
        return "Vibration observed",(reading.group(0)+" · " if reading else "")+"Switch event recorded"
    if event=="MQ-2 Signal Change":
        return "Gas signal changed",message.replace("PROTOTYPE OBSERVATION: ","",1).split(". Prototype logging")[0]
    return event, message.replace("PROTOTYPE OBSERVATION: ","",1).replace("SIMULATION ONLY: ","",1)

def event_table_html(records):
    """Records: (source, id, event, level, message, status, timestamp)."""
    if not records:
        return '<div class="is-strip">No events to display.</div>'
    body=[]
    for source,ident,event,level,message,status,stamp in records:
        title,summary=event_summary(event,level,message)
        tone=str(level).lower() if str(level).lower() in {"high","medium","low","info"} else "neutral"
        source_tone="live" if source=="Live" else "test"
        status_tone=review_status_tone(status)
        compact=summary if len(summary)<=132 else summary[:129].rsplit(" ",1)[0]+"…"
        body.append(f'<tr><td class="etime">{esc(myt(stamp))}</td><td>{badge(source,source_tone)}</td><td><div class="etitle">{esc(title)}</div><div class="esub" title="{esc(summary)}">{esc(compact)}</div></td><td>{badge(level,tone)}</td><td>{badge(status,status_tone)}</td><td class="etime">#{esc(ident)}</td></tr>')
    return '<div class="is-tablewrap"><table class="is-table"><thead><tr><th>Time (MYT)</th><th>Source</th><th>Event</th><th>Level</th><th>Status</th><th>Ref.</th></tr></thead><tbody>'+''.join(body)+'</tbody></table></div>'

def render(st, markup):
    st.markdown(markup,unsafe_allow_html=True)

def apply_style(st):
    render(st,CSS)

def page_header(st,title,subtitle="",tag="",tone="test"):
    render(st,header_html(title,subtitle,tag,tone))

def section(st,title,detail="",tag="",tone="info"):
    render(st,section_html(title,detail,tag,tone))

def review_status_tone(status):
    return {"Pending":"pending","Acknowledged":"ack","Escalated":"escalated","Marked false positive":"neutral","No action required":"neutral","Test":"test","Unavailable":"limited"}.get(status,"neutral")


def show_events(st, records, key, limit=12, review_workflow=False, history_scope="Latest 100 loaded events.") :
    """Main table plus full evidence drawer. Review only live pending observations."""
    import event_review
    if review_workflow:
        saved=st.session_state.pop(key+"_review_success",None)
        if saved:
            st.success(saved)
    review_available=True
    try:
        review_map=event_review.reviews() if any(r[0]=="Live" for r in records) else {}
    except Exception as exc:
        review_map={}
        review_available=False
        st.warning(f"Review records unavailable: {exc}")
    raw=sorted(records,key=lambda r:(str(r[6]),str(r[0]),int(r[1])),reverse=True)
    effective=event_review.effective_records(raw,review_map)
    if not review_available:
        for row in effective:
            if row[0]=="Live" and row[5]=="Pending":
                row[5]="Unavailable"
    if not raw:
        if review_workflow:
            st.session_state.pop(key+"_export_prepared_export", None)
        render(st,event_table_html([]))
        return
    sources={r[0] for r in raw}
    source_filter="All"
    if len(sources)>1:
        source_filter=st.radio("Event source",["All","Live","Test"],horizontal=True,key=key+"_filter")
    if review_workflow:
        severity,status_filter=st.columns(2)
        level=severity.selectbox("Severity",["All","High","Medium","Low","Info"],key=key+"_severity")
        status=status_filter.selectbox("Review status",["All","Pending",*event_review.REVIEW_ACTIONS,"Test","Unavailable"],key=key+"_status")
        high_pending=st.checkbox("High severity · pending only",key=key+"_high_pending")
    else:
        level=status="All"; high_pending=False
    chosen=[r for r in effective if (source_filter=="All" or r[0]==source_filter) and
            (level=="All" or r[3]==level) and (status=="All" or r[5]==status) and
            (not high_pending or (r[3]=="High" and r[5]=="Pending"))]
    if not chosen:
        render(st,event_table_html([]))
        if review_workflow:
            st.session_state.pop(key+"_export_prepared_export", None)
            st.caption("No matching records to export.")
        return
    matches={(r[0],r[1]) for r in chosen}
    raw_selected=[r for r in raw if (r[0],r[1]) in matches]
    if review_workflow:
        from export_reports import event_report, export_controls
        selected_sources={r[0] for r in raw_selected}
        dataset=("Live records" if selected_sources=={"Live"} else
                 "Test records" if selected_sources=={"Test"} else "Live and test records")
        scope=(f"{history_scope} Severity: {level}; "
               f"Review status: {status}; High and pending only: {'Yes' if high_pending else 'No'}; "
               f"Source filter: {source_filter}.")
        with st.container(border=True):
            export_controls(st,event_report(raw_selected,review_map,dataset,scope,review_available),key+"_export")
    if review_workflow and len(chosen)>limit:
        pages=(len(chosen)+limit-1)//limit
        selected_page=st.selectbox("Event table page",list(range(1,pages+1)),key=key+"_page")
        start=(selected_page-1)*limit
        render(st,event_table_html(chosen[start:start+limit]))
        st.caption(f"Showing {start+1}–{min(start+limit,len(chosen))} of {len(chosen)} matching loaded records. Export includes all matching loaded records.")
    else:
        render(st,event_table_html(chosen[:limit]))
        if len(chosen)>limit:
            st.caption(f"Showing newest {limit} of {len(chosen)} loaded matching records.")
    with st.expander("Event Details and Review" if review_workflow else "Full event details"):
        lookup={(r[0],r[1]):r for r in chosen}
        raw_lookup={(r[0],r[1]):r for r in raw_selected}
        selected=st.selectbox("Choose event",list(lookup),format_func=lambda ref: f"{ref[0]} #{ref[1]} · {lookup[ref][2]} · {myt(lookup[ref][6])}",key=key+"_detail")
        record=lookup[selected]; original=raw_lookup[selected]
        render(st,strip_html(f"{record[0]} #{record[1]}",myt(record[6])+" MYT",record[5],review_status_tone(record[5])))
        render(st,'<div class="is-full-message">'+esc(original[4])+'</div>')
        info=review_map.get(record[1]) if record[0]=="Live" else None
        if info:
            st.caption(f"Local review · {info[0]} · {myt(info[2])} MYT")
            if info[1]: st.text(info[1])
            if review_workflow:
                if info[0]=="Escalated":
                    st.caption("Flagged for local follow-up. No external notification or issue closure is provided.")
                else:
                    st.caption("Review recorded. Original evidence retained; this is not a safety certification.")
        elif review_workflow and record[0]=="Test":
            st.caption("Test records are retained as test evidence; operator review is only available for live observations.")
        if review_workflow and review_available and record[0]=="Live" and record[5]=="Pending":
            from review_ui import render_review
            render_review(st,record,key)
