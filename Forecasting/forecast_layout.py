"""
forecast_layout.py
==================
Finds every row of a forecasting workbook tab by its labels, so Step 4 and
Step 5 never depend on fixed row numbers.

Rules (set by Forecasting_Template_v5):

    column C == "Cost Code"                -> table header row (Table 1, then Table 2)
    column C == C01, C20 ...               -> a data row for that cost code
        column B contains "Wrike"          ->   Wrike row   (hours in Table 1,
                                                Wrike hours x rate in Table 2)
        column B starts "Work Orders"      ->   Work Order row; "Pending" in B
                                                makes it the pending one
        anything else                      ->   the NetSuite cost-code row
    column C == "Total"                    -> section total (closes a section)
    column C starts "TOTAL FOR ALL"        -> grand total (end of Table 2)

Under the grand total:
    column B starts "Old" with a cost code -> I = I of that code's row
    column A starts "Pre-update EAC"       -> F = F of the grand total
"""

import re
from dataclasses import dataclass, field
from datetime import datetime, date

CODE_RE = re.compile(r"^C\d{2}$", re.IGNORECASE)

KIND_CODE      = "code"
KIND_WRIKE     = "wrike"
KIND_WO_REC    = "wo_recognized"
KIND_WO_PEND   = "wo_pending"

FIRST_PERIOD_COL = 10           # J


@dataclass
class DataRow:
    row: int
    kind: str
    code: str
    table: int                  # 1 = hours, 2 = dollars
    section: int                # index into Layout.sections


@dataclass
class Section:
    table: int
    name: str
    rows: list = field(default_factory=list)       # DataRow, every kind
    total_row: int = None

    @property
    def code_rows(self):
        return [r for r in self.rows if r.kind == KIND_CODE]


@dataclass
class Layout:
    header_rows: list                               # [table1 header, table2 header]
    sections: list
    grand_row: int
    old_row: int = None
    old_code: str = None
    pre_update_row: int = None

    # ── lookups ──────────────────────────────────────────────────────────────
    @property
    def rows(self):
        return [r for s in self.sections for r in s.rows]

    def find(self, table, code, kind=KIND_CODE):
        for r in self.rows:
            if r.table == table and r.kind == kind and r.code == code:
                return r.row
        return None

    def rows_of(self, kind, table=None):
        return [r for r in self.rows
                if r.kind == kind and (table is None or r.table == table)]

    def codes(self, table):
        return [r.code for r in self.rows_of(KIND_CODE, table)]

    @property
    def total_rows(self):
        return [s.total_row for s in self.sections if s.total_row]

    @property
    def table2_sections(self):
        return [s for s in self.sections if s.table == 2]

    @property
    def first_row(self):
        return self.header_rows[0]

    @property
    def last_row(self):
        return max(x for x in (self.grand_row, self.old_row, self.pre_update_row) if x)

    def has_extras(self):
        """True for a v5-style template (Wrike / Work Order rows present)."""
        return bool(self.rows_of(KIND_WRIKE) or self.rows_of(KIND_WO_REC))


def _text(v):
    return str(v).strip() if v is not None else ""


def classify(b_text):
    b = b_text.lower()
    if "wrike" in b:
        return KIND_WRIKE
    if b.startswith("work order"):
        return KIND_WO_PEND if "pending" in b else KIND_WO_REC
    return KIND_CODE


def scan_layout(ws, max_scan=400):
    headers, sections = [], []
    grand = old_row = old_code = pre_row = None
    table = 0
    current = None
    limit = min(ws.max_row, max_scan)

    for r in range(1, limit + 1):
        a = _text(ws.cell(r, 1).value)
        b = _text(ws.cell(r, 2).value)
        c = _text(ws.cell(r, 3).value)
        cl = c.lower()

        if grand is None:
            if cl == "cost code":
                headers.append(r)
                table = len(headers)
                current = None
                continue
            if not table:
                continue
            if cl.startswith("total for all"):
                grand = r
                continue
            if cl == "total":
                if current is not None:
                    current.total_row = r
                current = None
                continue
            if CODE_RE.match(c):
                if current is None:
                    current = Section(table=table, name=a)
                    sections.append(current)
                elif a and not current.name:
                    current.name = a
                current.rows.append(DataRow(r, classify(b), c.upper(),
                                            table, len(sections) - 1))
        else:
            if old_row is None and b.lower().startswith("old") and CODE_RE.match(c):
                old_row, old_code = r, c.upper()
            if pre_row is None and a.lower().startswith("pre-update eac"):
                pre_row = r

    if len(headers) < 2:
        raise ValueError(f"Sheet '{ws.title}': expected two 'Cost Code' header "
                         f"rows, found {len(headers)}.")
    if grand is None:
        raise ValueError(f"Sheet '{ws.title}': no 'TOTAL FOR ALL COST CODES' row.")
    if not any(s.table == 2 for s in sections):
        raise ValueError(f"Sheet '{ws.title}': no cost-code rows in Table 2.")

    return Layout(header_rows=headers[:2], sections=sections, grand_row=grand,
                  old_row=old_row, old_code=old_code, pre_update_row=pre_row)


def as_month(value):
    """First-of-month date for a header cell, or None."""
    if isinstance(value, datetime):
        return date(value.year, value.month, 1)
    if isinstance(value, date):
        return date(value.year, value.month, 1)
    if isinstance(value, str) and value.strip():
        for fmt in ("%b-%y", "%B-%y", "%b %Y", "%B %Y", "%Y-%m-%d", "%m/%d/%Y",
                    "%b-%Y", "%B-%Y"):
            try:
                d = datetime.strptime(value.strip()[:10] if fmt == "%Y-%m-%d"
                                      else value.strip(), fmt)
                return date(d.year, d.month, 1)
            except ValueError:
                continue
    return None


def period_columns(ws, header_row):
    """{first-of-month date: column index} from a header row, J onwards."""
    cols = {}
    for c in range(FIRST_PERIOD_COL, ws.max_column + 1):
        m = as_month(ws.cell(header_row, c).value)
        if m and m not in cols:
            cols[m] = c
    return cols
