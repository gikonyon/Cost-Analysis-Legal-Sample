"""CostRequest Legal - matter expense and fee statement (sample).

Flow: 1 Matter -> 2 Expenses -> 3 Fees & time -> 4 Statement.
Every figure in the sample matter is illustrative. Rates in the sidebar are
placeholders: replace them with the firm's own rate card and the current
Advocates (Remuneration) Order figures.
"""
import base64
import html
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st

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


if "exp_seed" not in st.session_state:
    st.session_state.exp_seed = sample_expenses()
    st.session_state.time_seed = sample_time()
    st.session_state.is_sample = True


def start_blank():
    st.session_state.exp_seed = blank_expenses()
    st.session_state.time_seed = blank_time()
    st.session_state.is_sample = False
    st.session_state.pop("exp_editor", None)
    st.session_state.pop("time_editor", None)


def load_sample():
    st.session_state.exp_seed = sample_expenses()
    st.session_state.time_seed = sample_time()
    st.session_state.is_sample = True
    st.session_state.pop("exp_editor", None)
    st.session_state.pop("time_editor", None)


# --------------------------------------------------------------------------
# Sidebar: firm and rate card
# --------------------------------------------------------------------------
with st.sidebar:
    if LOGO.exists():
        st.image(str(LOGO), width="stretch")
    firm = st.text_input("Firm name", "Twahir Advocates")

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
# Header
# --------------------------------------------------------------------------
st.title("CostRequest Legal")
st.caption(f"Matter expense and fee statement for {firm}")
if st.session_state.get("is_sample"):
    st.info("You are looking at an illustrative sample matter. Every name, amount and receipt reference is made up.")

tab_matter, tab_exp, tab_time, tab_stmt = st.tabs(
    ["Matter", "Expenses", "Fees and time", "Statement"]
)

# --------------------------------------------------------------------------
# Tab 1: matter
# --------------------------------------------------------------------------
with tab_matter:
    st.subheader("Matter details")
    c1, c2 = st.columns(2)
    with c1:
        is_sample = st.session_state.get("is_sample", False)
        client = st.text_input("Client", "Sample Logistics Ltd" if is_sample else "")
        client_pin = st.text_input("Client KRA PIN", "")
        matter_ref = st.text_input("Matter reference", "SL-2026-019" if is_sample else "")
        matter_title = st.text_input("Matter title", "Commercial claim, High Court" if is_sample else "")
    with c2:
        matter_type = st.selectbox(
            "Matter type", ["Litigation", "Conveyancing", "Commercial advisory", "Arbitration"]
        )
        responsible = st.text_input("Responsible advocate", "")
        p1, p2 = st.columns(2)
        period_start = p1.date_input("Period from", date(2026, 11, 1))
        period_end = p2.date_input("Period to", date(2026, 11, 30))
        if period_end < period_start:
            st.error("Period to is before Period from. Correct the dates.")

    st.subheader("Fee basis and retainer")
    basis = st.radio(
        "How are professional fees charged on this matter?",
        BASES,
        horizontal=True,
        help="Pick one. Charging a scale fee and hourly time for the same work is double billing.",
    )
    b1, b2 = st.columns(2)
    scale_fee = b1.number_input(
        "Scale fee from the Advocates (Remuneration) Order (KES)",
        min_value=0.0,
        value=0.0,
        step=1000.0,
        disabled=(basis != "Scale fee (ARO)"),
        help="Enter the figure from the current Order for this matter type.",
    )
    retainer = b2.number_input("Retainer / deposit received (KES)", min_value=0.0, value=200000.0 if is_sample else 0.0, step=5000.0)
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
hours_total = float(tm["Hours"].sum()) if len(tm) else 0.0
time_value = float(tm["Amount"].sum()) if len(tm) else 0.0
fees = time_value if basis == "Hourly time" else scale_fee

exp_a = float(exp.loc[exp["Bucket"] == "A", "Amount"].sum()) if len(exp) else 0.0
exp_b = float(exp.loc[exp["Bucket"] == "B", "Amount"].sum()) if len(exp) else 0.0

bucket_a = fees + exp_a
vat = bucket_a * vat_rate / 100.0
gross = bucket_a + vat + exp_b
balance = gross - retainer
wht = bucket_a * wht_rate / 100.0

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
def build_html() -> str:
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
<b>Matter:</b> {esc(matter_ref)}, {esc(matter_title)} ({esc(matter_type)})<br>
<b>Period:</b> {period_start:%d %b %Y} to {period_end:%d %b %Y}</p>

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
        data=build_html(),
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
