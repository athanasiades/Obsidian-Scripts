"""
work_orders.py
==============
Turns the NetSuite PO monitoring export (saved search 11989, downloaded by
Step 3b) into the two Work Order rows under each MAT cost code.

Business rule
-------------
Material becomes revenue
  * drop-ship orders: when the customer receives the item
  * items used in manufacturing: when the item is picked
Invoicing does not matter.

How each PO line is treated
---------------------------
RECOGNIZED  status Closed, Fully Billed, Pending Bill / Pending Billing
            -> assumed received / picked. Whole line amount.
            Month: the Expected Receipt Date month, but never later than the
            current month (it has already happened). No date -> current month.

PENDING     every other open status (Pending Receipt, Partially Received,
            Pending Supervisor Approval ...)
            -> quantity already received is RECOGNIZED (rate x qty received,
               current month at the latest);
            -> the rest is PENDING, placed in the month it is expected to arrive:
                 expected date = Expected Receipt Date, or today if that date
                                 has already passed (still not here);
                 if the expected date falls in the LAST WEEK of its month
                 (last LAST_WEEK_DAYS days), it moves to the next month -
                 late-month deliveries are a risk, more so around
                 Thanksgiving and Christmas.

EXCLUDED    Rejected / Cancelled / Closed-without-value lines with no amount.

Cost code
---------
From "MJC Project Task Relationship" (e.g. "MAT: Panel H'ware:" -> C32).
An explicit code in the text (C32) always wins. Lines that map to no MAT code
are listed on the Work Orders tab as UNMAPPED and left out of the rows.
"""

import calendar
import re
from datetime import date, datetime

import pandas as pd

import export_reader as er

LAST_WEEK_DAYS = 7

RECOGNIZED_STATUSES = {"closed", "fullybilled", "pendingbill", "pendingbilling"}
EXCLUDED_STATUSES   = {"rejected", "rejectedbysupervisor", "cancelled", "canceled"}

# First match wins. Patterns run against lower-case text with punctuation
# turned into spaces ("MAT: Panel H'ware:" -> "mat  panel h ware ").
TASK_CODE_RULES = [
    (r"\bsubcontract",               "C20"),
    (r"\bfield\s+instr",             "C31"),
    (r"\bfi\s+mat\b",                "C31"),
    (r"\bpanel\s+h",                 "C32"),
    (r"\bcomm\b|\bcommunication",    "C33"),
    (r"\bscada\b",                   "C34"),
    (r"\bsoftware\b|\bsw\b",         "C35"),
    (r"\bvideo\b|\bsecurity\b|\bfire\b", "C36"),
    (r"\bspare",                     "C37"),
    (r"\belectrical\b|\bconsumable|\binstall", "C38"),
]

# Headers in the export (normalised) -> field names used here.
FIELDS = {
    "po_date":     ["podate", "date"],
    "po":          ["po", "ponumber", "documentnumber"],
    "vendor":      ["povendor", "vendor"],
    "erd":         ["expectedreceiptdate", "expectedreceipt", "receiptdate"],
    "item":        ["item"],
    "description": ["itemdescription", "poitemdescription", "description"],
    "rate":        ["itemrate", "rate"],
    "qty_po":      ["qtypo", "quantity", "qty"],
    "qty_billed":  ["qtybilled"],
    "qty_rec":     ["qtyreceived", "quantityreceived"],
    "amount":      ["amount"],
    "project":     ["projectid"],
    "status":      ["postatus", "status"],
    "created_from":["pocreatedfrom", "createdfrom"],
    "task_rel":    ["mjcprojecttaskrelationship", "projecttaskrelationship"],
    "work_order":  ["linkedworkorder"],
    "linked":      ["linkedorders"],
}


def _norm(s):
    return re.sub(r"[^a-z0-9]", "", str(s or "").lower())


def _num(v):
    try:
        if v is None or (isinstance(v, float) and pd.isna(v)):
            return 0.0
        return float(str(v).replace(",", "").replace("$", ""))
    except ValueError:
        return 0.0


def _date(v):
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return None
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    for fmt in ("%m/%d/%Y", "%Y-%m-%d", "%m/%d/%y", "%Y-%m-%d %H:%M:%S"):
        try:
            return datetime.strptime(str(v).strip()[:19], fmt).date()
        except ValueError:
            continue
    return None


def month_of(d):
    return date(d.year, d.month, 1)


def next_month(d):
    return date(d.year + (d.month == 12), d.month % 12 + 1, 1)


def in_last_week(d, days=LAST_WEEK_DAYS):
    return d.day > calendar.monthrange(d.year, d.month)[1] - days


def code_for(task_rel):
    text = str(task_rel or "")
    m = re.search(r"\b(C\d{2})\b", text, re.IGNORECASE)
    if m:
        return m.group(1).upper()
    low = re.sub(r"[^a-z0-9]+", " ", text.lower())
    for pattern, code in TASK_CODE_RULES:
        if re.search(pattern, low):
            return code
    return None


def read_export(path):
    """Return a list of dicts, one per PO line, keyed by FIELDS names."""
    rows, _fmt = er.read_rows(path)
    hdr_idx = next((i for i, r in enumerate(rows[:15])
                    if any(_norm(c) == "postatus" for c in r)), None)
    if hdr_idx is None:
        raise ValueError("No 'PO Status' column - is this the PO monitoring export?")
    header = [_norm(c) for c in rows[hdr_idx]]
    col = {}
    for name, keys in FIELDS.items():
        for k in keys:
            if k in header:
                col[name] = header.index(k)
                break
    out = []
    for r in rows[hdr_idx + 1:]:
        if not any(v is not None and str(v).strip() for v in r):
            continue
        out.append({name: r[i] for name, i in col.items()})
    return out


def classify(lines, project_id, today, last_week_days=LAST_WEEK_DAYS):
    """
    Return (details, buckets)
        details  list of dicts for the Work Orders tab
        buckets  {(code, month, "rec"|"pend"): amount}
    """
    current = month_of(today)
    pid = str(project_id).strip().upper()
    details, buckets = [], {}

    def add(code, month, kind, amount):
        if code and amount:
            key = (code, month, kind)
            buckets[key] = round(buckets.get(key, 0.0) + amount, 2)

    for ln in lines:
        proj = str(ln.get("project") or "").strip().upper()
        if proj.endswith(".0"):
            proj = proj[:-2]
        if proj and proj != pid:
            continue

        status = str(ln.get("status") or "").strip()
        skey = _norm(status)
        rate = _num(ln.get("rate"))
        qty = _num(ln.get("qty_po"))
        rec_qty = _num(ln.get("qty_rec"))
        amount = _num(ln.get("amount")) or round(rate * qty, 2)
        erd = _date(ln.get("erd"))
        code = code_for(ln.get("task_rel"))

        d = dict(po=ln.get("po"), po_date=_date(ln.get("po_date")), vendor=ln.get("vendor"),
                 item=ln.get("item"), description=ln.get("description"),
                 created_from=ln.get("created_from"), task_rel=ln.get("task_rel"),
                 work_order=ln.get("work_order") or ln.get("linked"),
                 status=status, code=code, qty_po=qty, qty_rec=rec_qty, rate=rate,
                 amount=amount, erd=erd, rec_amount=0.0, rec_month=None,
                 pend_amount=0.0, pend_month=None, treatment="", note="")

        if skey in EXCLUDED_STATUSES:
            d["treatment"] = "EXCLUDED"
            d["note"] = f"status {status}"
        elif skey in RECOGNIZED_STATUSES:
            d["treatment"] = "RECOGNIZED"
            d["rec_amount"] = amount
            d["rec_month"] = min(month_of(erd), current) if erd else current
            d["note"] = "assumed received / picked"
        else:
            d["treatment"] = "PENDING"
            received = round(min(rec_qty, qty) * rate, 2) if qty else 0.0
            pending = round(amount - received, 2)
            if received:
                d["rec_amount"] = received
                d["rec_month"] = min(month_of(erd), current) if erd else current
            if pending:
                expected = erd if (erd and erd >= today) else today
                m = month_of(expected)
                notes = []
                if not erd:
                    notes.append("no expected date - assumed now")
                elif erd < today:
                    notes.append(f"overdue (expected {erd:%m/%d/%Y}) - assumed now")
                if in_last_week(expected, last_week_days):
                    m = next_month(m)
                    notes.append(f"{expected:%m/%d} is in the last week - moved to {m:%b %Y}")
                d["pend_amount"] = pending
                d["pend_month"] = m
                d["note"] = "; ".join(notes)
            if received:
                d["note"] = (d["note"] + "; " if d["note"] else "") + \
                    f"{rec_qty:g} of {qty:g} received"

        if d["treatment"] != "EXCLUDED" and not code:
            d["treatment"] += " / UNMAPPED"
            d["note"] = (d["note"] + "; " if d["note"] else "") + \
                "no MAT cost code for this task relationship - not in the rows"
        else:
            add(code, d["rec_month"], "rec", d["rec_amount"])
            add(code, d["pend_month"], "pend", d["pend_amount"])
        details.append(d)

    return details, buckets
