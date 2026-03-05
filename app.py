import streamlit as st
import pandas as pd
from datetime import datetime
from extractor import extract_invoice_data
from auditor import audit_invoice, reset_duplicate_store
from history_manager import (
    load_history, save_entry, clear_history,
    get_vendor_analytics, detect_duplicate_invoices,
    detect_price_patterns, detect_vendor_patterns
)
from rate_card_manager import (
    extract_rates_with_ai, save_extracted_rate_card,
    get_all_vendors, get_custom_vendors,
    delete_vendor, vendor_to_dataframe
)
from report_generator import build_report_data, generate_docx

st.set_page_config(page_title="AuditIQ", layout="wide", page_icon="🔍")

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;500;600;700;800&family=Fira+Code:wght@400;500&display=swap');

:root {
  --bg:        #f0f2f5;
  --surface:   #ffffff;
  --border:    #e4e8ef;
  --border2:   #f0f2f5;
  --text:      #0d1321;
  --text2:     #4a5568;
  --text3:     #94a3b8;
  --blue:      #1a56db;
  --blue-light:#eff6ff;
  --red:       #dc2626;
  --red-light: #fef2f2;
  --amber:     #d97706;
  --amber-light:#fffbeb;
  --green:     #059669;
  --green-light:#f0fdf4;
  --mono:      'Fira Code', monospace;
  --sans:      'Outfit', sans-serif;
}

html, body, [class*="css"] {
  font-family: var(--sans); color: var(--text);
  background: var(--bg);
}
#MainMenu, footer, header { visibility: hidden; }
.block-container { padding: 2rem 2.6rem 3rem; max-width: 1380px; background: var(--bg); }

/* ── SIDEBAR ─────────────────────────────────────── */
section[data-testid="stSidebar"] {
  background: #080d18;
  border-right: 1px solid #111827;
}
section[data-testid="stSidebar"] * { color: #64748b !important; }
section[data-testid="stSidebar"] hr { border-color: #111827 !important; margin: 1rem 0 !important; }

.sb-brand {
  padding: 0.2rem 0 1rem;
  border-bottom: 1px solid #111827;
  margin-bottom: 0.8rem;
}
.sb-logo {
  display: flex; align-items: center; gap: 9px; margin-bottom: 6px;
}
.sb-logo-mark {
  width: 30px; height: 30px; border-radius: 7px;
  background: linear-gradient(135deg, #1a56db 0%, #0ea5e9 100%);
  display: flex; align-items: center; justify-content: center;
  font-size: 14px; flex-shrink: 0; color: white;
}
.sb-app-name {
  font-family: var(--sans) !important;
  font-size: 1rem !important; font-weight: 700 !important;
  color: #f1f5f9 !important; letter-spacing: -0.01em;
}
.sb-tagline {
  font-size: 0.71rem !important; color: #334155 !important;
  line-height: 1.5; padding-left: 1px;
}
.sb-heading {
  font-size: 0.58rem !important; font-weight: 700 !important;
  letter-spacing: 0.16em; text-transform: uppercase;
  color: #1e293b !important; margin: 1.1rem 0 0.55rem;
}
.sb-item {
  display: flex; align-items: center; gap: 8px;
  font-size: 0.77rem !important; color: #475569 !important;
  padding: 3.5px 0; line-height: 1.4;
}
.sb-dot {
  width: 5px; height: 5px; border-radius: 50%;
  background: #1a56db; flex-shrink: 0;
}
.sb-pill {
  display: inline-flex; align-items: center;
  font-size: 0.64rem !important; background: #0f172a !important;
  border: 1px solid #1e293b; color: #475569 !important;
  padding: 2px 8px; border-radius: 5px;
  margin: 2px 2px 0 0; letter-spacing: 0.02em;
}
.sb-footer {
  position: absolute; bottom: 1.2rem; left: 0; right: 0;
  text-align: center; font-size: 0.65rem !important;
  color: #1e293b !important;
}

/* ── PAGE HEADER ─────────────────────────────────── */
.ph-wrap { margin-bottom: 1.6rem; }
.ph-eyebrow {
  font-size: 0.62rem; font-weight: 700; letter-spacing: 0.2em;
  text-transform: uppercase; color: var(--blue); margin-bottom: 6px;
}
.ph-title {
  font-size: 1.8rem; font-weight: 800; letter-spacing: -0.045em;
  color: var(--text); line-height: 1; margin-bottom: 6px;
}
.ph-title em { font-style: normal; color: var(--blue); }
.ph-sub {
  font-size: 0.78rem; color: var(--text3);
  font-weight: 400; letter-spacing: 0.01em;
}
.ph-rule {
  height: 1px; margin-top: 1.3rem;
  background: linear-gradient(90deg, var(--border) 0%, transparent 80%);
}

/* ── SECTION LABEL ───────────────────────────────── */
.section-label {
  font-size: 0.6rem; font-weight: 700; letter-spacing: 0.18em;
  text-transform: uppercase; color: var(--text3);
  margin-bottom: 0.55rem; margin-top: 1.2rem;
}

/* ── METRIC CARDS ────────────────────────────────── */
.metric-card {
  background: var(--surface); border: 1px solid var(--border);
  border-radius: 12px; padding: 1rem 1.2rem 0.9rem;
  position: relative; overflow: hidden;
}
.metric-card-accent {
  position: absolute; top: 0; left: 0; right: 0; height: 3px;
  background: var(--border); border-radius: 12px 12px 0 0;
}
.metric-card-accent.danger  { background: var(--red); }
.metric-card-accent.success { background: var(--green); }
.metric-card-accent.warn    { background: var(--amber); }
.metric-card-accent.blue    { background: var(--blue); }
.metric-label {
  font-size: 0.6rem; font-weight: 700; letter-spacing: 0.15em;
  text-transform: uppercase; color: var(--text3); margin-bottom: 0.4rem;
}
.metric-value {
  font-family: var(--mono); font-size: 1.4rem;
  font-weight: 500; color: var(--text);
  letter-spacing: -0.02em; line-height: 1.1;
}
.metric-value.danger  { color: var(--red); }
.metric-value.success { color: var(--green); }
.metric-value.warn    { color: var(--amber); }

/* ── INV CARDS ───────────────────────────────────── */
.inv-card {
  background: var(--surface); border: 1px solid var(--border);
  border-radius: 12px; padding: 1.2rem 1.5rem; margin-bottom: 1rem;
  box-shadow: 0 1px 4px rgba(0,0,0,0.04);
}
.inv-header {
  display: flex; justify-content: space-between; align-items: flex-start;
  margin-bottom: 1rem; padding-bottom: 0.75rem; border-bottom: 1px solid var(--border2);
}
.inv-name  { font-weight: 700; font-size: 0.9rem; color: var(--text); }
.inv-meta  { font-size: 0.72rem; color: var(--text3); margin-top: 3px; }
.inv-total { font-family: var(--mono); font-size: 0.95rem; font-weight: 500; text-align: right; }
.inv-overcharge { font-size: 0.71rem; color: var(--red); text-align: right; margin-top: 2px; font-weight: 600; }
.inv-clean      { font-size: 0.71rem; color: var(--green); text-align: right; margin-top: 2px; font-weight: 600; }

/* ── BADGES ──────────────────────────────────────── */
.badge {
  display: inline-block; padding: 2px 7px; border-radius: 4px;
  font-size: 0.6rem; font-weight: 700; letter-spacing: 0.07em; text-transform: uppercase;
}
.badge-high    { background: #fee2e2; color: #991b1b; }
.badge-medium  { background: #fef3c7; color: #78350f; }
.badge-clean   { background: #d1fae5; color: #065f46; }
.badge-default { background: #dbeafe; color: #1e40af; }
.badge-custom  { background: #fce7f3; color: #9d174d; }

/* ── FLAGS ───────────────────────────────────────── */
.flag-item   { padding: 0.7rem 0.95rem; border-radius: 9px; margin-bottom: 0.4rem; }
.flag-high   { background: var(--red-light); border: 1px solid #fecaca; border-left: 3px solid var(--red); }
.flag-medium { background: var(--amber-light); border: 1px solid #fde68a; border-left: 3px solid var(--amber); }
.flag-row    { display: flex; justify-content: space-between; align-items: flex-start; }
.flag-title  { font-weight: 600; font-size: 0.83rem; color: var(--text); margin-bottom: 3px; }
.flag-detail { color: var(--text2); font-size: 0.75rem; line-height: 1.55; }
.flag-amount { font-family: var(--mono); font-weight: 600; font-size: 0.8rem; color: var(--red); white-space: nowrap; margin-left: 1rem; }

/* ── ACTIONS ─────────────────────────────────────── */
.action-item   { padding: 0.65rem 1rem; border-radius: 8px; margin-bottom: 0.35rem; }
.action-high   { background: var(--red-light); border-left: 3px solid var(--red); }
.action-medium { background: var(--amber-light); border-left: 3px solid var(--amber); }
.action-title  { font-weight: 500; font-size: 0.82rem; color: var(--text); }
.action-sub    { color: var(--text2); font-size: 0.74rem; margin-top: 2px; }

/* ── ACCURACY ────────────────────────────────────── */
.acc-card {
  border-radius: 12px; padding: 1rem 1.35rem;
  display: flex; align-items: center; gap: 1.4rem;
  margin-bottom: 0.7rem; border: 1px solid;
}
.acc-card.success { background: var(--green-light); border-color: #bbf7d0; }
.acc-card.warn    { background: var(--amber-light); border-color: #fde68a; }
.acc-card.danger  { background: var(--red-light);   border-color: #fecaca; }
.acc-score {
  font-family: var(--sans); font-size: 2.5rem;
  font-weight: 800; line-height: 1; min-width: 76px; text-align: center;
  letter-spacing: -0.04em;
}
.acc-score.success { color: var(--green); }
.acc-score.warn    { color: var(--amber); }
.acc-score.danger  { color: var(--red);   }
.acc-bar-wrap { background: #e2e8f0; border-radius: 99px; height: 5px; margin: 5px 0; overflow: hidden; }
.acc-bar { height: 5px; border-radius: 99px; }
.acc-bar.success { background: var(--green); }
.acc-bar.warn    { background: var(--amber); }
.acc-bar.danger  { background: var(--red);   }

/* ── FINANCE DASHBOARD ───────────────────────────── */
.fd-hero {
  background: #080d18; border: 1px solid #111827;
  border-radius: 14px; padding: 1.7rem 2.2rem; margin-bottom: 1.4rem;
  position: relative; overflow: hidden;
}
.fd-hero::after {
  content: ""; position: absolute; top: -80px; right: -80px;
  width: 260px; height: 260px; border-radius: 50%;
  background: radial-gradient(circle, rgba(26,86,219,0.12) 0%, transparent 70%);
  pointer-events: none;
}
.fd-hero-title {
  font-size: 1.2rem; font-weight: 800; color: #f1f5f9;
  margin-bottom: 4px; letter-spacing: -0.035em;
}
.fd-hero-sub { font-size: 0.75rem; color: #334155; }

.hold-banner {
  background: var(--red-light); border: 1px solid #fecaca;
  border-left: 4px solid var(--red); border-radius: 10px;
  padding: 0.95rem 1.35rem; margin-bottom: 0.9rem;
}
.hold-title { font-weight: 700; font-size: 0.86rem; color: #991b1b; margin-bottom: 4px; }
.hold-body  { font-size: 0.78rem; color: #7f1d1d; line-height: 1.65; }

.dispute-card {
  background: var(--red-light); border: 1px solid #fecaca;
  border-left: 4px solid var(--red); border-radius: 10px;
  padding: 0.95rem 1.35rem; margin-bottom: 0.55rem;
}
.dispute-head  { display: flex; justify-content: space-between; align-items: flex-start; }
.dispute-title { font-weight: 700; font-size: 0.84rem; color: #991b1b; margin-bottom: 4px; }
.dispute-body  { font-size: 0.77rem; color: #7f1d1d; line-height: 1.65; }
.dispute-amt   { font-family: var(--mono); font-weight: 600; font-size: 0.95rem; color: var(--red); white-space: nowrap; margin-left: 1.2rem; }

.review-card {
  background: var(--amber-light); border: 1px solid #fde68a;
  border-left: 4px solid var(--amber); border-radius: 10px;
  padding: 0.95rem 1.35rem; margin-bottom: 0.55rem;
}
.review-title { font-weight: 700; font-size: 0.84rem; color: #92400e; margin-bottom: 4px; }
.review-body  { font-size: 0.77rem; color: #78350f; line-height: 1.65; }

.safe-card {
  background: var(--green-light); border: 1px solid #bbf7d0;
  border-left: 4px solid var(--green); border-radius: 10px;
  padding: 0.75rem 1.2rem; margin-bottom: 0.5rem;
}
.safe-title { font-weight: 600; font-size: 0.81rem; color: #065f46; }

/* ── DOWNLOAD BOX ────────────────────────────────── */
.dl-box {
  background: var(--surface); border: 1px solid var(--border);
  border-radius: 14px; padding: 1.9rem 2.2rem;
  text-align: center; margin-top: 0.5rem;
}
.dl-box-title { font-weight: 800; font-size: 0.98rem; color: var(--text); margin-bottom: 6px; letter-spacing: -0.02em; }
.dl-box-sub   { font-size: 0.77rem; color: var(--text3); line-height: 1.75; margin-bottom: 1.2rem; }
.dl-features  { display: flex; justify-content: center; gap: 0.5rem; margin-bottom: 1.5rem; flex-wrap: wrap; }
.dl-feature   { font-size: 0.68rem; color: var(--blue); background: var(--blue-light); padding: 3px 10px; border-radius: 20px; font-weight: 600; border: 1px solid #bfdbfe; }

/* ── PATTERNS ────────────────────────────────────── */
.pattern-card   { background: var(--surface); border: 1px solid var(--border); border-radius: 10px; padding: 1rem 1.25rem; margin-bottom: 0.7rem; }
.pattern-high   { border-left: 4px solid var(--red); background: var(--red-light); }
.pattern-medium { border-left: 4px solid var(--amber); background: var(--amber-light); }
.pattern-title  { font-weight: 700; font-size: 0.85rem; color: var(--text); margin-bottom: 4px; }
.pattern-body   { font-size: 0.77rem; color: var(--text2); line-height: 1.65; }

/* ── SUMMARY ROWS ────────────────────────────────── */
.summary-row { display: flex; justify-content: space-between; padding: 0.42rem 0; border-bottom: 1px solid var(--border2); font-size: 0.82rem; }
.summary-key { color: var(--text3); }
.summary-val { font-weight: 600; font-family: var(--mono); font-size: 0.79rem; }

/* ── PREVIEW CARD ────────────────────────────────── */
.preview-card  { background: var(--green-light); border: 1px solid #bbf7d0; border-radius: 10px; padding: 1rem 1.35rem; margin-bottom: 1rem; }
.preview-title { font-weight: 700; font-size: 0.9rem; color: #065f46; margin-bottom: 4px; }
.preview-meta  { font-size: 0.75rem; color: var(--green); }

/* ── BUTTONS ─────────────────────────────────────── */
.stButton > button {
  background: var(--text) !important; color: #f8fafc !important;
  border: none !important; border-radius: 8px !important;
  font-family: var(--sans) !important; font-weight: 600 !important;
  font-size: 0.82rem !important; padding: 0.52rem 1.4rem !important;
  letter-spacing: 0.01em !important;
}
.stButton > button:hover { background: #1a56db !important; }

/* ── TABS ────────────────────────────────────────── */
.stTabs [data-baseweb="tab-list"] { border-bottom: 1px solid var(--border); gap: 0; background: transparent; }
.stTabs [data-baseweb="tab"] {
  font-family: var(--sans) !important; font-size: 0.73rem !important;
  font-weight: 600 !important; letter-spacing: 0.07em !important;
  text-transform: uppercase !important; color: var(--text3) !important;
  padding: 0.6rem 1.2rem !important; border-radius: 0 !important;
}
.stTabs [aria-selected="true"] { color: var(--text) !important; border-bottom: 2px solid var(--blue) !important; }
.stTabs [data-baseweb="tab"]:hover { color: var(--text2) !important; }

/* ── EXPANDERS ───────────────────────────────────── */
.streamlit-expanderHeader {
  font-size: 0.7rem !important; font-weight: 700 !important;
  text-transform: uppercase !important; letter-spacing: 0.1em !important;
  color: var(--text3) !important;
}

/* ── MISC ────────────────────────────────────────── */
hr { border: none; border-top: 1px solid var(--border2); margin: 1.2rem 0; }
[data-testid="stDataFrame"] { border-radius: 10px; overflow: hidden; }
[data-testid="stFileUploader"] section {
  border: 1.5px dashed var(--border) !important;
  border-radius: 10px !important; background: var(--surface) !important;
  transition: border-color 0.2s, background 0.2s;
}
[data-testid="stFileUploader"] section:hover {
  border-color: var(--blue) !important; background: var(--blue-light) !important;
}
</style>
""", unsafe_allow_html=True)

# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("""
    <div class="sb-brand">
        <div class="sb-logo">
            <div class="sb-logo-mark">🔍</div>
            <span class="sb-app-name">AuditIQ</span>
        </div>
        <div class="sb-tagline">AI-powered cross-checking,<br>accuracy scoring & finance reporting.</div>
    </div>
    <div class="sb-heading">Detection Engine</div>
    <div class="sb-item"><div class="sb-dot"></div>Rate &amp; price overcharges</div>
    <div class="sb-item"><div class="sb-dot"></div>GST rate verification</div>
    <div class="sb-item"><div class="sb-dot"></div>HSN code validation</div>
    <div class="sb-item"><div class="sb-dot"></div>Mystery surcharge flagging</div>
    <div class="sb-item"><div class="sb-dot"></div>Calculation error detection</div>
    <div class="sb-item"><div class="sb-dot"></div>Duplicate invoice detection</div>
    <div class="sb-item"><div class="sb-dot"></div>Historical price deviation</div>
    <div class="sb-item"><div class="sb-dot"></div>Recurring pattern analysis</div>
    <div class="sb-heading">Supported Formats</div>
    <div style="padding: 2px 0 4px;">
        <span class="sb-pill">PDF</span>
        <span class="sb-pill">PNG</span>
        <span class="sb-pill">JPG</span>
        <span class="sb-pill">WEBP</span>
        <span class="sb-pill">TIFF</span>
        <span class="sb-pill">Excel</span>
        <span class="sb-pill">Word</span>
    </div>
    """, unsafe_allow_html=True)

st.markdown("""
<div class="ph-wrap">
    <div class="ph-eyebrow">Mosaic Wellness · Finance Operations</div>
    <div class="ph-title">Audit<em>IQ</em></div>
    <div class="ph-sub">Automated cross-checking &nbsp;·&nbsp; Accuracy scoring &nbsp;·&nbsp; Pattern detection &nbsp;·&nbsp; Finance reporting</div>
    <div class="ph-rule"></div>
</div>
""", unsafe_allow_html=True)

# ── Session state ─────────────────────────────────────────────────────────────
for k, v in [("batch_results",[]),("single_result",None),("extracted_rate_card",None)]:
    if k not in st.session_state:
        st.session_state[k] = v


# ── Shared render helpers ─────────────────────────────────────────────────────
def render_accuracy(accuracy):
    score = accuracy["overall_score"]; cls = accuracy["color"]
    ea = accuracy["extraction_accuracy"]; dc = accuracy["detection_confidence"]
    weak = accuracy["weak_fields"]
    be = "success" if ea>=88 else "warn" if ea>=70 else "danger"
    bd = "success" if dc>=88 else "warn" if dc>=70 else "danger"
    st.markdown(f"""
    <div class="acc-card {cls}">
        <div><div class="acc-score {cls}">{score}%</div></div>
        <div style="flex:1">
            <div style="font-weight:600;font-size:0.9rem">Audit Accuracy — Grade {accuracy['grade']}</div>
            <div style="font-size:0.75rem;color:#6b7280;margin-bottom:8px">{accuracy['label']}</div>
            <div style="font-size:0.72rem;color:#6b7280;margin-bottom:2px;display:flex;justify-content:space-between"><span>Extraction Accuracy</span><span>{ea}%</span></div>
            <div class="acc-bar-wrap"><div class="acc-bar {be}" style="width:{ea}%"></div></div>
            <div style="font-size:0.72rem;color:#6b7280;margin-top:6px;margin-bottom:2px;display:flex;justify-content:space-between"><span>Detection Confidence</span><span>{dc}%</span></div>
            <div class="acc-bar-wrap"><div class="acc-bar {bd}" style="width:{dc}%"></div></div>
        </div>
    </div>""", unsafe_allow_html=True)
    if weak:
        st.markdown(f'<div style="font-size:0.72rem;color:#9ca3af;padding:4px 1.4rem 8px">Low-confidence fields: {", ".join(weak)}</div>', unsafe_allow_html=True)

def render_invoice_detail(result):
    if "error" in result:
        st.error(f"**{result['file']}** — {result['error']}")
        return
    ext = result["extracted"]; aud = result["audit"]; acc = aud.get("accuracy",{})
    fname = result.get("file","Invoice"); oc = aud["total_overcharge"]
    total = ext.get("total_amount",0) or 0; n = len(aud["flags"])
    st.markdown(f"""
    <div class="inv-card"><div class="inv-header">
        <div>
            <div class="inv-name">{fname} &nbsp;<span class="badge {'badge-high' if oc>0 else 'badge-clean'}">{f'{n} Issue(s) Found' if n>0 else 'Clean'}</span></div>
            <div class="inv-meta">{ext.get('vendor_name','Unknown')} &nbsp;·&nbsp; Invoice #{ext.get('invoice_number','—')} &nbsp;·&nbsp; {ext.get('invoice_date','—')}</div>
        </div>
        <div>
            <div class="inv-total">₹{total:,.0f}</div>
            <div class="{'inv-overcharge' if oc>0 else 'inv-clean'}">{'Overcharge: ₹'+f'{oc:,.0f}' if oc>0 else 'No overcharges'}</div>
        </div>
    </div></div>""", unsafe_allow_html=True)
    sub = ext.get("subtotal",0) or 0; gst_a = ext.get("gst_amount",0) or 0; gst_r = ext.get("gst_rate",0) or 0
    for col,lbl,val,cls in zip(st.columns(5),[f"Subtotal",f"GST ({gst_r}%)","Total Billed","Overcharge","Correct Amount"],[f"₹{sub:,.0f}",f"₹{gst_a:,.0f}",f"₹{total:,.0f}",f"₹{oc:,.0f}",f"₹{total-oc:,.0f}"],["",'','', "danger" if oc>0 else "success","success"]):
        with col: st.markdown(f'<div class="metric-card"><div class="metric-card-accent {cls}"></div><div class="metric-label">{lbl}</div><div class="metric-value {cls}">{val}</div></div>',unsafe_allow_html=True)
    if acc:
        st.markdown('<div class="section-label">Audit Accuracy</div>',unsafe_allow_html=True)
        render_accuracy(acc)
        with st.expander("Field-level accuracy"):
            st.dataframe(pd.DataFrame([{"Field":f.replace("_"," ").title(),"Value":s["value"],"Score":f"{s['score']}%","Priority":s["priority"]} for f,s in acc.get("field_scores",{}).items()]),use_container_width=True,hide_index=True)
    items = ext.get("line_items",[])
    if items:
        st.markdown('<div class="section-label">Line Items</div>',unsafe_allow_html=True)
        df=pd.DataFrame(items); df.columns=[c.replace("_"," ").title() for c in df.columns]
        st.dataframe(df,use_container_width=True,hide_index=True)
    hsn=ext.get("hsn_codes",[])
    if hsn:
        st.markdown('<div class="section-label">HSN / SAC Codes</div>',unsafe_allow_html=True)
        st.markdown(f'<span style="font-family:\'DM Mono\',monospace;font-size:0.82rem;color:#374151">{" · ".join(str(h) for h in hsn)}</span>',unsafe_allow_html=True)
    if aud["flags"]:
        st.markdown(f'<div class="section-label">Issues Detected — {n} problem(s)</div>',unsafe_allow_html=True)
        for flag in aud["flags"]:
            sc="flag-high" if flag["severity"]=="HIGH" else "flag-medium"
            bc="badge-high" if flag["severity"]=="HIGH" else "badge-medium"
            st.markdown(f"""<div class="flag-item {sc}"><div class="flag-row"><div>
                <div class="flag-title"><span class="badge {bc}">{flag['severity']}</span>&nbsp; {flag['type']} &nbsp;<span style="font-size:0.7rem;color:#9ca3af">Confidence: {flag.get('confidence','—')}%</span></div>
                <div class="flag-detail"><strong>Item:</strong> {flag['item']} &nbsp;·&nbsp; <strong>Expected:</strong> {flag['expected']} &nbsp;·&nbsp; <strong>Charged:</strong> {flag['charged']}</div>
                {f'<div style="font-size:0.72rem;color:#9ca3af;margin-top:3px">{flag.get("reasoning","")}</div>' if flag.get("reasoning") else ''}
            </div><div class="flag-amount">{flag['overcharge']}</div></div></div>""",unsafe_allow_html=True)
    else:
        st.markdown('<div style="color:#059669;font-size:0.85rem;padding:0.5rem 0;">No discrepancies found. Invoice matches contract terms.</div>',unsafe_allow_html=True)
    if aud["flags"]:
        st.markdown('<div class="section-label">Recommended Actions</div>',unsafe_allow_html=True)
        for i,flag in enumerate(aud["flags"]):
            cls="action-high" if flag["severity"]=="HIGH" else "action-medium"
            t=f"Dispute <strong>{flag['type']}</strong> on {flag['item']} — raise debit note for {flag['overcharge']}." if flag["severity"]=="HIGH" else f"Review <strong>{flag['type']}</strong> — {flag['item']}."
            s="Do not release payment until vendor provides written correction." if flag["severity"]=="HIGH" else f"Request written justification. Hold {flag['overcharge']} in dispute."
            st.markdown(f'<div class="action-item {cls}"><div class="action-title">{i+1}. {t}</div><div class="action-sub">{s}</div></div>',unsafe_allow_html=True)
    with st.expander("Invoice Details"):
        detail_rows = []
        for k, v in ext.items():
            if k == "line_items" or k == "hsn_codes": continue
            if v is None or v == "" or v == 0: continue
            detail_rows.append({"Field": k.replace("_"," ").title(), "Value": str(v)})
        if detail_rows:
            st.dataframe(pd.DataFrame(detail_rows), use_container_width=True, hide_index=True)
    st.markdown("<hr/>",unsafe_allow_html=True)


# ══════════════════════════════════════════════════════════════════════════════
tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs([
    "Single Invoice", "Batch Processing", "Finance Dashboard",
    "Rate Cards", "Audit History", "Patterns & Insights"
])

# ── TAB 1: Single ─────────────────────────────────────────────────────────────
with tab1:
    c1,c2 = st.columns([1,1],gap="large")
    with c1:
        st.markdown('<div class="section-label">Upload Invoice</div>',unsafe_allow_html=True)
        f = st.file_uploader("Invoice",type=["pdf","png","jpg","jpeg","webp","tiff","bmp","xlsx","xls","docx"],label_visibility="collapsed")
        if f:
            st.markdown(f'<span style="font-size:0.82rem;color:#6b7280">{f.name} · {f.size/1024:.1f} KB</span>',unsafe_allow_html=True)
            if st.button("Run Audit",use_container_width=True):
                with st.spinner("Extracting and auditing..."):
                    try:
                        hist = load_history()
                        ext = extract_invoice_data(f)
                        aud = audit_invoice(ext, history=hist)
                        st.session_state.single_result = {"file":f.name,"extracted":ext,"audit":aud}
                        save_entry(ext.get("vendor_name","Unknown"),ext.get("invoice_number","—"),ext.get("invoice_date","—"),ext.get("total_amount",0),aud["total_overcharge"],len(aud["flags"]),f.name,aud["flags"],extracted_data=ext)
                    except Exception as e: st.error(f"Error: {e}")
    with c2:
        if st.session_state.single_result and "error" not in st.session_state.single_result:
            r=st.session_state.single_result; ext=r["extracted"]; acc=r["audit"].get("accuracy",{})
            st.markdown('<div class="section-label">Quick Summary</div>',unsafe_allow_html=True)
            oc=r["audit"]["total_overcharge"]
            for key,val,danger in [("Vendor",ext.get("vendor_name","—"),False),("Invoice No.",ext.get("invoice_number","—"),False),("Date",ext.get("invoice_date","—"),False),("GST Rate",f"{ext.get('gst_rate','—')}%",False),("Total Billed",f"₹{ext.get('total_amount',0):,.0f}",False),("Overcharge",f"₹{oc:,.0f}",oc>0),("Issues Found",str(len(r["audit"]["flags"])),len(r["audit"]["flags"])>0),("Audit Score",f"{acc.get('overall_score','—')}% (Grade {acc.get('grade','—')})",False)]:
                c="#dc2626" if danger else "#111827"
                st.markdown(f'<div class="summary-row"><span class="summary-key">{key}</span><span class="summary-val" style="color:{c}">{val}</span></div>',unsafe_allow_html=True)
    if st.session_state.single_result:
        st.markdown("<hr/>",unsafe_allow_html=True)
        render_invoice_detail(st.session_state.single_result)

# ── TAB 2: Batch ──────────────────────────────────────────────────────────────
with tab2:
    st.markdown('<div class="section-label">Upload Multiple Invoices</div>',unsafe_allow_html=True)
    bfs = st.file_uploader("Invoices",type=["pdf","png","jpg","jpeg","webp","tiff","bmp","xlsx","xls","docx"],accept_multiple_files=True,label_visibility="collapsed")
    if bfs:
        st.markdown(f'<span style="font-size:0.82rem;color:#6b7280">{len(bfs)} file(s) selected</span>',unsafe_allow_html=True)
        if st.button("Run Batch Audit"):
            reset_duplicate_store()
            results=[]; hist=load_history()
            prog=st.progress(0,text="Starting...")
            for i,bf in enumerate(bfs):
                prog.progress((i+1)/len(bfs),text=f"Auditing {bf.name} ({i+1}/{len(bfs)})...")
                try:
                    ext=extract_invoice_data(bf); aud=audit_invoice(ext,history=hist)
                    results.append({"file":bf.name,"extracted":ext,"audit":aud})
                    save_entry(ext.get("vendor_name","Unknown"),ext.get("invoice_number","—"),ext.get("invoice_date","—"),ext.get("total_amount",0),aud["total_overcharge"],len(aud["flags"]),bf.name,aud["flags"],extracted_data=ext)
                    hist=load_history()
                except Exception as e: results.append({"file":bf.name,"error":str(e)})
            prog.empty(); st.session_state.batch_results=results
    if st.session_state.batch_results:
        results=st.session_state.batch_results
        valid=[r for r in results if "error" not in r]; failed=[r for r in results if "error" in r]
        tb=sum(r["extracted"].get("total_amount",0) or 0 for r in valid)
        to=sum(r["audit"]["total_overcharge"] for r in valid)
        ti=sum(len(r["audit"]["flags"]) for r in valid)
        fl=sum(1 for r in valid if r["audit"]["total_overcharge"]>0)
        aa=round(sum(r["audit"].get("accuracy",{}).get("overall_score",0) for r in valid)/len(valid)) if valid else 0
        st.markdown('<div class="section-label">Batch Summary</div>',unsafe_allow_html=True)
        for col,lbl,val,cls in zip(st.columns(6),["Processed","Total Billed","Total Overcharge","Issues Found","Flagged","Avg Accuracy"],[str(len(valid)),f"₹{tb:,.0f}",f"₹{to:,.0f}",str(ti),f"{fl}/{len(valid)}",f"{aa}%"],["","","danger" if to>0 else "success","danger" if ti>0 else "success","warn" if fl>0 else "success","success" if aa>=88 else "warn"]):
            with col: st.markdown(f'<div class="metric-card"><div class="metric-card-accent {cls}"></div><div class="metric-label">{lbl}</div><div class="metric-value {cls}">{val}</div></div>',unsafe_allow_html=True)
        st.markdown('<div class="section-label" style="margin-top:1.5rem">Invoice Overview</div>',unsafe_allow_html=True)
        rows=[]
        for r in valid:
            ext=r["extracted"]; aud=r["audit"]; acc=aud.get("accuracy",{})
            rows.append({"File":r["file"],"Vendor":ext.get("vendor_name","—"),"Invoice No.":ext.get("invoice_number","—"),"Date":ext.get("invoice_date","—"),"GST":f"{ext.get('gst_rate','—')}%","Total Billed":f"₹{ext.get('total_amount',0):,.0f}","Overcharge":f"₹{aud['total_overcharge']:,.0f}","Issues":len(aud["flags"]),"Issue Types":", ".join(set(f["type"] for f in aud["flags"])) or "None","Accuracy":f"{acc.get('overall_score','—')}% ({acc.get('grade','—')})","Status":"Review Required" if aud["total_overcharge"]>0 else "Clean"})
        if rows: st.dataframe(pd.DataFrame(rows),use_container_width=True,hide_index=True)
        st.markdown("<hr/>",unsafe_allow_html=True)
        st.markdown('<div class="section-label">Detailed Invoice Breakdown</div>',unsafe_allow_html=True)
        for r in sorted(valid,key=lambda x:x["audit"]["total_overcharge"],reverse=True): render_invoice_detail(r)
        for r in failed: st.error(f"**{r['file']}** — {r['error']}")

# ── TAB 3: Finance Dashboard ──────────────────────────────────────────────────
with tab3:
    history = load_history()
    valid   = [r for r in st.session_state.batch_results if "error" not in r]

    if not valid and not history:
        st.markdown('<div style="font-size:0.85rem;color:#9ca3af;padding:1rem 0;">Run a batch or single audit first to generate the Finance Dashboard.</div>',unsafe_allow_html=True)
    else:
        # Compute KPIs — prefer current batch, fall back to history
        if valid:
            tb   = sum(r["extracted"].get("total_amount",0) or 0 for r in valid)
            to   = sum(r["audit"]["total_overcharge"] for r in valid)
            ti   = sum(len(r["audit"]["flags"]) for r in valid)
            fl   = sum(1 for r in valid if r["audit"]["total_overcharge"]>0)
            cl   = len(valid)-fl
            aa   = round(sum(r["audit"].get("accuracy",{}).get("overall_score",0) for r in valid)/len(valid)) if valid else 0
        else:
            tb = sum(h.get("total",0) for h in history)
            to = sum(h.get("overcharge",0) for h in history)
            ti = sum(h.get("issues",0) for h in history)
            fl = sum(1 for h in history if h.get("overcharge",0)>0)
            cl = len(history)-fl; aa = 0

        ocp = (to/tb*100) if tb>0 else 0
        monthly_exposure = to*(30/7)

        # ── Hero ─────────────────────────────────────────────────────────────
        source_label = f"{len(valid)} invoice(s) from current batch" if valid else f"{len(history)} invoice(s) from audit history"
        st.markdown(f"""
        <div class="fd-hero">
            <div class="fd-hero-title">Finance Action Dashboard</div>
            <div class="fd-hero-sub">{source_label} &nbsp;·&nbsp; {datetime.now().strftime("%d %b %Y, %I:%M %p")}</div>
        </div>""",unsafe_allow_html=True)

        # ── KPIs ──────────────────────────────────────────────────────────────
        for col,lbl,val,cls in zip(st.columns(6),
            ["Total Billed","Total Overcharge","Flagged Invoices","Clean Invoices","Overcharge Rate","Avg Accuracy"],
            [f"₹{tb:,.0f}",f"₹{to:,.0f}",str(fl),str(cl),f"{ocp:.1f}%",f"{aa}%"],
            ["","danger" if to>0 else "success","danger" if fl>0 else "success","success","warn" if ocp>2 else "success","success" if aa>=88 else "warn"]):
            with col: st.markdown(f'<div class="metric-card"><div class="metric-card-accent {cls}"></div><div class="metric-label">{lbl}</div><div class="metric-value {cls}">{val}</div></div>',unsafe_allow_html=True)

        # ── Payment hold banner ───────────────────────────────────────────────
        if to > 0:
            st.markdown("<br/>",unsafe_allow_html=True)
            st.markdown(f"""
            <div class="hold-banner">
                <div class="hold-title">⚠ PAYMENT HOLD REQUIRED</div>
                <div class="hold-body">
                    Total overcharge of <strong>₹{to:,.0f}</strong> detected across <strong>{fl} invoice(s)</strong>.
                    Do not release payment on flagged invoices until disputes are formally resolved.
                    At this rate, estimated monthly exposure is <strong>₹{monthly_exposure:,.0f}</strong>.
                </div>
            </div>""",unsafe_allow_html=True)

        st.markdown("<hr/>",unsafe_allow_html=True)

        # ── Immediate Actions ─────────────────────────────────────────────────
        st.markdown('<div class="section-label">Immediate Actions — HIGH Priority</div>',unsafe_allow_html=True)
        any_high = False
        if valid:
            for r in sorted(valid,key=lambda x:x["audit"]["total_overcharge"],reverse=True):
                ext=r["extracted"]; aud=r["audit"]
                high_flags=[f for f in aud["flags"] if f["severity"]=="HIGH" and f["type"]!="Unknown Vendor"]
                for flag in high_flags:
                    any_high=True
                    st.markdown(f"""
                    <div class="dispute-card">
                        <div class="dispute-head">
                            <div>
                                <div class="dispute-title">DISPUTE — {flag['type']}</div>
                                <div class="dispute-body">
                                    <strong>Vendor:</strong> {ext.get('vendor_name','—')} &nbsp;·&nbsp; <strong>Invoice:</strong> #{ext.get('invoice_number','—')} &nbsp;·&nbsp; <strong>Date:</strong> {ext.get('invoice_date','—')}<br/>
                                    <strong>Item:</strong> {flag['item']}<br/>
                                    <strong>Expected:</strong> {flag['expected']} &nbsp;·&nbsp; <strong>Charged:</strong> {flag['charged']}<br/>
                                    <strong>Action:</strong> Raise debit note immediately. Do not release payment until vendor confirms correction in writing.
                                    &nbsp;·&nbsp; <strong>Confidence:</strong> {flag.get('confidence','—')}%
                                </div>
                            </div>
                            <div class="dispute-amt">{flag['overcharge']}</div>
                        </div>
                    </div>""",unsafe_allow_html=True)

        if not any_high:
            st.markdown('<div style="color:#059669;font-size:0.85rem;padding:0.4rem 0;">No high-priority disputes required.</div>',unsafe_allow_html=True)

        # Medium priority
        any_med = False
        if valid:
            for r in valid:
                ext=r["extracted"]; aud=r["audit"]
                med_flags=[f for f in aud["flags"] if f["severity"]=="MEDIUM" and f["type"]!="Unknown Vendor"]
                for flag in med_flags:
                    any_med=True
                    st.markdown(f"""
                    <div class="review-card">
                        <div class="review-title">REVIEW — {flag['type']}</div>
                        <div class="review-body">
                            <strong>Vendor:</strong> {ext.get('vendor_name','—')} &nbsp;·&nbsp; <strong>Invoice:</strong> #{ext.get('invoice_number','—')}<br/>
                            <strong>Item:</strong> {flag['item']} — charged {flag['charged']}<br/>
                            <strong>Action:</strong> Request written justification from vendor. Hold {flag['overcharge']} in dispute until resolved.
                        </div>
                    </div>""",unsafe_allow_html=True)

        # Safe to process
        if valid:
            safe = [r for r in valid if r["audit"]["total_overcharge"]==0 and len([f for f in r["audit"]["flags"] if f["type"]!="Unknown Vendor"])==0]
            if safe:
                st.markdown('<div class="section-label">Safe to Process</div>',unsafe_allow_html=True)
                for r in safe:
                    ext=r["extracted"]
                    st.markdown(f"""
                    <div class="safe-card">
                        <div class="safe-title">✓ {r['file']} — {ext.get('vendor_name','—')} · Invoice #{ext.get('invoice_number','—')} · ₹{ext.get('total_amount',0):,.0f} — No issues detected. Payment can be processed.</div>
                    </div>""",unsafe_allow_html=True)

        st.markdown("<hr/>",unsafe_allow_html=True)

        # ── Vendor Risk Summary ───────────────────────────────────────────────
        analytics = get_vendor_analytics(history)
        if analytics:
            st.markdown('<div class="section-label">Vendor Risk Summary</div>',unsafe_allow_html=True)
            st.dataframe(pd.DataFrame(analytics),use_container_width=True,hide_index=True)

        st.markdown("<hr/>",unsafe_allow_html=True)

        # ── Download Report ───────────────────────────────────────────────────
        st.markdown('<div class="section-label">Downloadable Finance Report</div>',unsafe_allow_html=True)
        st.markdown("""
        <div class="dl-box">
            <div class="dl-box-title">Invoice Audit Summary — Word Document</div>
            <div class="dl-box-sub">Professional report ready to share with your finance team or management. No formatting needed — just download and send.</div>
            <div class="dl-features">
                <span class="dl-feature">Executive Summary</span>
                <span class="dl-feature">Payment Hold Alerts</span>
                <span class="dl-feature">Per-Invoice Breakdown</span>
                <span class="dl-feature">Dispute Actions</span>
                <span class="dl-feature">Vendor Risk Table</span>
                <span class="dl-feature">Pattern Alerts</span>
                <span class="dl-feature">Accuracy Scores</span>
            </div>
        </div>""",unsafe_allow_html=True)

        st.markdown("<br/>",unsafe_allow_html=True)
        _,col_btn,_ = st.columns([1,2,1])
        with col_btn:
            if st.button("Generate Report (.docx)",use_container_width=True):
                with st.spinner("Building your finance report..."):
                    try:
                        duplicates       = detect_duplicate_invoices(history)
                        price_deviations = detect_price_patterns(history)
                        vendor_patterns  = detect_vendor_patterns(history)
                        report_data = build_report_data(
                            batch_results   = valid if valid else [],
                            history_analytics = analytics,
                            patterns = {"duplicates":duplicates,"price_deviations":price_deviations,"vendor_patterns":vendor_patterns},
                            audit_period = datetime.now().strftime("%d %B %Y")
                        )
                        docx_bytes = generate_docx(report_data)
                        fname = f"Invoice_Audit_Report_{datetime.now().strftime('%Y%m%d_%H%M')}.docx"
                        st.download_button(
                            label="⬇ Download Report",
                            data=docx_bytes,
                            file_name=fname,
                            mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                            use_container_width=True
                        )
                        st.success(f"Report ready — {fname}")
                    except Exception as e:
                        st.error(f"Report generation failed: {e}")

# ── TAB 4: Rate Cards ─────────────────────────────────────────────────────────
with tab4:
    cl,cr = st.columns([1,1],gap="large")
    with cl:
        st.markdown('<div class="section-label">Add New Vendor Rate Card</div>',unsafe_allow_html=True)
        st.markdown("Upload any format — PDF contract, Excel sheet, scanned doc, CSV, or image. AI reads and registers it automatically.")
        rcf = st.file_uploader("Rate card",type=["pdf","png","jpg","jpeg","csv","xlsx","xls"],label_visibility="collapsed",key="rc_up")
        if rcf:
            st.markdown(f'<span style="font-size:0.82rem;color:#6b7280">{rcf.name} · {rcf.size/1024:.1f} KB</span>',unsafe_allow_html=True)
            if st.button("Extract Rates with AI",use_container_width=True):
                with st.spinner("Reading rate card..."):
                    try: st.session_state.extracted_rate_card=extract_rates_with_ai(rcf)
                    except Exception as e: st.error(f"Extraction failed: {e}")
        if st.session_state.extracted_rate_card:
            rc=st.session_state.extracted_rate_card
            st.markdown("<br/>",unsafe_allow_html=True)
            st.markdown('<div class="section-label">Extracted — Review Before Saving</div>',unsafe_allow_html=True)
            st.markdown(f'<div class="preview-card"><div class="preview-title">{rc.get("vendor_name","—")}</div><div class="preview-meta">GST: {rc.get("gst_rate","—")}% &nbsp;·&nbsp; {len(rc.get("items",[]))} item(s) &nbsp;·&nbsp; Aliases: {", ".join(rc.get("aliases",[]))}</div></div>',unsafe_allow_html=True)
            items=rc.get("items",[])
            if items:
                df_p=pd.DataFrame(items); df_p.columns=["Item / Service","Agreed Rate (₹)"]
                df_p["Agreed Rate (₹)"]=df_p["Agreed Rate (₹)"].apply(lambda x:f"₹{float(str(x).replace(',','').replace('₹','') or 0):,.0f}")
                st.dataframe(df_p,use_container_width=True,hide_index=True)
            c1,c2=st.columns(2)
            with c1:
                if st.button("Save to System",use_container_width=True):
                    try:
                        vn,_=save_extracted_rate_card(rc); st.success(f"**{vn}** registered.")
                        st.session_state.extracted_rate_card=None; st.rerun()
                    except Exception as e: st.error(f"Save failed: {e}")
            with c2:
                if st.button("Discard",use_container_width=True):
                    st.session_state.extracted_rate_card=None; st.rerun()
    with cr:
        st.markdown('<div class="section-label">Registered Vendors</div>',unsafe_allow_html=True)
        all_custom = get_custom_vendors()
        if all_custom:
            for vn in all_custom:
                df_v = vendor_to_dataframe(vn)
                with st.expander(vn):
                    if df_v is not None: st.dataframe(df_v, use_container_width=True, hide_index=True)
                    if st.button(f"Remove {vn}", key=f"del_{vn}"): delete_vendor(vn); st.rerun()
        else:
            st.markdown('<div style="font-size:0.85rem;color:#9ca3af;padding:0.5rem 0;">No vendors registered yet. Upload a rate card to get started.</div>', unsafe_allow_html=True)

# ── TAB 5: Audit History ──────────────────────────────────────────────────────
with tab5:
    history=load_history()
    if not history:
        st.markdown('<span style="font-size:0.85rem;color:#9ca3af">No audit history yet.</span>',unsafe_allow_html=True)
    else:
        ta=len(history); tb2=sum(h.get("total",0) for h in history)
        tr=sum(h.get("overcharge",0) for h in history); fh=sum(1 for h in history if h.get("overcharge",0)>0)
        ocp2=(tr/tb2*100) if tb2>0 else 0
        st.markdown('<div class="section-label">Overall Performance</div>',unsafe_allow_html=True)
        for col,lbl,val,cls in zip(st.columns(5),["Total Audited","Total Billed","Total Recoverable","Flagged","Overcharge Rate"],[str(ta),f"₹{tb2:,.0f}",f"₹{tr:,.0f}",str(fh),f"{ocp2:.1f}%"],["","","danger" if tr>0 else "success","warn" if fh>0 else "success","danger" if ocp2>3 else "warn" if ocp2>1 else "success"]):
            with col: st.markdown(f'<div class="metric-card"><div class="metric-card-accent {cls}"></div><div class="metric-label">{lbl}</div><div class="metric-value {cls}">{val}</div></div>',unsafe_allow_html=True)
        st.markdown("<hr/>",unsafe_allow_html=True)
        analytics=get_vendor_analytics(history)
        if analytics:
            st.markdown('<div class="section-label">Vendor Risk Analysis</div>',unsafe_allow_html=True)
            st.dataframe(pd.DataFrame(analytics),use_container_width=True,hide_index=True)
        issue_counts={}
        for h in history:
            for ft in h.get("flag_types",[]): issue_counts[ft]=issue_counts.get(ft,0)+1
        if issue_counts:
            st.markdown('<div class="section-label">Issue Frequency</div>',unsafe_allow_html=True)
            st.dataframe(pd.DataFrame([{"Issue Type":k,"Occurrences":v} for k,v in sorted(issue_counts.items(),key=lambda x:x[1],reverse=True)]),use_container_width=True,hide_index=True)
        st.markdown('<div class="section-label" style="margin-top:1.5rem">Full Audit Log</div>',unsafe_allow_html=True)
        hdf=pd.DataFrame(history); hdf=hdf[[c for c in ["audited_at","vendor","invoice_no","date","total","overcharge","issues","file"] if c in hdf.columns]]
        hdf.columns=["Audited At","Vendor","Invoice No.","Date","Total","Overcharge","Issues","File"]
        hdf["Total"]=hdf["Total"].apply(lambda x:f"₹{float(x):,.0f}" if x else "—")
        hdf["Overcharge"]=hdf["Overcharge"].apply(lambda x:f"₹{float(x):,.0f}" if x else "—")
        st.dataframe(hdf,use_container_width=True,hide_index=True)
        st.markdown("<br/>",unsafe_allow_html=True)
        if st.button("Clear All History"): clear_history(); st.rerun()

# ── TAB 6: Patterns ───────────────────────────────────────────────────────────
with tab6:
    history=load_history()
    if len(history)<2:
        st.markdown('<span style="font-size:0.85rem;color:#9ca3af">Audit at least 2 invoices to detect patterns.</span>',unsafe_allow_html=True)
    else:
        st.markdown('<div class="section-label">Duplicate Invoice Detection</div>',unsafe_allow_html=True)
        dups=detect_duplicate_invoices(history)
        if dups:
            for d in dups:
                cls="pattern-high" if d["severity"]=="HIGH" else "pattern-medium"
                st.markdown(f'<div class="pattern-card {cls}"><div class="pattern-title">{d["type"]} — {d["vendor"]}</div><div class="pattern-body">Invoice <strong>{d["invoice_no"]}</strong> for <strong>{d["amount"]}</strong> first seen <strong>{d["first_seen"]}</strong>, resubmitted <strong>{d["duplicate_on"]}</strong>. Do not pay twice.</div></div>',unsafe_allow_html=True)
        else:
            st.markdown('<div style="color:#059669;font-size:0.85rem;padding:0.4rem 0;">No duplicate invoices detected.</div>',unsafe_allow_html=True)
        st.markdown("<hr/>",unsafe_allow_html=True)
        st.markdown('<div class="section-label">Historical Price Deviation</div>',unsafe_allow_html=True)
        st.markdown('<span style="font-size:0.78rem;color:#9ca3af">Items where latest price deviates >10% from the historical average for that vendor.</span>',unsafe_allow_html=True)
        pps=detect_price_patterns(history)
        if pps:
            for p in pps:
                cls="pattern-high" if p["severity"]=="HIGH" else "pattern-medium"
                st.markdown(f'<div class="pattern-card {cls}"><div class="pattern-title">{p["vendor"]} — {p["item"]}</div><div class="pattern-body">Historical avg: <strong>{p["historical_avg"]}</strong> &nbsp;·&nbsp; Latest: <strong>{p["latest_price"]}</strong> &nbsp;·&nbsp; Change: <strong>{p["change_pct"]}</strong> &nbsp;·&nbsp; Based on {p["invoices_compared"]} invoice(s).</div></div>',unsafe_allow_html=True)
        else:
            st.markdown('<div style="font-size:0.85rem;color:#9ca3af;padding:0.4rem 0;">No significant price deviations detected yet.</div>',unsafe_allow_html=True)
        st.markdown("<hr/>",unsafe_allow_html=True)
        st.markdown('<div class="section-label">Recurring Overcharge Patterns</div>',unsafe_allow_html=True)
        vps=detect_vendor_patterns(history)
        if vps:
            for p in vps:
                st.markdown(f'<div class="pattern-card pattern-high"><div class="pattern-title">Chronic Overcharger: {p["vendor"]}</div><div class="pattern-body">Overcharged in <strong>{p["invoices_overcharged"]} of {p["invoices_audited"]}</strong> invoices ({p["overcharge_rate"]} rate). Total: <strong>{p["total_overcharge"]}</strong>. Most common issue: <strong>{p["top_issue"]}</strong>.<br/>Recommend: Contract renegotiation and mandatory pre-payment audit.</div></div>',unsafe_allow_html=True)
        else:
            st.markdown('<div style="font-size:0.85rem;color:#9ca3af;padding:0.4rem 0;">No recurring patterns detected yet.</div>',unsafe_allow_html=True)
        st.markdown("<hr/>",unsafe_allow_html=True)
        st.markdown('<div class="section-label">Price History by Vendor & Item</div>',unsafe_allow_html=True)
        vendor_items={}
        for h in history:
            v=h.get("vendor","Unknown")
            for item in h.get("line_items",[]):
                desc=item.get("description",""); price=item.get("unit_price",0)
                if not desc or not price: continue
                key=f"{v}||{desc}"
                if key not in vendor_items: vendor_items[key]=[]
                vendor_items[key].append(price)
        rows=[{"Vendor":v,"Item":i,"Invoices":len(p),"Min":f"₹{min(p):,.0f}","Max":f"₹{max(p):,.0f}","Avg":f"₹{sum(p)/len(p):,.0f}","Latest":f"₹{p[-1]:,.0f}","Trend":"↑ Rising" if p[-1]>p[-2] else "↓ Falling" if p[-1]<p[-2] else "→ Stable"} for key,p in vendor_items.items() if len(p)>=2 for v,i in [key.split("||",1)]]
        if rows: st.dataframe(pd.DataFrame(rows),use_container_width=True,hide_index=True)
        else: st.markdown('<span style="font-size:0.82rem;color:#9ca3af">Audit multiple invoices from the same vendor to see price history.</span>',unsafe_allow_html=True)