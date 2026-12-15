"""CostRequest Legal - matter expense and fee statement (sample).

Flow: 1 Matter -> 2 Expenses -> 3 Fees & time -> 4 Statement.
Every figure in the sample matter is illustrative. Rates in the sidebar are
placeholders: replace them with the firm's own rate card and the current
Advocates (Remuneration) Order figures.
"""
import base64
import hmac
import html
import os
import re
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st

import db

HERE = Path(__file__).parent
LOGO = HERE / "logo.png"
NAVY = "#1C2541"

st.set_page_config(page_title="CostRequest Legal", page_icon="⚖️", layout="wide")

st.markdown(
    f"""
    <style>
    h1, h2, h3 {{ color: {NAVY}; }}
    div[data-testid="stMetricValue"] {{ font-size: 1.5rem; }}
    </style>
    """,
    unsafe_allow_html=True,
)

# --------------------------------------------------------------------------
# Access passcode (optional) and database connection
# --------------------------------------------------------------------------
_pw = db.secret("app", "password")
if _pw and not st.session_state.get("authed"):
    if LOGO.exists():
        st.image(str(LOGO), width=220)
    st.title("CostRequest Legal")
    entered = st.text_input("Access passcode", type="password")
    if entered and hmac.compare_digest(entered.encode(), str(_pw).encode()):
        st.session_state.authed = True
        st.rerun()
    elif entered:
        st.error("Wrong passcode.")
    st.stop()


@st.cache_resource(show_spinner=False)
def get_store():
    url = db.secret("database", "url") or os.environ.get("COSTREQUEST_DB_URL")
    if not url:
        url = f"sqlite:///{HERE / 'costrequest_local.db'}"
    try:
        return db.Store(url), None
    except Exception:
        return None, "Could not connect to the database. Check the database URL in the app's secrets."


store, store_error = get_store()
HAS_PASSCODE = bool(_pw)
HAS_REMOTE_DB = bool(db.secret("database", "url") or os.environ.get("COSTREQUEST_DB_URL"))

MATTER_TYPES = ["Litigation", "Conveyancing", "Commercial advisory", "Arbitration"]

CATEGORIES = [
    "Travel (per km)",
    "Printing (per page)",
    "Research - Tier 1",
    "Research - Tier 2",
    "Research - Tier 3",
    "External specialist",
    "Calls",
    "Internet / data",
    "Space rental",
    "Fuel",
    "SGR / Flight",
    "Court / registry fee",
    "Other",
]
FEE_EARNERS = ["Partner", "Associate", "Paralegal"]
ACTIVITIES = [
    "Client consultation",
    "Drafting",
    "Research",
    "Negotiation",
    "Court attendance",
    "Filing and bundling",
    "Other",
]
BASES = [
    "Hourly time",
    "Scale fee (ARO)",
]


def money(x: float) -> str:
    return f"{x:,.2f}"


# --------------------------------------------------------------------------
# Sample data (illustrative only)
# --------------------------------------------------------------------------
def sample_expenses() -> pd.DataFrame:
    rows = [
        (date(2026, 11, 6), "Court / registry fee", "Judiciary e-filing assessment", 1, 35450, "JUD-sample-01", True),
        (date(2026, 11, 6), "Court / registry fee", "Registry search", 1, 500, "", True),
        (date(2026, 11, 9), "Printing (per page)", "Court bundles, 4 copies x 85 pages", 340, None, "", False),
        (date(2026, 11, 11), "Travel (per km)", "Registry and court runs, 3 return trips", 42, None, "", False),
        (date(2026, 11, 14), "Research - Tier 3", "Research + vendor database + external specialist input", 1, None, "", False),
        (date(2026, 11, 14), "External specialist", "Marine cargo surveyor, preliminary report", 1, 60000, "SP-sample-01", True),
        (date(2026, 11, 18), "SGR / Flight", "Nairobi to Mombasa return, port inspection", 1, 9000, "SGR-sample-01", True),
        (date(2026, 11, 18), "Space rental", "Mombasa arbitration boardroom, 2 visits x 3 hrs", 6, 2500, "RENT-sample-01", True),
        (date(2026, 11, 19), "Fuel", "Local transit, Mombasa (litres)", 18, 180, "FUEL-sample-01", True),
        (date(2026, 11, 25), "Calls", "Client strategy calls and virtual mention data bundle", 1, 2850, "", False),
    ]
    return pd.DataFrame(
        rows,
        columns=["Date", "Category", "Description", "Qty", "Rate override", "Receipt ref", "Disbursement"],
    )


def sample_time() -> pd.DataFrame:
    rows = [
        (date(2026, 11, 2), "Partner", "Client consultation", 1.5, "Instructions and fee discussion"),
        (date(2026, 11, 5), "Associate", "Drafting", 6.5, "Plaint and verifying affidavit"),
        (date(2026, 11, 7), "Associate", "Research", 4.0, "Authorities on liability"),
        (date(2026, 11, 12), "Partner", "Negotiation", 2.0, "Call with opposing advocate"),
        (date(2026, 11, 18), "Partner", "Court attendance", 3.0, "Mention and directions"),
        (date(2026, 11, 18), "Paralegal", "Filing and bundling", 4.0, "Bundles and filing"),
    ]
    return pd.DataFrame(rows, columns=["Date", "Fee earner", "Activity", "Hours", "Notes"])


def blank_expenses() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "Date": pd.Series(dtype="object"),
            "Category": pd.Series(dtype="object"),
            "Description": pd.Series(dtype="object"),
            "Qty": pd.Series(dtype="float"),
            "Rate override": pd.Series(dtype="float"),
            "Receipt ref": pd.Series(dtype="object"),
            "Disbursement": pd.Series(dtype="bool"),
        }
    )


def blank_time() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "Date": pd.Series(dtype="object"),
            "Fee earner": pd.Series(dtype="object"),
            "Activity": pd.Series(dtype="object"),
            "Hours": pd.Series(dtype="float"),
            "Notes": pd.Series(dtype="object"),
        }
    )


SAMPLE_MATTER = dict(
    m_client="Sample Logistics Ltd", m_pin="", m_ref="SL-2026-019",
    m_title="Commercial claim, High Court", m_type="Litigation", m_resp="",
    m_pstart=date(2026, 11, 1), m_pend=date(2026, 11, 30),
    m_basis="Hourly time", m_scale=0.0, m_retainer=200000.0,
)
BLANK_MATTER = dict(
    m_client="", m_pin="", m_ref="", m_title="", m_type="Litigation", m_resp="",
    m_pstart=date.today().replace(day=1), m_pend=date.today(),
    m_basis="Hourly time", m_scale=0.0, m_retainer=0.0,
)

if "exp_seed" not in st.session_state:
    st.session_state.exp_seed = sample_expenses()
    st.session_state.time_seed = sample_time()
    st.session_state.is_sample = True
    st.session_state.update(SAMPLE_MATTER)


def start_blank():
    st.session_state.exp_seed = blank_expenses()
    st.session_state.time_seed = blank_time()
    st.session_state.is_sample = False
    st.session_state.update(BLANK_MATTER)
    st.session_state.pop("last_invoice", None)
    st.session_state.pop("exp_editor", None)
    st.session_state.pop("time_editor", None)


def load_sample():
    st.session_state.exp_seed = sample_expenses()
    st.session_state.time_seed = sample_time()
    st.session_state.is_sample = True
    st.session_state.update(SAMPLE_MATTER)
    st.session_state.pop("last_invoice", None)
    st.session_state.pop("exp_editor", None)
    st.session_state.pop("time_editor", None)


def open_saved_matter():
    key = st.session_state.get("open_pick")
    if not key or store is None:
        return
    meta, e, t = store.load_matter(key[0], key[1])
    if meta is None:
        return
    st.session_state.exp_seed = e if len(e) else blank_expenses()
    st.session_state.time_seed = t if len(t) else blank_time()
    st.session_state.is_sample = False
    st.session_state.pop("exp_editor", None)
    st.session_state.pop("time_editor", None)
    st.session_state.pop("last_invoice", None)
    mt = meta.get("matter_type") or MATTER_TYPES[0]
    fb = meta.get("fee_basis") or BASES[0]
    st.session_state.update(
        m_client=meta["client"], m_pin=meta.get("client_pin") or "", m_ref=meta["matter"],
        m_title=meta.get("title") or "", m_type=mt if mt in MATTER_TYPES else MATTER_TYPES[0],
        m_resp=meta.get("responsible") or "",
        m_pstart=db._d(meta.get("period_start")) or date.today().replace(day=1),
        m_pend=db._d(meta.get("period_end")) or date.today(),
        m_basis=fb if fb in BASES else BASES[0],
        m_scale=float(meta.get("scale_fee") or 0.0), m_retainer=float(meta.get("retainer") or 0.0),
    )
    st.session_state.flash = f"Opened {meta['client']} / {meta['matter']} from the database."


def delete_saved_matter():
    key = st.session_state.get("open_pick")
    if not key or store is None:
        return
    store.delete_matter(key[0], key[1])
    st.session_state.pop("open_pick", None)
    st.session_state.flash = f"Deleted {key[0]} / {key[1]} from the database. Issued invoices are kept."


FIRM_DEFAULTS = {
    "f_name": "Twahir Advocates", "f_addr": "", "f_pin": "", "f_email": "", "f_phone": "",
    "f_bank": "", "f_prefix": "TA/2026/", "f_terms": 30,
}
if "f_loaded" not in st.session_state:
    _saved = {}
    if store is not None:
        try:
            _saved = store.get_settings()
        except Exception:
            _saved = {}
    for _k, _v in FIRM_DEFAULTS.items():
        _val = _saved.get(_k, _v)
        st.session_state[_k] = int(float(_val)) if _k == "f_terms" else _val
    st.session_state.f_loaded = True


def save_firm_details():
    if store is None:
        return
    store.set_settings({k: st.session_state.get(k, v) for k, v in FIRM_DEFAULTS.items()})
    st.session_state.flash = "Firm and invoice details saved."


# --------------------------------------------------------------------------
# Sidebar: firm and rate card
# --------------------------------------------------------------------------
with st.sidebar:
    if LOGO.exists():
        st.image(str(LOGO), width="stretch")
    firm = st.text_input("Firm name", key="f_name")
    with st.expander("Invoice details (address, KRA PIN, bank)"):
        st.text_area("Address", key="f_addr", height=80)
        st.text_input("Firm KRA PIN", key="f_pin")
        st.text_input("Email", key="f_email")
        st.text_input("Phone", key="f_phone")
        st.text_area("Bank / payment details", key="f_bank", height=80)
        st.text_input("Invoice number prefix", key="f_prefix")
        st.number_input("Payment terms (days)", min_value=0, step=1, key="f_terms")
        st.button("Save invoice details", on_click=save_firm_details, disabled=(store is None), width="stretch")

    st.subheader("Rate card")
    st.caption("Sample values. Replace with the firm's own rates.")
    km_rate = st.number_input("Travel, KES per km", min_value=0.0, value=35.0, step=1.0)
    page_rate = st.number_input("Printing, KES per page", min_value=0.0, value=10.0, step=1.0)
    t1 = st.number_input("Research Tier 1 (KES)", min_value=0.0, value=15000.0, step=500.0)
    t2 = st.number_input("Research Tier 2 (KES)", min_value=0.0, value=30000.0, step=500.0)
    t3 = st.number_input("Research Tier 3 (KES)", min_value=0.0, value=45000.0, step=500.0)

    st.subheader("Hourly rates (KES)")
    hr_partner = st.number_input("Partner", min_value=0.0, value=20000.0, step=500.0)
    hr_assoc = st.number_input("Associate", min_value=0.0, value=12000.0, step=500.0)
    hr_para = st.number_input("Paralegal", min_value=0.0, value=5000.0, step=500.0)

    st.subheader("Tax")
    vat_rate = st.number_input("VAT %", min_value=0.0, value=16.0, step=0.5)
    wht_rate = st.number_input("Withholding tax % (information only)", min_value=0.0, value=5.0, step=0.5)
    st.caption("Confirm VAT and withholding treatment with a tax advisor.")

    st.divider()
    st.button("Start a blank matter", on_click=start_blank, width="stretch")
    st.button("Reload sample matter", on_click=load_sample, width="stretch")

DEFAULT_RATES = {
    "Travel (per km)": km_rate,
    "Printing (per page)": page_rate,
    "Research - Tier 1": t1,
    "Research - Tier 2": t2,
    "Research - Tier 3": t3,
}
HOURLY = {"Partner": hr_partner, "Associate": hr_assoc, "Paralegal": hr_para}


# --------------------------------------------------------------------------
# Calculations
# --------------------------------------------------------------------------
def calc_expenses(df: pd.DataFrame) -> pd.DataFrame:
    d = df.copy()
    d = d[d["Category"].notna() & (d["Category"].astype(str).str.strip() != "")].copy()
    d["Qty"] = pd.to_numeric(d["Qty"], errors="coerce").fillna(0.0)
    override = pd.to_numeric(d["Rate override"], errors="coerce")
    default = d["Category"].map(DEFAULT_RATES).astype(float)
    d["Rate used"] = override.fillna(default)
    d["Amount"] = d["Qty"] * d["Rate used"].fillna(0.0)

    receipt = d["Receipt ref"].fillna("").astype(str).str.strip() != ""
    disb = d["Disbursement"].fillna(False).astype(bool)
    ratecard_only = override.isna() & d["Category"].isin(DEFAULT_RATES.keys())
    d["Bucket"] = np.where(disb & receipt & ~ratecard_only, "B", "A")

    flags = []
    for i in d.index:
        f = []
        if disb[i] and not receipt[i]:
            f.append("Marked as disbursement but no receipt: billed as fee recovery")
        elif disb[i] and ratecard_only[i]:
            f.append("Priced from the rate card, not a receipt: billed as fee recovery. Enter the receipt amount as the rate override to treat it as a disbursement")
        if pd.isna(d.at[i, "Rate used"]):
            f.append("No rate set for this category")
        if d.at[i, "Qty"] == 0:
            f.append("Zero quantity")
        flags.append("; ".join(f))
    d["Flag"] = flags
    return d


def calc_time(df: pd.DataFrame) -> pd.DataFrame:
    d = df.copy()
    d = d[d["Fee earner"].notna() & (d["Fee earner"].astype(str).str.strip() != "")].copy()
    d["Hours"] = pd.to_numeric(d["Hours"], errors="coerce").fillna(0.0)
    d["Rate"] = d["Fee earner"].map(HOURLY).astype(float)
    d["Amount"] = d["Hours"] * d["Rate"].fillna(0.0)
    return d



# --------------------------------------------------------------------------
# Upload parsing (all-clients view)
# --------------------------------------------------------------------------
EXP_REQUIRED = ["Client", "Matter", "Date", "Category", "Qty"]
EXP_OPTIONAL = ["Description", "Rate override", "Receipt ref", "Disbursement"]
TIME_REQUIRED = ["Client", "Matter", "Date", "Fee earner", "Hours"]
TIME_OPTIONAL = ["Activity", "Notes"]
TRUE_WORDS = {"true", "yes", "y", "1", "x", "t", "paid"}
EXP_COLS = ["Client", "Matter", "Date", "Category", "Description", "Qty", "Rate override", "Receipt ref", "Disbursement"]
TIME_COLS = ["Client", "Matter", "Date", "Fee earner", "Activity", "Hours", "Notes"]


def _norm_cols(df):
    df = df.copy()
    canon = {c.lower(): c for c in EXP_REQUIRED + EXP_OPTIONAL + TIME_REQUIRED + TIME_OPTIONAL}
    df.columns = [canon.get(str(c).strip().lower(), str(c).strip()) for c in df.columns]
    return df


def _clean_text(series):
    out = series.astype("object").where(series.notna(), "")
    return out.astype(str).str.strip().replace({"nan": "", "None": "", "NaT": ""})


def _parse_dates(series):
    """Year-first text (2026-11-03) is read as is. Other text is read day-first (03/11/2026 = 3 Nov)."""
    def one(v):
        if v is None or (isinstance(v, float) and np.isnan(v)):
            return pd.NaT
        if isinstance(v, (pd.Timestamp, date)):
            return pd.Timestamp(v)
        t = str(v).strip()
        if re.match(r"^\d{4}-\d{1,2}-\d{1,2}", t):
            return pd.to_datetime(t, errors="coerce")
        return pd.to_datetime(t, errors="coerce", dayfirst=True)
    return pd.to_datetime(pd.Series([one(v) for v in series], index=series.index), errors="coerce")


def parse_uploads(items):
    """items: list of (source label, raw DataFrame). Returns (expenses, time, issues)."""
    exp_parts, time_parts, issues = [], [], []

    def issue(src, row, action, problem):
        issues.append({"Source": src, "Row": row, "Action": action, "Problem": problem})

    cat_map = {c.lower(): c for c in CATEGORIES}
    earner_map = {e.lower(): e for e in FEE_EARNERS}
    act_map = {a.lower(): a for a in ACTIVITIES}

    for label, raw in items:
        df = _norm_cols(raw)
        cols = set(df.columns)
        if {"Fee earner", "Hours"} <= cols:
            kind, req, opt = "time", TIME_REQUIRED, TIME_OPTIONAL
        elif {"Category", "Qty"} <= cols:
            kind, req, opt = "exp", EXP_REQUIRED, EXP_OPTIONAL
        else:
            issue(label, "", "File skipped", "Not recognised. Expenses need Category and Qty columns. Time needs Fee earner and Hours columns.")
            continue
        missing = [c for c in req if c not in cols]
        if missing:
            issue(label, "", "File skipped", "Missing required column(s): " + ", ".join(missing))
            continue
        for c in opt:
            if c not in df.columns:
                df[c] = np.nan
        df = df[req + opt].copy()
        df["Row"] = df.index + 2  # spreadsheet row number, header is row 1
        df = df.dropna(how="all", subset=req + opt).copy()

        df["Client"] = _clean_text(df["Client"])
        df["Matter"] = _clean_text(df["Matter"])
        blank = (df["Client"] == "") | (df["Matter"] == "")
        for r in df.loc[blank, "Row"]:
            issue(label, int(r), "Row excluded", "Client or Matter is blank")
        df = df[~blank].copy()

        parsed = _parse_dates(df["Date"])
        for r in df.loc[parsed.isna(), "Row"]:
            issue(label, int(r), "Kept", "Date is missing or not a valid date")
        df["Date"] = parsed.dt.date.where(parsed.notna(), None)

        qty_col = "Qty" if kind == "exp" else "Hours"
        num = pd.to_numeric(df[qty_col], errors="coerce")
        bad = num.isna() | (num < 0)
        for r in df.loc[bad, "Row"]:
            issue(label, int(r), "Row excluded", f"{qty_col} is missing, not a number or negative")
        df[qty_col] = num
        df = df[~bad].copy()

        if kind == "exp":
            df["Category"] = _clean_text(df["Category"])
            known = df["Category"].str.lower().isin(cat_map)
            for r, v in zip(df.loc[~known, "Row"], df.loc[~known, "Category"]):
                issue(label, int(r), "Kept", f"Unknown category '{v}'. Priced only if a rate override is given.")
            df["Category"] = df["Category"].map(lambda v: cat_map.get(v.lower(), v))
            ro = pd.to_numeric(df["Rate override"], errors="coerce")
            badro = df["Rate override"].notna() & ro.isna()
            for r in df.loc[badro, "Row"]:
                issue(label, int(r), "Kept", "Rate override is not a number and was ignored")
            df["Rate override"] = ro
            df["Description"] = _clean_text(df["Description"])
            df["Receipt ref"] = _clean_text(df["Receipt ref"])
            df["Disbursement"] = _clean_text(df["Disbursement"]).str.lower().isin(TRUE_WORDS)
            exp_parts.append(df[EXP_COLS + ["Row"]].assign(Source=label))
        else:
            df["Fee earner"] = _clean_text(df["Fee earner"])
            known = df["Fee earner"].str.lower().isin(earner_map)
            for r, v in zip(df.loc[~known, "Row"], df.loc[~known, "Fee earner"]):
                issue(label, int(r), "Kept", f"Unknown fee earner '{v}'. It has no hourly rate, so it is priced at 0.")
            df["Fee earner"] = df["Fee earner"].map(lambda v: earner_map.get(v.lower(), v))
            df["Activity"] = _clean_text(df["Activity"]).map(lambda v: act_map.get(v.lower(), v))
            df["Notes"] = _clean_text(df["Notes"])
            time_parts.append(df[TIME_COLS + ["Row"]].assign(Source=label))

    exp = pd.concat(exp_parts, ignore_index=True) if exp_parts else pd.DataFrame(columns=EXP_COLS + ["Row", "Source"])
    tim = pd.concat(time_parts, ignore_index=True) if time_parts else pd.DataFrame(columns=TIME_COLS + ["Row", "Source"])
    for name, frame in (("expense", exp), ("time", tim)):
        if len(frame):
            dup = int(frame.drop(columns=["Row", "Source"]).duplicated().sum())
            if dup:
                issue("All files", "", "Kept", f"{dup} {name} row(s) are exact duplicates of another row. Check the same file was not uploaded twice.")
    return exp, tim, pd.DataFrame(issues, columns=["Source", "Row", "Action", "Problem"])


def read_upload(f):
    """Read one uploaded CSV or Excel file into a list of (label, DataFrame)."""
    f.seek(0)
    name = f.name
    if name.lower().endswith((".xlsx", ".xls")):
        sheets = pd.read_excel(f, sheet_name=None)
        return [(f"{name} / {sheet}", frame) for sheet, frame in sheets.items()]
    return [(name, pd.read_csv(f))]


def demo_portfolio():
    def tag(df, client, matter):
        df = df.copy()
        df.insert(0, "Client", client)
        df.insert(1, "Matter", matter)
        return df

    d = date
    e_cols = ["Date", "Category", "Description", "Qty", "Rate override", "Receipt ref", "Disbursement"]
    t_cols = ["Date", "Fee earner", "Activity", "Hours", "Notes"]
    e1 = tag(sample_expenses(), "Sample Logistics Ltd", "SL-2026-019")
    t1 = tag(sample_time(), "Sample Logistics Ltd", "SL-2026-019")
    e2 = tag(pd.DataFrame([
        (d(2026, 11, 10), "Travel (per km)", "Court runs", 28, None, "", False),
        (d(2026, 11, 12), "Court / registry fee", "Filing fee", 1, 12000, "JUD-sample-02", True),
        (d(2026, 11, 20), "Printing (per page)", "Pleadings", 120, None, "", False),
    ], columns=e_cols), "Sample Logistics Ltd", "SL-2026-021")
    t2 = tag(pd.DataFrame([
        (d(2026, 11, 10), "Associate", "Drafting", 3.0, ""),
        (d(2026, 11, 12), "Partner", "Court attendance", 2.0, ""),
    ], columns=t_cols), "Sample Logistics Ltd", "SL-2026-021")
    e3 = tag(pd.DataFrame([
        (d(2026, 11, 5), "Court / registry fee", "Land registry search", 1, 1000, "REG-sample-01", True),
        (d(2026, 11, 8), "Travel (per km)", "Site visit and registry", 64, None, "", False),
        (d(2026, 11, 9), "External specialist", "Valuer report", 1, 45000, "SP-sample-02", True),
        (d(2026, 11, 15), "Calls", "Client and registry calls", 1, 1200, "", False),
    ], columns=e_cols), "Sample Farms Ltd", "SF-2026-004")
    t3 = tag(pd.DataFrame([
        (d(2026, 11, 4), "Partner", "Client consultation", 1.0, ""),
        (d(2026, 11, 8), "Associate", "Drafting", 5.0, ""),
        (d(2026, 11, 9), "Associate", "Research", 3.0, ""),
        (d(2026, 11, 15), "Paralegal", "Filing and bundling", 2.5, ""),
    ], columns=t_cols), "Sample Farms Ltd", "SF-2026-004")
    e4 = tag(pd.DataFrame([
        (d(2026, 11, 3), "SGR / Flight", "Mombasa hearing", 1, 9000, "SGR-sample-02", True),
        (d(2026, 11, 3), "Space rental", "Hearing room, hours", 4, 2500, "RENT-sample-02", True),
        (d(2026, 11, 5), "Research - Tier 2", "Research and database", 1, None, "", False),
        (d(2026, 11, 6), "Internet / data", "Virtual hearing data", 1, 900, "", False),
    ], columns=e_cols), "Sample Traders Ltd", "ST-2026-011")
    t4 = tag(pd.DataFrame([
        (d(2026, 11, 3), "Partner", "Court attendance", 4.0, ""),
        (d(2026, 11, 5), "Associate", "Research", 6.0, ""),
        (d(2026, 11, 6), "Partner", "Negotiation", 1.5, ""),
    ], columns=t_cols), "Sample Traders Ltd", "ST-2026-011")
    exp = pd.concat([e1, e2, e3, e4], ignore_index=True)
    tim = pd.concat([t1, t2, t3, t4], ignore_index=True)
    cfg = pd.DataFrame(
        [
            ("Sample Logistics Ltd", "SL-2026-019", "Hourly time", 0.0, 200000.0),
            ("Sample Logistics Ltd", "SL-2026-021", "Hourly time", 0.0, 50000.0),
            ("Sample Farms Ltd", "SF-2026-004", "Hourly time", 0.0, 20000.0),
            ("Sample Traders Ltd", "ST-2026-011", "Scale fee (ARO)", 150000.0, 100000.0),
        ],
        columns=["Client", "Matter", "Fee basis", "Scale fee", "Retainer"],
    )
    return exp, tim, cfg


def matter_totals(exp, tm, basis, scale_fee, retainer):
    hours = float(tm["Hours"].sum()) if len(tm) else 0.0
    time_value = float(tm["Amount"].sum()) if len(tm) else 0.0
    fees = time_value if basis == "Hourly time" else float(scale_fee)
    exp_a = float(exp.loc[exp["Bucket"] == "A", "Amount"].sum()) if len(exp) else 0.0
    exp_b = float(exp.loc[exp["Bucket"] == "B", "Amount"].sum()) if len(exp) else 0.0
    bucket_a = fees + exp_a
    vat = bucket_a * vat_rate / 100.0
    gross = bucket_a + vat + exp_b
    return {
        "hours": hours,
        "time_value": time_value,
        "fees": fees,
        "exp_a": exp_a,
        "exp_b": exp_b,
        "bucket_a": bucket_a,
        "vat": vat,
        "gross": gross,
        "balance": gross - float(retainer),
        "wht": bucket_a * wht_rate / 100.0,
    }


# --------------------------------------------------------------------------
# Header
# --------------------------------------------------------------------------
st.title("CostRequest Legal")
st.caption(f"Matter expense and fee statement for {firm}")
if st.session_state.get("is_sample"):
    st.info("You are looking at an illustrative sample matter. Every name, amount and receipt reference is made up.")

tab_matter, tab_exp, tab_time, tab_stmt, tab_port = st.tabs(
    ["Matter", "Expenses", "Fees and time", "Statement", "All clients"]
)

# --------------------------------------------------------------------------
# Tab 1: matter
# --------------------------------------------------------------------------
with tab_matter:
    if st.session_state.get("flash"):
        st.success(st.session_state.pop("flash"))

    st.subheader("Saved matters")
    if store is None:
        st.error(store_error)
    else:
        if store.is_local:
            st.warning(
                "The database is a temporary local file. On Streamlit Cloud it is erased whenever the app restarts. "
                "Connect a private database (see README) before saving real matters."
            )
        elif not HAS_PASSCODE:
            st.warning("A database is connected but no access passcode is set. Anyone with the link could open saved matters.")
        saved_keys = [(r.client, r.matter) for r in store.matters_df().itertuples()]
        if saved_keys:
            st.selectbox(
                "Open a saved matter", saved_keys, index=None, key="open_pick",
                format_func=lambda k: f"{k[0]} / {k[1]}", placeholder="Choose a saved matter",
            )
            o1, o2, o3 = st.columns([1, 1, 2])
            o1.button("Open", on_click=open_saved_matter, disabled=not st.session_state.get("open_pick"), width="stretch")
            confirm_del = o3.checkbox("Confirm delete", key="confirm_del")
            o2.button("Delete", on_click=delete_saved_matter,
                      disabled=not (st.session_state.get("open_pick") and confirm_del), width="stretch")
        else:
            st.caption("Nothing saved yet. Fill in a matter and use the Save button on the Statement tab.")

    st.subheader("Matter details")
    c1, c2 = st.columns(2)
    with c1:
        client = st.text_input("Client", key="m_client")
        client_pin = st.text_input("Client KRA PIN", key="m_pin")
        matter_ref = st.text_input("Matter reference", key="m_ref")
        matter_title = st.text_input("Matter title", key="m_title")
    with c2:
        matter_type = st.selectbox("Matter type", MATTER_TYPES, key="m_type")
        responsible = st.text_input("Responsible advocate", key="m_resp")
        p1, p2 = st.columns(2)
        period_start = p1.date_input("Period from", key="m_pstart")
        period_end = p2.date_input("Period to", key="m_pend")
        if period_end < period_start:
            st.error("Period to is before Period from. Correct the dates.")

    st.subheader("Fee basis and retainer")
    basis = st.radio(
        "How are professional fees charged on this matter?",
        BASES,
        horizontal=True,
        key="m_basis",
        help="Pick one. Charging a scale fee and hourly time for the same work is double billing.",
    )
    b1, b2 = st.columns(2)
    scale_fee = b1.number_input(
        "Scale fee from the Advocates (Remuneration) Order (KES)",
        min_value=0.0,
        step=1000.0,
        disabled=(basis != "Scale fee (ARO)"),
        key="m_scale",
        help="Enter the figure from the current Order for this matter type.",
    )
    retainer = b2.number_input("Retainer / deposit received (KES)", min_value=0.0, step=5000.0, key="m_retainer")
    if basis == "Scale fee (ARO)":
        st.caption("Time is still logged on the next tabs, but only to measure what the matter earned per hour.")

# --------------------------------------------------------------------------
# Tab 2: expenses
# --------------------------------------------------------------------------
with tab_exp:
    st.subheader("Expenses")
    st.caption(
        "Add one line per cost as it happens. Leave Rate override blank to use the rate card. "
        "Tick Disbursement only for costs paid at cost for the client with a receipt reference."
    )
    exp_df = st.data_editor(
        st.session_state.exp_seed,
        key="exp_editor",
        num_rows="dynamic",
        width="stretch",
        column_config={
            "Date": st.column_config.DateColumn("Date", format="DD MMM YYYY"),
            "Category": st.column_config.SelectboxColumn("Category", options=CATEGORIES, required=True),
            "Description": st.column_config.TextColumn("Description", width="large"),
            "Qty": st.column_config.NumberColumn("Qty", min_value=0.0, help="km, pages, litres, hours or units"),
            "Rate override": st.column_config.NumberColumn(
                "Rate override (KES)", min_value=0.0, help="Leave blank to use the rate card"
            ),
            "Receipt ref": st.column_config.TextColumn("Receipt ref"),
            "Disbursement": st.column_config.CheckboxColumn("Disbursement", default=False),
        },
    )
    exp = calc_expenses(exp_df)
    if len(exp):
        st.markdown("**Priced lines**")
        view = exp[["Date", "Category", "Description", "Qty", "Rate used", "Amount", "Bucket", "Flag"]].copy()
        st.dataframe(
            view,
            width="stretch",
            hide_index=True,
            column_config={
                "Qty": st.column_config.NumberColumn(format="%.2f"),
                "Rate used": st.column_config.NumberColumn("Rate used (KES)", format="%.2f"),
                "Amount": st.column_config.NumberColumn("Amount (KES)", format="%.2f"),
                "Date": st.column_config.DateColumn(format="DD MMM YYYY"),
            },
        )
        st.caption("Bucket A is taxable firm income and recoveries. Bucket B is client disbursement at cost.")

# --------------------------------------------------------------------------
# Tab 3: fees and time
# --------------------------------------------------------------------------
with tab_time:
    st.subheader("Fees and time")
    st.caption("Log advocacy time by fee earner. Hourly rates come from the sidebar.")
    time_df = st.data_editor(
        st.session_state.time_seed,
        key="time_editor",
        num_rows="dynamic",
        width="stretch",
        column_config={
            "Date": st.column_config.DateColumn("Date", format="DD MMM YYYY"),
            "Fee earner": st.column_config.SelectboxColumn("Fee earner", options=FEE_EARNERS, required=True),
            "Activity": st.column_config.SelectboxColumn("Activity", options=ACTIVITIES),
            "Hours": st.column_config.NumberColumn("Hours", min_value=0.0, step=0.25),
            "Notes": st.column_config.TextColumn("Notes", width="large"),
        },
    )
    tm = calc_time(time_df)
    if len(tm):
        by_earner = (
            tm.groupby("Fee earner", as_index=False)
            .agg(Hours=("Hours", "sum"), Rate=("Rate", "first"), Amount=("Amount", "sum"))
            .sort_values("Amount", ascending=False)
        )
        st.markdown("**Time by fee earner**")
        st.dataframe(
            by_earner,
            width="stretch",
            hide_index=True,
            column_config={
                "Hours": st.column_config.NumberColumn(format="%.2f"),
                "Rate": st.column_config.NumberColumn("Rate (KES/hr)", format="%.2f"),
                "Amount": st.column_config.NumberColumn("Amount (KES)", format="%.2f"),
            },
        )

# --------------------------------------------------------------------------
# Totals
# --------------------------------------------------------------------------
_T = matter_totals(exp, tm, basis, scale_fee, retainer)
hours_total, time_value, fees = _T["hours"], _T["time_value"], _T["fees"]
exp_a, exp_b, bucket_a = _T["exp_a"], _T["exp_b"], _T["bucket_a"]
vat, gross, balance, wht = _T["vat"], _T["gross"], _T["balance"], _T["wht"]

exceptions = []
if len(exp):
    for _, r in exp[exp["Flag"] != ""].iterrows():
        exceptions.append(f"{r['Category']} - {r['Description']}: {r['Flag']}")
if len(tm) and (tm["Hours"] == 0).any():
    exceptions.append("Time entries with zero hours")
if period_end < period_start:
    exceptions.append("Statement period ends before it starts")
if basis == "Scale fee (ARO)" and scale_fee == 0:
    exceptions.append("Scale fee basis selected but no scale fee entered")
if basis == "Hourly time" and hours_total == 0:
    exceptions.append("Hourly basis selected but no time logged")
if exp_b > retainer:
    exceptions.append(
        f"Client disbursements (KES {money(exp_b)}) exceed the retainer held (KES {money(retainer)})"
    )

# --------------------------------------------------------------------------
# Tab 4: statement
# --------------------------------------------------------------------------
def build_html(ctx) -> str:
    firm, client, client_pin = ctx["firm"], ctx["client"], ctx["client_pin"]
    matter_ref, matter_title, matter_type = ctx["matter_ref"], ctx["matter_title"], ctx["matter_type"]
    period_start, period_end = ctx["period_start"], ctx["period_end"]
    basis, scale_fee, tm, exp = ctx["basis"], ctx["scale_fee"], ctx["tm"], ctx["exp"]
    bucket_a, vat, exp_b, gross = ctx["bucket_a"], ctx["vat"], ctx["exp_b"], ctx["gross"]
    retainer, balance, wht = ctx["retainer"], ctx["balance"], ctx["wht"]
    logo_tag = ""
    if LOGO.exists():
        b64 = base64.b64encode(LOGO.read_bytes()).decode()
        logo_tag = f'<img src="data:image/png;base64,{b64}" style="height:90px">'

    def esc(x):
        return html.escape(str(x))

    def rows(frame, cols):
        out = ""
        for _, r in frame.iterrows():
            tds = ""
            for c in cols:
                v = r[c]
                if isinstance(v, (float, np.floating)) and np.isnan(v):
                    tds += "<td></td>"
                elif isinstance(v, (int, float, np.floating)) and c in ("Amount", "Rate used", "Rate"):
                    tds += f'<td style="text-align:right">{money(float(v))}</td>'
                elif isinstance(v, (int, float, np.floating)):
                    tds += f'<td style="text-align:right">{float(v):,.2f}</td>'
                else:
                    tds += f"<td>{esc(v)}</td>"
            out += f"<tr>{tds}</tr>"
        return out

    fee_rows = ""
    if basis == "Hourly time" and len(tm):
        g = tm.groupby("Fee earner", as_index=False).agg(
            Hours=("Hours", "sum"), Rate=("Rate", "first"), Amount=("Amount", "sum")
        )
        fee_rows = rows(g.assign(Item="Professional time"), ["Item", "Fee earner", "Hours", "Rate", "Amount"])
    elif basis == "Scale fee (ARO)":
        fee_rows = f'<tr><td>Scale fee (ARO)</td><td></td><td></td><td></td><td style="text-align:right">{money(scale_fee)}</td></tr>'

    a_rows = ""
    b_rows = ""
    if len(exp):
        a_rows = rows(exp[exp["Bucket"] == "A"], ["Category", "Description", "Qty", "Rate used", "Amount"])
        b_rows = rows(exp[exp["Bucket"] == "B"], ["Category", "Description", "Receipt ref", "Amount"])

    matter_extra = (", " + esc(matter_title) if matter_title else "") + (" (" + esc(matter_type) + ")" if matter_type else "")
    period_txt = f"{period_start:%d %b %Y} to {period_end:%d %b %Y}" if period_start and period_end else ""
    return f"""<!doctype html><html><head><meta charset="utf-8"><title>Matter statement {esc(matter_ref)}</title>
<style>
body{{font-family:Georgia,serif;color:{NAVY};max-width:900px;margin:30px auto;padding:0 16px}}
table{{border-collapse:collapse;width:100%;margin:8px 0 18px}}
th{{background:{NAVY};color:#fff;text-align:left;padding:6px;font-weight:normal}}
td{{border-bottom:1px solid #d9deea;padding:6px;font-size:14px}}
h2,h3{{margin-bottom:4px}}
.tot td{{font-weight:bold}}
</style></head><body>
<div style="display:flex;justify-content:space-between;align-items:center">{logo_tag}
<div style="text-align:right"><h2>{esc(firm)}</h2>Matter expense and fee statement</div></div>
<hr>
<p><b>Client:</b> {esc(client)} {('(KRA PIN ' + esc(client_pin) + ')') if client_pin else ''}<br>
<b>Matter:</b> {esc(matter_ref)}{matter_extra}<br>
<b>Period:</b> {period_txt}</p>

<h3>Part A: professional fees and firm recoveries (VAT applies)</h3>
<table><tr><th>Item</th><th>Detail</th><th>Qty / hrs</th><th>Rate</th><th>Amount (KES)</th></tr>
{fee_rows}
{a_rows}
<tr class="tot"><td colspan="4">Part A subtotal</td><td style="text-align:right">{money(bucket_a)}</td></tr></table>

<h3>Part B: client disbursements at cost (receipts attached)</h3>
<table><tr><th>Category</th><th>Description</th><th>Receipt ref</th><th>Amount (KES)</th></tr>
{b_rows}
<tr class="tot"><td colspan="3">Part B subtotal</td><td style="text-align:right">{money(exp_b)}</td></tr></table>

<h3>Settlement</h3>
<table>
<tr><td>Part A</td><td style="text-align:right">{money(bucket_a)}</td></tr>
<tr><td>VAT at {vat_rate:g}% on Part A</td><td style="text-align:right">{money(vat)}</td></tr>
<tr><td>Part B at cost</td><td style="text-align:right">{money(exp_b)}</td></tr>
<tr class="tot"><td>Gross invoice</td><td style="text-align:right">{money(gross)}</td></tr>
<tr><td>Less retainer received</td><td style="text-align:right">({money(retainer)})</td></tr>
<tr class="tot"><td>{'Balance due' if balance >= 0 else 'Credit to client (retainer exceeds invoice)'}</td><td style="text-align:right">{money(abs(balance))}</td></tr>
</table>
<p style="font-size:13px">Withholding tax at {wht_rate:g}% on Part A, if the client is a withholding agent: KES {money(wht)}.
Tax treatment to be confirmed with the firm's tax advisor.</p>
</body></html>"""


def build_invoice_html(ctx, info, inv_no, issue_dt, due_dt) -> str:
    """A printable fee note. Frozen copy is stored in the database when issued."""
    esc = html.escape
    client, client_pin = ctx["client"], ctx["client_pin"]
    matter_ref, matter_title, matter_type = ctx["matter_ref"], ctx["matter_title"], ctx["matter_type"]
    basis, scale_fee, tm, exp = ctx["basis"], ctx["scale_fee"], ctx["tm"], ctx["exp"]
    bucket_a, vat, exp_b, gross = ctx["bucket_a"], ctx["vat"], ctx["exp_b"], ctx["gross"]
    retainer, balance = ctx["retainer"], ctx["balance"]
    period_start, period_end = ctx["period_start"], ctx["period_end"]

    logo_tag = ""
    if LOGO.exists():
        b64 = base64.b64encode(LOGO.read_bytes()).decode()
        logo_tag = f'<img src="data:image/png;base64,{b64}" style="height:80px">'

    def tr(desc, qty="", rate="", amt=""):
        return (f"<tr><td>{esc(str(desc))}</td><td class='n'>{esc(str(qty))}</td>"
                f"<td class='n'>{esc(str(rate))}</td><td class='n'>{esc(str(amt))}</td></tr>")

    def num(x):
        return "" if x is None or (isinstance(x, float) and np.isnan(x)) else f"{float(x):,.2f}"

    def q(x):
        return "" if x is None or (isinstance(x, float) and np.isnan(x)) else f"{float(x):,.2f}".rstrip("0").rstrip(".")

    a_lines = ""
    if basis == "Hourly time" and len(tm):
        g = tm.groupby("Fee earner", as_index=False).agg(Hours=("Hours", "sum"), Rate=("Rate", "first"), Amount=("Amount", "sum"))
        for _, r in g.iterrows():
            a_lines += tr(f"Professional time: {r['Fee earner']}", q(r["Hours"]) + " hrs", num(r["Rate"]), num(r["Amount"]))
    elif basis == "Scale fee (ARO)":
        a_lines += tr("Professional fees (scale fee)", "", "", num(scale_fee))
    if len(exp):
        for _, r in exp[exp["Bucket"] == "A"].iterrows():
            d = f"{r['Category']}" + (f": {r['Description']}" if r["Description"] else "")
            a_lines += tr(d, q(r["Qty"]), num(r["Rate used"]), num(r["Amount"]))
    b_lines = ""
    if len(exp):
        for _, r in exp[exp["Bucket"] == "B"].iterrows():
            d = f"{r['Category']}" + (f": {r['Description']}" if r["Description"] else "")
            b_lines += tr(f"{d} (receipt {r['Receipt ref']})", q(r["Qty"]), num(r["Rate used"]), num(r["Amount"]))

    addr = esc(info.get("addr", "")).replace("\n", "<br>")
    bank = esc(info.get("bank", "")).replace("\n", "<br>")
    contact = " | ".join(x for x in [esc(info.get("email", "")), esc(info.get("phone", ""))] if x)
    firm_pin = f"KRA PIN: {esc(info['pin'])}" if info.get("pin") else ""
    matter_line = esc(matter_ref) + (", " + esc(matter_title) if matter_title else "") + (" (" + esc(matter_type) + ")" if matter_type else "")
    period_txt = f"{period_start:%d %b %Y} to {period_end:%d %b %Y}" if period_start and period_end else ""
    bal_label = "BALANCE DUE" if balance >= 0 else "CREDIT TO CLIENT"
    due_txt = f"{due_dt:%d %b %Y}" if due_dt else ""
    pay_block = f"<h3>Payment details</h3><p>{bank}</p>" if bank else ""

    return f"""<!doctype html><html><head><meta charset="utf-8"><title>Fee note {esc(inv_no)}</title>
<style>
body{{font-family:Georgia,serif;color:{NAVY};max-width:820px;margin:20px auto;padding:0 14px;font-size:14px}}
table{{border-collapse:collapse;width:100%;margin:6px 0 14px}}
th{{background:{NAVY};color:#fff;text-align:left;padding:6px;font-weight:normal}}
td{{border-bottom:1px solid #d9deea;padding:6px;vertical-align:top}}
.n{{text-align:right;white-space:nowrap}}
h1{{margin:0;font-size:26px;letter-spacing:2px}} h3{{margin:14px 0 4px}}
.head{{display:flex;justify-content:space-between;align-items:flex-start;gap:16px}}
.tot td{{font-weight:bold}} .big td{{font-size:16px;font-weight:bold;border-top:2px solid {NAVY}}}
.btn{{background:{NAVY};color:#fff;border:0;padding:9px 18px;font-size:14px;border-radius:6px;cursor:pointer;margin-bottom:10px}}
.small{{font-size:12px;color:#44506b}}
tr{{page-break-inside:avoid}} h3{{page-break-after:avoid}}
@media print{{.noprint{{display:none}} body{{margin:0}}}}
</style></head><body>
<button class="btn noprint" onclick="window.print()">Print / Save as PDF</button>
<div class="head"><div>{logo_tag}<br><b>{esc(info.get('name',''))}</b><br>{addr}<br>{contact}<br>{firm_pin}</div>
<div style="text-align:right"><h1>FEE NOTE</h1>
<b>No:</b> {esc(inv_no)}<br><b>Date:</b> {issue_dt:%d %b %Y}<br><b>Due:</b> {due_txt}</div></div>
<hr>
<p><b>Bill to:</b> {esc(client)}{(' (KRA PIN ' + esc(client_pin) + ')') if client_pin else ''}<br>
<b>Matter:</b> {matter_line}<br>{('<b>Period:</b> ' + period_txt) if period_txt else ''}</p>

<h3>Professional fees and charges (VAT applies)</h3>
<table><tr><th>Description</th><th class="n">Qty</th><th class="n">Rate (KES)</th><th class="n">Amount (KES)</th></tr>
{a_lines}
<tr class="tot"><td colspan="3">Subtotal</td><td class="n">{bucket_a:,.2f}</td></tr>
<tr><td colspan="3">VAT at {vat_rate:g}%</td><td class="n">{vat:,.2f}</td></tr></table>

<h3>Disbursements paid on your behalf, at cost</h3>
<table><tr><th>Description</th><th class="n">Qty</th><th class="n">Rate (KES)</th><th class="n">Amount (KES)</th></tr>
{b_lines if b_lines else "<tr><td colspan='4'>None</td></tr>"}
<tr class="tot"><td colspan="3">Subtotal</td><td class="n">{exp_b:,.2f}</td></tr></table>

<table>
<tr class="tot"><td>Total</td><td class="n">KES {gross:,.2f}</td></tr>
<tr><td>Less retainer received</td><td class="n">({retainer:,.2f})</td></tr>
<tr class="big"><td>{bal_label}</td><td class="n">KES {abs(balance):,.2f}</td></tr></table>
{pay_block}
<p class="small">Disbursements are charged at cost and supported by receipts, which are available on request.
Withholding tax, where the client is a withholding agent, is dealt with on payment.
This fee note is generated from the firm's matter records. Whether a KRA eTIMS tax invoice must also be issued for these fees is for the firm and its tax advisor to confirm.</p>
</body></html>"""


single_ctx = dict(
    firm=firm, client=client, client_pin=client_pin, matter_ref=matter_ref,
    matter_title=matter_title, matter_type=matter_type,
    period_start=period_start, period_end=period_end, basis=basis,
    scale_fee=scale_fee, tm=tm, exp=exp, bucket_a=bucket_a, vat=vat,
    exp_b=exp_b, gross=gross, retainer=retainer, balance=balance, wht=wht,
)

with tab_stmt:
    st.subheader("Review and statement")

    if exceptions:
        st.warning("Items to clear before billing")
        for e in exceptions:
            st.write(f"- {e}")
    else:
        st.success("No exceptions. Ready for partner approval.")

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Professional fees (KES)", money(fees))
    m2.metric("Part A with VAT (KES)", money(bucket_a + vat))
    m3.metric("Part B disbursements (KES)", money(exp_b))
    m4.metric(
        "Balance due (KES)" if balance >= 0 else "Credit to client (KES)",
        money(abs(balance)),
    )

    st.markdown("**Settlement**")
    settle = pd.DataFrame(
        [
            ("Professional fees", fees),
            ("Firm recoveries (Bucket A expenses)", exp_a),
            ("Part A subtotal", bucket_a),
            (f"VAT at {vat_rate:g}% on Part A", vat),
            ("Part B client disbursements at cost", exp_b),
            ("Gross invoice", gross),
            ("Less retainer received", -retainer),
            ("Balance due" if balance >= 0 else "Credit to client (retainer exceeds invoice)", abs(balance)),
        ],
        columns=["Line", "KES"],
    )
    st.dataframe(
        settle,
        width="stretch",
        hide_index=True,
        column_config={"KES": st.column_config.NumberColumn("KES", format="%.2f")},
    )
    st.caption(
        f"Withholding tax at {wht_rate:g}% on Part A would be KES {money(wht)} if the client is a withholding agent."
    )

    st.markdown("**Partner view (not shown to the client)**")
    if hours_total > 0:
        c1, c2, c3 = st.columns(3)
        c1.metric("Hours logged", f"{hours_total:,.1f}")
        c2.metric("Time at hourly rates (KES)", money(time_value))
        c3.metric("Fees earned per hour (KES)", money(fees / hours_total))
        if basis == "Scale fee (ARO)":
            st.caption("Under a scale fee, this is the return per hour on the matter.")
    else:
        st.caption("Log time on the Fees and time tab to see the return per hour.")

    st.markdown("**Downloads**")
    d1, d2, d3 = st.columns(3)
    d1.download_button(
        "Statement (HTML, print to PDF)",
        data=build_html(single_ctx),
        file_name=f"statement_{matter_ref or 'matter'}.html",
        mime="text/html",
        width="stretch",
    )
    if len(exp):
        d2.download_button(
            "Expenses (CSV)",
            data=exp.to_csv(index=False),
            file_name=f"expenses_{matter_ref or 'matter'}.csv",
            mime="text/csv",
            width="stretch",
        )
    if len(tm):
        d3.download_button(
            "Time log (CSV)",
            data=tm.to_csv(index=False),
            file_name=f"time_{matter_ref or 'matter'}.csv",
            mime="text/csv",
            width="stretch",
        )


with tab_stmt:
    st.divider()
    st.subheader("Save and invoice")
    if store is None:
        st.error(store_error)
    else:
        can_save = bool(str(client).strip() and str(matter_ref).strip())
        if not can_save:
            st.caption("Enter the client and matter reference on the Matter tab to save or invoice.")
        meta_now = dict(
            client=client, matter=matter_ref, title=matter_title, matter_type=matter_type,
            client_pin=client_pin, responsible=responsible, fee_basis=basis, scale_fee=scale_fee,
            retainer=retainer, period_start=period_start, period_end=period_end,
        )
        if store.is_local:
            st.caption("Saving to a temporary local database. Connect a private database to keep data permanently.")

        if st.button("Save matter to database", disabled=not can_save, width="stretch"):
            try:
                ne, nt = store.save_matter(meta_now, exp_df, time_df)
                st.success(f"Saved {client} / {matter_ref}: {ne} expense line(s) and {nt} time line(s).")
            except Exception as ex:
                st.error(f"Could not save: {type(ex).__name__}")

        st.markdown("**Invoice the client**")
        i1, i2 = st.columns(2)
        issue_dt = i1.date_input("Invoice date", value=date.today(), key="inv_date")
        terms = int(st.session_state.get("f_terms", 30) or 0)
        due_dt = issue_dt + timedelta(days=terms)
        i2.write(f"Due date: {due_dt:%d %b %Y} ({terms} days)")
        ok_to_issue = can_save
        if exceptions:
            ok_to_issue = can_save and st.checkbox("Issue even though items remain to clear", key="inv_override")
        info = dict(
            name=firm, addr=st.session_state.get("f_addr", ""), pin=st.session_state.get("f_pin", ""),
            email=st.session_state.get("f_email", ""), phone=st.session_state.get("f_phone", ""),
            bank=st.session_state.get("f_bank", ""),
        )
        if not info["addr"] and not info["bank"]:
            st.caption("Add the firm's address, KRA PIN and bank details in the left panel so they print on the invoice.")
        if st.button("Issue invoice and show print view", disabled=not ok_to_issue, type="primary", width="stretch"):
            try:
                store.save_matter(meta_now, exp_df, time_df)
                number, html_text = store.issue_invoice(
                    st.session_state.get("f_prefix", "") or "",
                    lambda n: build_invoice_html(single_ctx, info, n, issue_dt, due_dt),
                    dict(client=client, matter=matter_ref, issue_date=issue_dt, due_date=due_dt,
                         gross=gross, retainer=retainer, balance=balance),
                )
                st.session_state.last_invoice = (number, html_text)
                st.success(f"Invoice {number} issued and stored. The matter was saved too.")
            except Exception as ex:
                st.error(f"Could not issue the invoice: {type(ex).__name__}")

        if st.session_state.get("last_invoice"):
            n_, h_ = st.session_state.last_invoice
            st.caption(f"Fee note {n_}. Click Print / Save as PDF inside the preview.")
            st.iframe(h_, height=1000)

        if can_save:
            past = store.invoices_df(client, matter_ref)
            if len(past):
                st.markdown("**Invoices issued for this matter**")
                st.dataframe(
                    past.drop(columns=["client", "matter"]), width="stretch", hide_index=True,
                    column_config={
                        "gross": st.column_config.NumberColumn("Total", format="%.2f"),
                        "retainer": st.column_config.NumberColumn("Retainer", format="%.2f"),
                        "balance": st.column_config.NumberColumn("Balance", format="%.2f"),
                    },
                )
                pick = st.selectbox("Reopen an issued invoice", list(past["invoice_no"]), index=None, key="reopen_inv")
                if pick:
                    st.iframe(store.invoice_html(pick), height=1000)


# --------------------------------------------------------------------------
# Tab 5: all clients (upload, validate, analyse)
# --------------------------------------------------------------------------
def load_demo_portfolio():
    e, t, cfg = demo_portfolio()
    st.session_state.pop("port_db", None)
    st.session_state.port_demo = (e, t)
    st.session_state.port_cfg_saved = cfg
    st.session_state.pop("port_sig", None)


def load_db_portfolio():
    if store is None:
        return
    st.session_state.pop("port_demo", None)
    st.session_state.port_db = True
    m = store.matters_df()
    st.session_state.port_cfg_saved = pd.DataFrame({
        "Client": m["client"], "Matter": m["matter"], "Fee basis": m["fee_basis"].fillna("Hourly time"),
        "Scale fee": m["scale_fee"].fillna(0.0), "Retainer": m["retainer"].fillna(0.0),
    })
    st.session_state.pop("port_sig", None)


def clear_demo_portfolio():
    st.session_state.pop("port_db", None)
    st.session_state.pop("port_demo", None)
    st.session_state.pop("port_cfg_saved", None)
    st.session_state.pop("port_sig", None)


def template_csv(kind):
    if kind == "exp":
        row = {
            "Client": "Sample Logistics Ltd", "Matter": "SL-2026-019", "Date": "2026-11-09",
            "Category": "Printing (per page)", "Description": "Court bundles", "Qty": 340,
            "Rate override": "", "Receipt ref": "", "Disbursement": "No",
        }
        return pd.DataFrame([row], columns=EXP_COLS).to_csv(index=False)
    row = {
        "Client": "Sample Logistics Ltd", "Matter": "SL-2026-019", "Date": "2026-11-05",
        "Fee earner": "Associate", "Activity": "Drafting", "Hours": 6.5, "Notes": "Plaint",
    }
    return pd.DataFrame([row], columns=TIME_COLS).to_csv(index=False)


with tab_port:
    st.subheader("All clients")
    st.caption(
        "Upload your expenses and time as CSV or Excel files. The tool checks them, prices them with the "
        "rate card in the left panel, and shows the cost analysis for each client and for all clients together."
    )

    with st.expander("Step 1: get the upload templates and read the rules", expanded=False):
        t1c, t2c = st.columns(2)
        t1c.download_button("Expenses template (CSV)", template_csv("exp"), "expenses_template.csv", "text/csv", width="stretch")
        t2c.download_button("Time template (CSV)", template_csv("time"), "time_template.csv", "text/csv", width="stretch")
        st.markdown(
            "- Every row needs a **Client** and a **Matter**. This is how rows are grouped.\n"
            "- **Expenses file** needs Client, Matter, Date, Category, Qty. Optional: Description, Rate override, Receipt ref, Disbursement (Yes or No).\n"
            "- **Time file** needs Client, Matter, Date, Fee earner, Hours. Optional: Activity, Notes.\n"
            "- Category must be one of: " + ", ".join(CATEGORIES) + ".\n"
            "- Fee earner must be one of: " + ", ".join(FEE_EARNERS) + ".\n"
            "- Leave Rate override blank to use the rate card. Enter the receipt amount for disbursements.\n"
            "- An Excel file can hold both on separate sheets. The tool detects which is which from the columns."
        )

    st.markdown("**Step 2: upload your files**")
    files = st.file_uploader(
        "Expenses and time files (CSV or Excel)",
        type=["csv", "xlsx"],
        accept_multiple_files=True,
        key="port_files",
    )
    b1, b2, b3 = st.columns(3)
    b1.button("Load a demo portfolio", on_click=load_demo_portfolio, width="stretch")
    b2.button("Load saved matters from the database", on_click=load_db_portfolio, disabled=(store is None), width="stretch")
    b3.button("Clear", on_click=clear_demo_portfolio, width="stretch")

    p_exp = p_time = None
    p_issues = pd.DataFrame(columns=["Source", "Row", "Action", "Problem"])
    source_note = ""
    if files:
        items = []
        read_issues = []
        for f in files:
            try:
                items.extend(read_upload(f))
            except Exception as ex:  # unreadable file
                read_issues.append({"Source": f.name, "Row": "", "Action": "File skipped", "Problem": f"Could not read the file: {ex}"})
        p_exp, p_time, p_issues = parse_uploads(items)
        if read_issues:
            p_issues = pd.concat([pd.DataFrame(read_issues), p_issues], ignore_index=True)
        source_note = "Using your uploaded files."
    elif st.session_state.get("port_demo") is not None:
        p_exp, p_time = st.session_state.port_demo
        p_exp = p_exp.assign(Row=range(2, len(p_exp) + 2), Source="demo")
        p_time = p_time.assign(Row=range(2, len(p_time) + 2), Source="demo")
        source_note = "Showing an illustrative demo portfolio. All names and amounts are made up."
    elif st.session_state.get("port_db") and store is not None:
        p_exp, p_time = store.all_lines()
        p_exp = p_exp.assign(Row=range(2, len(p_exp) + 2), Source="database")
        p_time = p_time.assign(Row=range(2, len(p_time) + 2), Source="database")
        source_note = "Showing every matter saved in the database."

    if p_exp is None:
        st.info("Upload at least one file, or load the demo portfolio, to see the analysis.")
    else:
        st.caption(source_note)

        st.markdown("**Step 3: check the upload**")
        n_exp, n_time = len(p_exp), len(p_time)
        v1, v2, v3 = st.columns(3)
        v1.metric("Expense rows read", n_exp)
        v2.metric("Time rows read", n_time)
        v3.metric("Problems found", len(p_issues))
        if len(p_issues):
            st.warning("Fix these in your file and upload again, or accept them as shown. Rows marked 'Row excluded' are not in the numbers below.")
            st.dataframe(p_issues, width="stretch", hide_index=True)
        else:
            st.success("No problems found in the files.")

        if n_exp == 0 and n_time == 0:
            st.stop()

        pe = calc_expenses(p_exp) if n_exp else calc_expenses(blank_expenses().assign(Client=[], Matter=[]))
        pt = calc_time(p_time) if n_time else calc_time(blank_time().assign(Client=[], Matter=[]))

        keys = sorted(
            set(zip(pe["Client"], pe["Matter"])) | set(zip(pt["Client"], pt["Matter"]))
        )
        sig = tuple(keys)
        if st.session_state.get("port_sig") != sig:
            seed = pd.DataFrame(
                [(c, m, "Hourly time", 0.0, 0.0) for c, m in keys],
                columns=["Client", "Matter", "Fee basis", "Scale fee", "Retainer"],
            )
            saved = st.session_state.get("port_cfg_saved")
            if saved is not None and len(saved):
                lookup = {(r.Client, r.Matter): r for r in saved.itertuples(index=False)}
                for i, r in seed.iterrows():
                    hit = lookup.get((r["Client"], r["Matter"]))
                    if hit is not None:
                        seed.loc[i, ["Fee basis", "Scale fee", "Retainer"]] = [hit[2], hit[3], hit[4]]
            st.session_state.port_cfg_seed = seed
            st.session_state.port_sig = sig
            st.session_state.pop("port_cfg_editor", None)

        st.markdown("**Step 4: set the fee basis and retainer for each matter**")
        st.caption("Choose Hourly time or Scale fee (ARO) per matter. For a scale fee, enter the amount from the Order. Retainer is what the client has already paid.")
        cfg = st.data_editor(
            st.session_state.port_cfg_seed,
            key="port_cfg_editor",
            num_rows="fixed",
            disabled=["Client", "Matter"],
            width="stretch",
            hide_index=True,
            column_config={
                "Fee basis": st.column_config.SelectboxColumn("Fee basis", options=BASES, required=True),
                "Scale fee": st.column_config.NumberColumn("Scale fee (KES)", min_value=0.0, format="%.2f"),
                "Retainer": st.column_config.NumberColumn("Retainer (KES)", min_value=0.0, format="%.2f"),
            },
        )
        st.session_state.port_cfg_saved = cfg

        if store is not None and files:
            ack = st.checkbox(
                "Saving replaces the saved lines for the matters in these files",
                key="port_save_ack",
            )
            if st.button("Save these matters to the database", disabled=not ack):
                try:
                    done = 0
                    for _, c in cfg.iterrows():
                        old = store.matter_meta(c["Client"], c["Matter"])
                        e_m = p_exp[(p_exp["Client"] == c["Client"]) & (p_exp["Matter"] == c["Matter"])]
                        t_m = p_time[(p_time["Client"] == c["Client"]) & (p_time["Matter"] == c["Matter"])]
                        dts = [db._d(x) for x in list(e_m["Date"]) + list(t_m["Date"])]
                        dts = [x for x in dts if x]
                        meta = dict(
                            client=c["Client"], matter=c["Matter"], title=old.get("title", ""),
                            matter_type=old.get("matter_type", ""), client_pin=old.get("client_pin", ""),
                            responsible=old.get("responsible", ""), fee_basis=c["Fee basis"],
                            scale_fee=pd.to_numeric(c["Scale fee"], errors="coerce"),
                            retainer=pd.to_numeric(c["Retainer"], errors="coerce"),
                            period_start=min(dts) if dts else old.get("period_start"),
                            period_end=max(dts) if dts else old.get("period_end"),
                        )
                        store.save_matter(meta, e_m, t_m)
                        done += 1
                    st.success(f"Saved {done} matter(s) to the database.")
                except Exception as ex:
                    st.error(f"Could not save: {type(ex).__name__}")

        # ---- compute every matter ----
        rows, per_matter = [], {}
        for _, c in cfg.iterrows():
            e = pe[(pe["Client"] == c["Client"]) & (pe["Matter"] == c["Matter"])]
            t = pt[(pt["Client"] == c["Client"]) & (pt["Matter"] == c["Matter"])]
            sf = float(pd.to_numeric(c["Scale fee"], errors="coerce") or 0.0)
            rt = float(pd.to_numeric(c["Retainer"], errors="coerce") or 0.0)
            T = matter_totals(e, t, c["Fee basis"], sf, rt)
            todo = int((e["Flag"] != "").sum()) if len(e) else 0
            todo += int((t["Hours"] == 0).sum()) if len(t) else 0
            if c["Fee basis"] == "Scale fee (ARO)" and sf == 0:
                todo += 1
            if c["Fee basis"] == "Hourly time" and T["hours"] == 0:
                todo += 1
            if T["exp_b"] > rt:
                todo += 1
            per_matter[(c["Client"], c["Matter"])] = (e, t, c["Fee basis"], sf, rt, T)
            rows.append({
                "Client": c["Client"], "Matter": c["Matter"], "Fee basis": c["Fee basis"],
                "Hours": T["hours"], "Fees": T["fees"], "Firm recoveries": T["exp_a"],
                "Part A": T["bucket_a"], "VAT": T["vat"], "Part B": T["exp_b"],
                "Gross": T["gross"], "Retainer": rt, "Balance": T["balance"],
                "Fees per hour": (T["fees"] / T["hours"]) if T["hours"] > 0 else np.nan,
                "Items to clear": todo,
            })
        S = pd.DataFrame(rows)
        num_cfg = {
            c: st.column_config.NumberColumn(c, format="%.2f")
            for c in ["Hours", "Fees", "Firm recoveries", "Part A", "VAT", "Part B", "Gross", "Retainer", "Balance", "Fees per hour"]
        }

        st.markdown("**Step 5: cost analysis for all clients**")
        a1, a2, a3, a4 = st.columns(4)
        a1.metric("Clients", S["Client"].nunique())
        a2.metric("Matters", len(S))
        a3.metric("Fees (KES)", money(S["Fees"].sum()))
        a4.metric("Gross invoiced (KES)", money(S["Gross"].sum()))
        a5, a6, a7, a8 = st.columns(4)
        a5.metric("Firm recoveries (KES)", money(S["Firm recoveries"].sum()))
        a6.metric("Client disbursements (KES)", money(S["Part B"].sum()))
        a7.metric("Hours logged", f"{S['Hours'].sum():,.1f}")
        a8.metric("Items to clear", int(S["Items to clear"].sum()))

        by_client = (
            S.groupby("Client", as_index=False)
            .agg({"Matter": "count", "Hours": "sum", "Fees": "sum", "Firm recoveries": "sum",
                  "Part A": "sum", "VAT": "sum", "Part B": "sum", "Gross": "sum",
                  "Retainer": "sum", "Balance": "sum", "Items to clear": "sum"})
            .rename(columns={"Matter": "Matters"})
        )
        by_client["Fees per hour"] = np.where(by_client["Hours"] > 0, by_client["Fees"] / by_client["Hours"].replace(0, np.nan), np.nan)
        by_client = by_client.sort_values("Gross", ascending=False)
        st.markdown("By client")
        st.dataframe(by_client, width="stretch", hide_index=True, column_config=num_cfg)
        st.bar_chart(by_client.set_index("Client")[["Fees", "Firm recoveries", "Part B"]])

        st.markdown("By matter")
        st.dataframe(S, width="stretch", hide_index=True, column_config=num_cfg)

        if len(pe):
            cat = (
                pe.assign(A=np.where(pe["Bucket"] == "A", pe["Amount"], 0.0), B=np.where(pe["Bucket"] == "B", pe["Amount"], 0.0))
                .groupby("Category", as_index=False)
                .agg(Lines=("Amount", "size"), Amount=("Amount", "sum"), A=("A", "sum"), B=("B", "sum"))
                .sort_values("Amount", ascending=False)
            )
            total_cost = cat["Amount"].sum()
            cat["Share %"] = np.where(total_cost > 0, cat["Amount"] / total_cost * 100, 0.0)
            cat = cat.rename(columns={"A": "Firm recovery (A)", "B": "Disbursement (B)"})
            st.markdown("Costs by category, all clients")
            st.dataframe(
                cat, width="stretch", hide_index=True,
                column_config={
                    "Amount": st.column_config.NumberColumn(format="%.2f"),
                    "Firm recovery (A)": st.column_config.NumberColumn(format="%.2f"),
                    "Disbursement (B)": st.column_config.NumberColumn(format="%.2f"),
                    "Share %": st.column_config.NumberColumn(format="%.1f"),
                },
            )
            st.bar_chart(cat.set_index("Category")[["Amount"]])

            marked = pe[pe["Disbursement"].fillna(False).astype(bool)]
            with_receipt = marked[marked["Receipt ref"].fillna("").astype(str).str.strip() != ""]
            st.caption(
                f"Receipt check: {len(with_receipt)} of {len(marked)} lines marked as disbursements have a receipt reference."
            )

        # ---- one client ----
        st.markdown("**Step 6: look at one client**")
        client_pick = st.selectbox("Client", sorted(S["Client"].unique()))
        sc = S[S["Client"] == client_pick]
        k1, k2, k3, k4 = st.columns(4)
        k1.metric("Matters", len(sc))
        k2.metric("Fees (KES)", money(sc["Fees"].sum()))
        k3.metric("Part B (KES)", money(sc["Part B"].sum()))
        k4.metric("Balance (KES)", money(sc["Balance"].sum()))
        st.dataframe(sc.drop(columns=["Client"]), width="stretch", hide_index=True, column_config=num_cfg)

        pe_c = pe[pe["Client"] == client_pick]
        if len(pe_c):
            cat_c = (
                pe_c.groupby("Category", as_index=False)
                .agg(Lines=("Amount", "size"), Amount=("Amount", "sum"))
                .sort_values("Amount", ascending=False)
            )
            st.markdown("Costs by category for this client")
            st.dataframe(cat_c, width="stretch", hide_index=True, column_config={"Amount": st.column_config.NumberColumn(format="%.2f")})

        st.markdown("**Step 7: download**")
        matter_pick = st.selectbox("Matter statement", list(sc["Matter"]))
        e, t, basis_m, sf, rt, T = per_matter[(client_pick, matter_pick)]
        dates = [d for d in list(e["Date"]) + list(t["Date"]) if d is not None and not pd.isna(d)] if (len(e) or len(t)) else []
        ctx = dict(
            firm=firm, client=client_pick, client_pin="", matter_ref=matter_pick, matter_title="", matter_type="",
            period_start=min(dates) if dates else None, period_end=max(dates) if dates else None,
            basis=basis_m, scale_fee=sf, tm=t, exp=e, bucket_a=T["bucket_a"], vat=T["vat"], exp_b=T["exp_b"],
            gross=T["gross"], retainer=rt, balance=T["balance"], wht=T["wht"],
        )
        d1, d2, d3 = st.columns(3)
        d1.download_button(
            "Matter statement (HTML, print to PDF)", build_html(ctx),
            f"statement_{client_pick}_{matter_pick}.html", "text/html", width="stretch",
        )
        d2.download_button("Summary by matter (CSV)", S.to_csv(index=False), "summary_by_matter.csv", "text/csv", width="stretch")
        d3.download_button("Summary by client (CSV)", by_client.to_csv(index=False), "summary_by_client.csv", "text/csv", width="stretch")
