"""Storage for CostRequest Legal.

SQLAlchemy keeps one code path for two back ends:
  - a private hosted Postgres database (production), set in Streamlit secrets;
  - a local SQLite file (testing only, wiped when Streamlit Cloud restarts).
Client data must never be committed to Git. Keep the database URL in
.streamlit/secrets.toml (local) or the app's Secrets box (Streamlit Cloud).
"""
from __future__ import annotations

import os
from datetime import date, datetime

import numpy as np
import pandas as pd
import sqlalchemy as sa

md = sa.MetaData()

matters = sa.Table(
    "matters", md,
    sa.Column("client", sa.String(200), primary_key=True),
    sa.Column("matter", sa.String(200), primary_key=True),
    sa.Column("title", sa.String(400)),
    sa.Column("matter_type", sa.String(100)),
    sa.Column("client_pin", sa.String(50)),
    sa.Column("responsible", sa.String(200)),
    sa.Column("fee_basis", sa.String(50)),
    sa.Column("scale_fee", sa.Float),
    sa.Column("retainer", sa.Float),
    sa.Column("period_start", sa.Date),
    sa.Column("period_end", sa.Date),
    sa.Column("updated_at", sa.DateTime),
)
expense_lines = sa.Table(
    "expense_lines", md,
    sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
    sa.Column("client", sa.String(200), index=True),
    sa.Column("matter", sa.String(200), index=True),
    sa.Column("line_date", sa.Date),
    sa.Column("category", sa.String(100)),
    sa.Column("description", sa.Text),
    sa.Column("qty", sa.Float),
    sa.Column("rate_override", sa.Float),
    sa.Column("receipt_ref", sa.String(200)),
    sa.Column("disbursement", sa.Boolean),
)
time_lines = sa.Table(
    "time_lines", md,
    sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
    sa.Column("client", sa.String(200), index=True),
    sa.Column("matter", sa.String(200), index=True),
    sa.Column("line_date", sa.Date),
    sa.Column("fee_earner", sa.String(100)),
    sa.Column("activity", sa.String(100)),
    sa.Column("hours", sa.Float),
    sa.Column("notes", sa.Text),
)
invoices = sa.Table(
    "invoices", md,
    sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
    sa.Column("invoice_no", sa.String(80), unique=True),
    sa.Column("client", sa.String(200), index=True),
    sa.Column("matter", sa.String(200), index=True),
    sa.Column("issue_date", sa.Date),
    sa.Column("due_date", sa.Date),
    sa.Column("gross", sa.Float),
    sa.Column("retainer", sa.Float),
    sa.Column("balance", sa.Float),
    sa.Column("html", sa.Text),
    sa.Column("created_at", sa.DateTime),
)
settings = sa.Table(
    "settings", md,
    sa.Column("key", sa.String(100), primary_key=True),
    sa.Column("value", sa.Text),
)

EXP_EDITOR_COLS = ["Date", "Category", "Description", "Qty", "Rate override", "Receipt ref", "Disbursement"]
TIME_EDITOR_COLS = ["Date", "Fee earner", "Activity", "Hours", "Notes"]


def secret(section: str, key: str):
    """Read a Streamlit secret without failing when no secrets file exists."""
    try:
        import streamlit as st
        return st.secrets[section][key]
    except Exception:
        return None


def normalise_url(url: str) -> str:
    if url.startswith("postgres://"):
        return "postgresql+psycopg2://" + url[len("postgres://"):]
    if url.startswith("postgresql://"):
        return "postgresql+psycopg2://" + url[len("postgresql://"):]
    return url


def _d(v):
    if v is None:
        return None
    if isinstance(v, float) and np.isnan(v):
        return None
    if isinstance(v, pd.Timestamp):
        return None if pd.isna(v) else v.date()
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    try:
        t = pd.to_datetime(v, errors="coerce")
        return None if pd.isna(t) else t.date()
    except Exception:
        return None


def _f(v):
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return None if np.isnan(x) else x


def _s(v):
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return ""
    return str(v).strip()


class Store:
    def __init__(self, url: str):
        self.url = normalise_url(url)
        self.is_local = self.url.startswith("sqlite")
        self.engine = sa.create_engine(self.url, pool_pre_ping=True)
        md.create_all(self.engine)

    # ---- matters -------------------------------------------------------
    def matters_df(self) -> pd.DataFrame:
        with self.engine.connect() as cx:
            df = pd.read_sql(sa.select(matters).order_by(matters.c.client, matters.c.matter), cx)
        return df

    def matter_meta(self, client: str, matter: str) -> dict:
        with self.engine.connect() as cx:
            row = cx.execute(
                sa.select(matters).where((matters.c.client == client) & (matters.c.matter == matter))
            ).mappings().first()
        return dict(row) if row else {}

    def save_matter(self, meta: dict, exp_df: pd.DataFrame, tm_df: pd.DataFrame) -> tuple[int, int]:
        """Replace the saved record and all lines for one matter. Returns (expense rows, time rows)."""
        client, matter = _s(meta["client"]), _s(meta["matter"])
        if not client or not matter:
            raise ValueError("Client and matter reference are required to save.")
        exp_rows, tm_rows = [], []
        for _, r in exp_df.iterrows():
            if not _s(r.get("Category")):
                continue
            exp_rows.append({
                "client": client, "matter": matter, "line_date": _d(r.get("Date")),
                "category": _s(r.get("Category")), "description": _s(r.get("Description")),
                "qty": _f(r.get("Qty")) or 0.0, "rate_override": _f(r.get("Rate override")),
                "receipt_ref": _s(r.get("Receipt ref")), "disbursement": bool(r.get("Disbursement") is True or r.get("Disbursement") == 1),
            })
        for _, r in tm_df.iterrows():
            if not _s(r.get("Fee earner")):
                continue
            tm_rows.append({
                "client": client, "matter": matter, "line_date": _d(r.get("Date")),
                "fee_earner": _s(r.get("Fee earner")), "activity": _s(r.get("Activity")),
                "hours": _f(r.get("Hours")) or 0.0, "notes": _s(r.get("Notes")),
            })
        rec = {
            "client": client, "matter": matter, "title": _s(meta.get("title")),
            "matter_type": _s(meta.get("matter_type")), "client_pin": _s(meta.get("client_pin")),
            "responsible": _s(meta.get("responsible")), "fee_basis": _s(meta.get("fee_basis")) or "Hourly time",
            "scale_fee": _f(meta.get("scale_fee")) or 0.0, "retainer": _f(meta.get("retainer")) or 0.0,
            "period_start": _d(meta.get("period_start")), "period_end": _d(meta.get("period_end")),
            "updated_at": datetime.utcnow(),
        }
        with self.engine.begin() as cx:
            key = (matters.c.client == client) & (matters.c.matter == matter)
            cx.execute(sa.delete(matters).where(key))
            cx.execute(sa.insert(matters), [rec])
            cx.execute(sa.delete(expense_lines).where((expense_lines.c.client == client) & (expense_lines.c.matter == matter)))
            cx.execute(sa.delete(time_lines).where((time_lines.c.client == client) & (time_lines.c.matter == matter)))
            if exp_rows:
                cx.execute(sa.insert(expense_lines), exp_rows)
            if tm_rows:
                cx.execute(sa.insert(time_lines), tm_rows)
        return len(exp_rows), len(tm_rows)

    def load_matter(self, client: str, matter: str):
        meta = self.matter_meta(client, matter)
        if not meta:
            return None, pd.DataFrame(columns=EXP_EDITOR_COLS), pd.DataFrame(columns=TIME_EDITOR_COLS)
        with self.engine.connect() as cx:
            e = pd.read_sql(
                sa.select(expense_lines).where((expense_lines.c.client == client) & (expense_lines.c.matter == matter)).order_by(expense_lines.c.id), cx)
            t = pd.read_sql(
                sa.select(time_lines).where((time_lines.c.client == client) & (time_lines.c.matter == matter)).order_by(time_lines.c.id), cx)
        return meta, self._exp_editor(e), self._time_editor(t)

    @staticmethod
    def _exp_editor(e: pd.DataFrame) -> pd.DataFrame:
        out = pd.DataFrame({
            "Date": [_d(v) for v in e["line_date"]],
            "Category": e["category"].astype("object"),
            "Description": e["description"].fillna("").astype("object"),
            "Qty": pd.to_numeric(e["qty"], errors="coerce").astype(float),
            "Rate override": pd.to_numeric(e["rate_override"], errors="coerce").astype(float),
            "Receipt ref": e["receipt_ref"].fillna("").astype("object"),
            "Disbursement": e["disbursement"].fillna(False).astype(bool),
        })
        out["Date"] = out["Date"].astype("object")
        return out.reset_index(drop=True)

    @staticmethod
    def _time_editor(t: pd.DataFrame) -> pd.DataFrame:
        out = pd.DataFrame({
            "Date": [_d(v) for v in t["line_date"]],
            "Fee earner": t["fee_earner"].astype("object"),
            "Activity": t["activity"].fillna("").astype("object"),
            "Hours": pd.to_numeric(t["hours"], errors="coerce").astype(float),
            "Notes": t["notes"].fillna("").astype("object"),
        })
        out["Date"] = out["Date"].astype("object")
        return out.reset_index(drop=True)

    def delete_matter(self, client: str, matter: str) -> None:
        with self.engine.begin() as cx:
            cx.execute(sa.delete(expense_lines).where((expense_lines.c.client == client) & (expense_lines.c.matter == matter)))
            cx.execute(sa.delete(time_lines).where((time_lines.c.client == client) & (time_lines.c.matter == matter)))
            cx.execute(sa.delete(matters).where((matters.c.client == client) & (matters.c.matter == matter)))

    def all_lines(self):
        """Every saved line for every matter, in the same shape the upload parser returns."""
        with self.engine.connect() as cx:
            e = pd.read_sql(sa.select(expense_lines).order_by(expense_lines.c.id), cx)
            t = pd.read_sql(sa.select(time_lines).order_by(time_lines.c.id), cx)
        ex = self._exp_editor(e)
        ex.insert(0, "Client", e["client"].values)
        ex.insert(1, "Matter", e["matter"].values)
        tx = self._time_editor(t)
        tx.insert(0, "Client", t["client"].values)
        tx.insert(1, "Matter", t["matter"].values)
        return ex, tx

    # ---- invoices ------------------------------------------------------
    def issue_invoice(self, prefix: str, builder, rec: dict):
        """Reserve an invoice number, build the invoice HTML with it, and store the frozen copy."""
        with self.engine.begin() as cx:
            res = cx.execute(sa.insert(invoices), [{
                "invoice_no": None, "client": rec["client"], "matter": rec["matter"],
                "issue_date": _d(rec["issue_date"]), "due_date": _d(rec["due_date"]),
                "gross": _f(rec["gross"]), "retainer": _f(rec["retainer"]), "balance": _f(rec["balance"]),
                "html": "", "created_at": datetime.utcnow(),
            }])
            new_id = res.inserted_primary_key[0]
            number = f"{prefix}{new_id:04d}"
            html_text = builder(number)
            cx.execute(sa.update(invoices).where(invoices.c.id == new_id).values(invoice_no=number, html=html_text))
        return number, html_text

    def invoices_df(self, client: str | None = None, matter: str | None = None) -> pd.DataFrame:
        q = sa.select(
            invoices.c.invoice_no, invoices.c.client, invoices.c.matter, invoices.c.issue_date,
            invoices.c.due_date, invoices.c.gross, invoices.c.retainer, invoices.c.balance,
        ).order_by(invoices.c.id.desc())
        if client is not None:
            q = q.where(invoices.c.client == client)
        if matter is not None:
            q = q.where(invoices.c.matter == matter)
        with self.engine.connect() as cx:
            return pd.read_sql(q, cx)

    def invoice_html(self, number: str) -> str:
        with self.engine.connect() as cx:
            row = cx.execute(sa.select(invoices.c.html).where(invoices.c.invoice_no == number)).first()
        return row[0] if row else ""

    # ---- firm settings -------------------------------------------------
    def get_settings(self) -> dict:
        with self.engine.connect() as cx:
            rows = cx.execute(sa.select(settings)).all()
        return {r[0]: r[1] for r in rows}

    def set_settings(self, values: dict) -> None:
        with self.engine.begin() as cx:
            for k, v in values.items():
                cx.execute(sa.delete(settings).where(settings.c.key == k))
                cx.execute(sa.insert(settings), [{"key": k, "value": "" if v is None else str(v)}])
