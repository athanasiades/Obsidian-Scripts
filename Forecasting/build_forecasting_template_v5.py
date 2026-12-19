"""
build_forecasting_template_v5.py
================================
One-off builder: turns Forecasting_Template_v4.xlsx into Forecasting_Template_v5.xlsx.

    python build_forecasting_template_v5.py [v4 path] [v5 path]

Changes made to the Export tab
------------------------------
3.a  Column H is  =D-I  (Budget minus Total) on every detail row; was =F-I.
     Column G is  =F-E  to match what Step 4 has always written.
3.b  Labor dollars group gains C09 and C10. MAT gains C39. Travel gains C49.
     Every section total and the grand total include the new rows.
3.c  Labor hours group (Table 1): a "<desc> - Wrike" row under every cost code.
3.f  Labor dollars group (Table 2): a "<desc> - Wrike" row under every cost code
     (Step 4 fills it with Wrike hours x blended rate).
3.d  MAT group: "Work Orders - Recognized" and "Work Orders - Pending" under
     every cost code.
3.e  Wrike and Work Order rows are NOT in any total. Each has its own
     =SUM(J:AK) in column I.

Row types are identified by text, which Step 4 and Step 5 rely on:
    column C  = cost code (C01 ...), "Total", or "TOTAL FOR ALL COST CODES"
    column B  contains "Wrike"        -> Wrike row
    column B  starts "Work Orders"    -> Work Order row ("Pending" -> pending)
"""

import os
import re
import sys
from copy import copy

from openpyxl import load_workbook
from openpyxl.styles import PatternFill, Font
from openpyxl.utils import get_column_letter

HERE = os.path.dirname(os.path.abspath(__file__))

WRIKE_FILL = PatternFill("solid", fgColor="FCE4D6")   # light orange
WO_FILL    = PatternFill("solid", fgColor="E2EFDA")   # light green

HOURS_FMT   = "0.00"
DOLLARS_FMT = '_("$"* #,##0.00_);_("$"* \\(#,##0.00\\);_("$"* "-"??_);_(@_)'

FIRST_PERIOD_COL = 10      # J
LAST_PERIOD_COL  = 37      # AK (template width)
LAST_COL_STYLED  = 43      # AQ (billing block width)

CELL_RE = re.compile(r"(\$?)([A-Z]{1,3})(\$?)(\d+)(?![\d(])")


def remap_formula(formula, rowmap):
    """Move every row reference in *formula* through *rowmap* (old -> new)."""
    def sub(m):
        d1, col, d2, row = m.groups()
        new = rowmap.get(int(row), int(row))
        return f"{d1}{col}{d2}{new}"
    return CELL_RE.sub(sub, formula)


def build_plan(ws):
    """
    Return a list of new rows: dicts with
        src   : old row to copy styles/values from
        kind  : copy | code | wrike | wo_rec | wo_pend | total | grand | blank
        code  : cost code for new rows
        label : column B text for new rows
        new   : True when the row did not exist in v4
    """
    plan = []

    def add(src, kind, code=None, label=None, new=False):
        plan.append(dict(src=src, kind=kind, code=code, label=label, new=new))

    # Rows 1-2: title + header
    add(1, "copy"); add(2, "copy")
    # Table 1 hours: C01..C08 each followed by a Wrike row
    for r in range(3, 11):
        add(r, "code")
        add(r, "wrike", code=ws.cell(r, 3).value,
            label=f"{ws.cell(r, 2).value} - Wrike", new=True)
    add(11, "total")
    add(12, "copy"); add(13, "copy"); add(14, "copy")
    # Table 2 labor dollars: C01..C08 + C09, C10, each followed by Wrike $
    for r in range(15, 23):
        add(r, "code")
        add(r, "wrike", code=ws.cell(r, 3).value,
            label=f"{ws.cell(r, 2).value} - Wrike", new=True)
    for code in ("C09", "C10"):
        add(22, "code", code=code, label=None, new=True)
        add(22, "wrike", code=code, label="Wrike", new=True)
    add(23, "total")
    # MAT: each line followed by two Work Order rows; C39 added
    for r in range(24, 33):
        add(r, "code")
        add(r, "wo_rec",  code=ws.cell(r, 3).value, label="Work Orders - Recognized", new=True)
        add(r, "wo_pend", code=ws.cell(r, 3).value, label="Work Orders - Pending",    new=True)
    add(32, "code", code="C39", label=None, new=True)
    add(32, "wo_rec",  code="C39", label="Work Orders - Recognized", new=True)
    add(32, "wo_pend", code="C39", label="Work Orders - Pending",    new=True)
    add(33, "total")
    # Travel / ODC: C41..C46 + C49
    for r in range(34, 40):
        add(r, "code")
    add(39, "code", code="C49", label=None, new=True)
    add(40, "total")
    # Other
    add(41, "code"); add(42, "code"); add(43, "total")
    add(44, "grand")
    # Trailing block copied as-is (formulas remapped)
    for r in range(45, ws.max_row + 1):
        add(r, "copy")
    return plan


def main(src=None, dst=None):
    src = src or os.path.join(HERE, "Forecasting_Template_v4.xlsx")
    dst = dst or os.path.join(HERE, "Forecasting_Template_v5.xlsx")

    wb = load_workbook(src)
    old = wb["Export"]
    plan = build_plan(old)

    # old row -> new row (first occurrence of each original row)
    rowmap = {}
    for i, p in enumerate(plan, start=1):
        p["row"] = i
        if not p["new"] and p["src"] not in rowmap:
            rowmap[p["src"]] = i

    new = wb.create_sheet("Export_v5")
    max_col = max(old.max_column, LAST_COL_STYLED)

    # Column widths, sheet view
    for key, dim in old.column_dimensions.items():
        new.column_dimensions[key].width = dim.width
    new.column_dimensions["B"].width = max(old.column_dimensions["B"].width or 10, 26)
    new.sheet_view.zoomScale = old.sheet_view.zoomScale

    # ── Copy cells ────────────────────────────────────────────────────────────
    for p in plan:
        r_new, r_src = p["row"], p["src"]
        if old.row_dimensions[r_src].height and not p["new"]:
            new.row_dimensions[r_new].height = old.row_dimensions[r_src].height
        for c in range(1, max_col + 1):
            s = old.cell(r_src, c)
            t = new.cell(r_new, c)
            if s.has_style:
                t._style = copy(s._style)
            if p["new"]:
                continue                       # styles only; values set below
            v = s.value
            if isinstance(v, str) and v.startswith("="):
                v = remap_formula(v, rowmap)
            t.value = v

        if p["new"]:
            new.cell(r_new, 2).value = p["label"]
            new.cell(r_new, 3).value = p["code"]

    # ── Section merges in column A (old merges A3:A10, A15:A22, ...) ──────────
    sections = []      # (label_row_old, first_new, last_new)
    for rng in old.merged_cells.ranges:
        if rng.min_col == 1 and rng.max_col == 1:
            sections.append((rng.min_row, rng.max_row))
    for lo, hi in sections:
        rows = [p["row"] for p in plan if lo <= p["src"] <= hi and p["kind"] != "copy"]
        first, last = min(rows), max(rows)
        new.merge_cells(start_row=first, start_column=1, end_row=last, end_column=1)
        new.cell(first, 1).value = old.cell(lo, 1).value
        new.cell(first, 1)._style = copy(old.cell(lo, 1)._style)

    # ── Formulas ──────────────────────────────────────────────────────────────
    last_p = get_column_letter(LAST_PERIOD_COL)
    current = []          # code rows in the current section
    t2_section_totals = []
    in_table2 = False

    for p in plan:
        r, kind = p["row"], p["kind"]
        if p["src"] == 14:
            in_table2 = True
        is_hours = not in_table2

        if kind == "code":
            current.append(r)
            new.cell(r, 7).value = f"=F{r}-E{r}"
            new.cell(r, 8).value = f"=D{r}-I{r}"          # 3.a
            new.cell(r, 9).value = f"=SUM(J{r}:{last_p}{r})"
            fmt = HOURS_FMT if is_hours else DOLLARS_FMT
            for c in range(4, LAST_PERIOD_COL + 1):
                new.cell(r, c).number_format = fmt

        elif kind in ("wrike", "wo_rec", "wo_pend"):
            fill = WRIKE_FILL if kind == "wrike" else WO_FILL
            for c in range(2, LAST_PERIOD_COL + 1):
                cell = new.cell(r, c)
                cell.fill = fill
                if c >= 4:
                    cell.value = None
            if kind == "wo_pend":
                f = copy(new.cell(r, 2).font); f = Font(name=f.name, size=f.size, italic=True)
                new.cell(r, 2).font = f
            new.cell(r, 9).value = f"=SUM(J{r}:{last_p}{r})"   # 3.e
            fmt = HOURS_FMT if (kind == "wrike" and is_hours) else DOLLARS_FMT
            for c in range(4, LAST_PERIOD_COL + 1):
                new.cell(r, c).number_format = fmt

        elif kind == "total":
            for c in range(4, LAST_PERIOD_COL + 1):
                cl = get_column_letter(c)
                new.cell(r, c).value = "=SUM(" + ",".join(f"{cl}{x}" for x in current) + ")"
            if in_table2:
                t2_section_totals.append(r)
            current = []

        elif kind == "grand":
            for c in range(4, LAST_PERIOD_COL + 1):
                cl = get_column_letter(c)
                new.cell(r, c).value = "=" + "+".join(f"{cl}{x}" for x in reversed(t2_section_totals))

    # Reference cells under the grand total (v4: I45 = I41, F46 = F44)
    c51_row = next(p["row"] for p in plan if p["kind"] == "code" and p["src"] == 41)
    grand_row = next(p["row"] for p in plan if p["kind"] == "grand")
    for p in plan:
        if p["src"] == 45 and p["kind"] == "copy":
            new.cell(p["row"], 9).value = f"=I{c51_row}"
        if p["src"] == 46 and p["kind"] == "copy":
            new.cell(p["row"], 6).value = f"=F{grand_row}"

    # Replace the old sheet
    title_idx = wb.sheetnames.index("Export")
    del wb["Export"]
    new.title = "Export"
    wb.move_sheet(new, offset=title_idx - wb.sheetnames.index("Export"))
    wb.active = 0

    wb.save(dst)
    print(f"Saved {dst}")
    for p in plan:
        if p["kind"] in ("total", "grand"):
            print(f"  row {p['row']:>3}  {p['kind']:<6} (was {p['src']})")
    return dst


if __name__ == "__main__":
    main(*(sys.argv[1:3]))
