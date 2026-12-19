"""
Step_5_populate_forecast_by_project_v3.p
=========================================
Fills this month's and next month's numbers in the "9+3 Forecast by Project"
rollup workbook.

Changes in v3
-------------
Column W ("<this month> Fcst" / Costs) now holds this month's ACTUAL cost,
taken straight from the RECONCILED NetSuite export (Step 3): the Actual Cost
of every line whose Period Start falls in this month, all cost codes. The
forecast total for this month moved to column X.

What it writes
--------------
On the Southeast tab, for every row whose PM (column A) is PM_FILTER
("706909 Nicholas A Athanasiades") and whose project (column C) is on the
Configuration tab:

  W  this month - actual cost            RECONCILED export
       <pid>/<pid> Current Forecast Export <Month> <Year> RECONCILED.xls
  X  this month - total of all costs     project forecast workbook (Step 4)
  AE next month - total of all costs     project forecast workbook (Step 4)

"Total of all costs" is the TOTAL FOR ALL COST CODES row of the
"<Month> <Year>" tab you edit. Wrike and Work Order rows are not in it.

W / X are found from the row 1 / row 2 headers ("Nov Fcst" -> Costs, Revenue);
AE from "Dec Fcst" -> Costs. W, X and AE are the fall-backs. A project missing
one source still gets the cells the other source can fill. Other rows, other
PMs' rows and every other column are left exactly as they were.

Why the workbook is edited at XML level
---------------------------------------
The rollup has a pivot table, an external link and customXml parts that an
openpyxl load/save would damage. Only the target cells inside the Southeast
sheet XML change; every other part is copied byte for byte. Excel
recalculates everything when the file is opened.

Output: a NEW workbook beside the source, the source is never modified:
    "9+3 Forecast by Project Template 11.09.26.xlsx"
        -> "9+3 Forecast by Project 11.12.26.xlsx"   (today's date)

Usage
-----
    python Step_5_populate_forecast_by_project_v3.py
    python Step_5_populate_forecast_by_project_v3.py "path\\to\\rollup.xlsx"
"""

import os
import re
import sys
import shutil
import zipfile
from datetime import date, datetime
from xml.sax.saxutils import escape, unescape

import forecast_common as fc

fc.ensure_packages("openpyxl")

import warnings                                              # noqa: E402
warnings.filterwarnings("ignore", module="openpyxl")

from openpyxl import load_workbook                            # noqa: E402
from openpyxl.formula.translate import Translator             # noqa: E402
from openpyxl.utils import column_index_from_string, get_column_letter  # noqa: E402

import forecast_layout as fl                                  # noqa: E402

# ══════════════════════════════════════════════════════════════════════════════
#  SETTINGS
# ══════════════════════════════════════════════════════════════════════════════

TARGET_SHEET   = "Southeast"
PM_FILTER      = "706909 Nicholas A Athanasiades"
COL_PM         = 1      # A
COL_PROJECT_ID = 3      # C

# Fall-back columns when the "<Mon> Fcst" headers cannot be found.
FALLBACK_ACTUALS    = "W"     # this month, actual cost (RECONCILED export)
FALLBACK_FORECAST   = "X"     # this month, total of all costs (forecast workbook)
FALLBACK_NEXT_MONTH = "AE"    # next month, total of all costs (forecast workbook)

# Explicit rollup to start from. None = newest "*Forecast by Project*.xlsx" in
# the monthly folder (a file with "Template" in its name is preferred).
SOURCE_WORKBOOK = None

ROLLUP_RE = re.compile(r"forecast[ _]by[ _]project", re.IGNORECASE)


# ══════════════════════════════════════════════════════════════════════════════
#  ROLLUP DISCOVERY / NAMING
# ══════════════════════════════════════════════════════════════════════════════

def rollup_output_name(source=None, d=None):
    """'9+3 Forecast by Project Template 11.09.26.xlsx' -> '9+3 Forecast by Project 11.12.26.xlsx'"""
    d = d or fc.today()
    stamp = f"{d.month}.{d.day:02d}.{d.strftime('%y')}"
    if not source:
        return f"9+3 Forecast by Project {stamp}.xlsx"
    stem = os.path.splitext(os.path.basename(source))[0]
    stem = re.sub(r"[ _]*template", "", stem, flags=re.IGNORECASE)
    stem = re.sub(r"[ _]*\d{1,2}[._]\d{1,2}[._]\d{2,4}\s*$", "", stem).strip(" _")
    return f"{stem} {stamp}.xlsx"


def find_source_workbook():
    if SOURCE_WORKBOOK:
        if os.path.exists(SOURCE_WORKBOOK):
            return SOURCE_WORKBOOK
        raise FileNotFoundError(f"SOURCE_WORKBOOK not found: {SOURCE_WORKBOOK}")

    monthly = fc.monthly_dir()
    candidates = [os.path.join(monthly, f) for f in os.listdir(monthly)
                  if not f.startswith("~$") and f.lower().endswith(".xlsx")
                  and ROLLUP_RE.search(f)]
    if not candidates:
        raise FileNotFoundError(
            f'No "... Forecast by Project ....xlsx" workbook found in:\n  {monthly}\n'
            "Drop this month's rollup (e.g. '9+3 Forecast by Project Template "
            "11.09.26.xlsx') there, or set SOURCE_WORKBOOK."
        )
    templates = [c for c in candidates if "template" in os.path.basename(c).lower()]
    return max(templates or candidates, key=os.path.getmtime)


# ══════════════════════════════════════════════════════════════════════════════
#  PROJECT WORKBOOK READING
# ══════════════════════════════════════════════════════════════════════════════

def pick_data_sheet(wb):
    """Prefer the editable '<Month> <Year>' tab; fall back to Export."""
    month, year = fc.month_year()
    preferred = f"{month} {year}"
    if preferred in wb.sheetnames:
        return preferred
    for name in wb.sheetnames:
        if name.lower() not in ("export", "rates", "work orders"):
            return name
    return "Export"


def _num(v):
    if isinstance(v, bool):
        return None
    return float(v) if isinstance(v, (int, float)) else None


def month_total(ws_val, ws_f, L, col):
    """
    TOTAL FOR ALL COST CODES for one period column.

    Uses Excel's cached result when there is one. Otherwise (Step 4 output
    that Excel has not recalculated yet) it adds up the cost-code rows of
    Table 2 - Wrike and Work Order rows excluded, exactly like the formula.
    """
    cached = _num(ws_val.cell(L.grand_row, col).value)
    if cached is not None:
        return cached, ""
    total, unread = 0.0, []
    for r in L.rows_of(fl.KIND_CODE, 2):
        v = _num(ws_val.cell(r.row, col).value)
        if v is None:
            f = ws_f.cell(r.row, col).value
            if isinstance(f, str) and f.startswith("="):
                unread.append(f"{get_column_letter(col)}{r.row}")
            continue
        total += v
    note = ""
    if unread:
        note = (f"formulas without a saved result ignored at {', '.join(unread[:5])}"
                + (" ..." if len(unread) > 5 else "") +
                " - open and save the project workbook in Excel, then rerun")
    return total, note


def read_project_totals(project_id, months):
    """{month: total} for the months asked, or None if there is no workbook."""
    path = fc.forecast_path(project_id, create=False)
    if not os.path.exists(path):
        print(f"    No Step 4 workbook at {path} - skipped.")
        return None

    wb_val = load_workbook(path, data_only=True)
    wb_f   = load_workbook(path)
    sheet  = pick_data_sheet(wb_val)
    ws_val, ws_f = wb_val[sheet], wb_f[sheet]
    L    = fl.scan_layout(ws_f)
    cols = fl.period_columns(ws_f, L.header_rows[1])

    out = {}
    for m in months:
        col = cols.get(m)
        if col is None:
            print(f"    {m:%b %Y}: no column on tab '{sheet}' - written as 0")
            out[m] = 0.0
            continue
        total, note = month_total(ws_val, ws_f, L, col)
        out[m] = round(total, 2)
        if note:
            print(f"    {m:%b %Y}: {note}")
    print(f"    Tab '{sheet}': " +
          "  ".join(f"{m:%b %Y} ${v:,.2f}" for m, v in out.items()))
    return out


def read_month_actuals(project_id, month):
    """
    This month's actual cost from the RECONCILED export: the Actual Cost of
    every line whose Period Start is in *month*, all cost codes. None when
    there is no RECONCILED export.
    """
    path = fc.export_path(project_id, fc.STAGE_RECON, create=False)
    if not os.path.exists(path):
        legacy = os.path.join(fc.monthly_dir(), os.path.basename(path))
        if not os.path.exists(legacy):
            print(f"    No RECONCILED export ({os.path.basename(path)}) - actuals skipped.")
            return None
        path = legacy

    import Step_4_populate_netsuite_data_v9 as step4      # same parser as Step 4
    df = step4.parse_export(path, project_id)
    in_month = df[df["Month"] == month]
    actual = round(float(in_month["ActualCost"].sum()), 2)
    to_date = round(float(df["ActualCost"].sum()), 2)
    print(f"    Actuals   : {month:%b %Y} ${actual:,.2f}  "
          f"({len(in_month)} line(s); project to date ${to_date:,.2f})")
    return actual


# ══════════════════════════════════════════════════════════════════════════════
#  ROLLUP: locate rows and columns (read-only openpyxl pass)
# ══════════════════════════════════════════════════════════════════════════════

def _id(v):
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    return str(v).strip().upper()


def find_block_columns(ws, month):
    """
    ('Costs' column, 'Revenue' column, description) for the '<Mon> Fcst'
    block of *month*; None for anything not found.
    """
    tag = month.strftime("%b").lower()
    rx = re.compile(rf"^{tag}[a-z]*\.?\s+fcst", re.IGNORECASE)
    row1 = next(ws.iter_rows(min_row=1, max_row=1, values_only=True))
    row2 = next(ws.iter_rows(min_row=2, max_row=2, values_only=True))
    for i, v in enumerate(row1):
        if isinstance(v, str) and rx.match(v.strip()):
            costs = revenue = None
            for j in range(i, min(i + 8, len(row2))):
                h = row2[j].strip().lower() if isinstance(row2[j], str) else ""
                if h == "costs" and costs is None:
                    costs = get_column_letter(j + 1)
                elif h == "revenue" and revenue is None and costs is not None:
                    revenue = get_column_letter(j + 1)
            return costs, revenue, f"'{v.strip()}'"
    return None, None, "header not found"


def locate_targets(path, this_month, next_month):
    wb = load_workbook(path, read_only=True, data_only=True)
    if TARGET_SHEET not in wb.sheetnames:
        raise ValueError(f"sheet '{TARGET_SHEET}' not found in {os.path.basename(path)}")
    ws = wb[TARGET_SHEET]

    pm_lookup = {}
    if "Data" in wb.sheetnames:                  # A is =VLOOKUP(C, Data!B:D, 3)
        for row in wb["Data"].iter_rows(min_row=2, values_only=True):
            if len(row) > 3 and row[1] is not None:
                pm_lookup[_id(row[1])] = str(row[3] or "").strip()

    costs_now, revenue_now, how_now = find_block_columns(ws, this_month)
    costs_next, _, how_next = find_block_columns(ws, next_month)
    cols = {
        "actuals":  (costs_now or FALLBACK_ACTUALS,
                     f"{how_now} / Costs" if costs_now else "fall-back"),
        "forecast": (revenue_now or FALLBACK_FORECAST,
                     f"{how_now} / Revenue" if revenue_now else "fall-back"),
        "next":     (costs_next or FALLBACK_NEXT_MONTH,
                     f"{how_next} / Costs" if costs_next else "fall-back"),
    }

    rows = []
    for r, row in enumerate(ws.iter_rows(min_row=1, values_only=True), start=1):
        if r < 3 or len(row) < COL_PROJECT_ID:
            continue
        pid = _id(row[COL_PROJECT_ID - 1])
        if not pid:
            continue
        pm = row[COL_PM - 1]
        pm = str(pm).strip() if isinstance(pm, str) and not pm.startswith("#") else \
            pm_lookup.get(pid, "")
        if pm.upper() == PM_FILTER.upper():
            rows.append((r, pid))
    wb.close()
    return rows, cols


# ══════════════════════════════════════════════════════════════════════════════
#  XML-LEVEL CELL WRITER  (keeps pivot tables, links, customXml intact)
# ══════════════════════════════════════════════════════════════════════════════

def _sheet_part(z, sheet_name):
    wb_xml = z.read("xl/workbook.xml").decode("utf-8")
    rels = z.read("xl/_rels/workbook.xml.rels").decode("utf-8")
    m = None
    for tag in re.findall(r"<sheet\b[^>]*/>", wb_xml):
        if re.search(r'\bname="%s"' % re.escape(escape(sheet_name, {'"': "&quot;"})), tag):
            m = tag
            break
    if not m:
        raise ValueError(f"sheet '{sheet_name}' not in workbook.xml")
    rid = re.search(r'r:id="([^"]+)"', m).group(1)
    for rel in re.findall(r"<Relationship\b[^>]*/?>", rels):
        if re.search(r'\bId="%s"' % re.escape(rid), rel):
            target = re.search(r'\bTarget="([^"]+)"', rel).group(1)
            return target.lstrip("/") if target.startswith("/") else "xl/" + target
    raise ValueError(f"relationship {rid} not found")


_CELL_RE = r'<c\b(?=[^>]*\br="{ref}")[^>]*?(?:/>|>.*?</c>)'


def _expand_shared(xml, si):
    """Replace shared formula group *si* with explicit formulas on every cell."""
    cell_rx = re.compile(
        r'<c\b[^>]*(?<!/)>(?:(?!</c>|<c\b).)*?<f\b[^>]*\bsi="%s"[^>]*?(?:/>|>.*?</f>)'
        r'(?:(?!</c>|<c\b).)*?</c>' % si, re.S)
    f_rx = re.compile(r'<f\b[^>]*\bsi="%s"[^>]*?(?:/>|>(.*?)</f>)' % si, re.S)

    origin = text = None
    for m in cell_rx.finditer(xml):
        fm = f_rx.search(m.group(0))
        if fm and fm.group(1):                       # the master carries the text
            origin = re.search(r'\br="([A-Z]+\d+)"', m.group(0)).group(1)
            text = unescape(fm.group(1))
            break
    if origin is None:
        return xml

    def repl(m):
        cell = m.group(0)
        ref = re.search(r'\br="([A-Z]+\d+)"', cell).group(1)
        formula = text if ref == origin else \
            Translator("=" + text, origin=origin).translate_formula(ref)[1:]
        return f_rx.sub(lambda _m: "<f>%s</f>" % escape(formula), cell, count=1)

    return cell_rx.sub(repl, xml)


def _set_cell(xml, ref, value):
    """Write a number into *ref*, keeping its style. Inserts the cell if missing."""
    m = re.search(_CELL_RE.format(ref=ref), xml, re.S)
    v = repr(round(float(value), 2))
    if m:
        cell = m.group(0)
        sm = re.search(r'\bs="(\d+)"', cell.split(">", 1)[0])
        style = f' s="{sm.group(1)}"' if sm else ""
        return xml[:m.start()] + f'<c r="{ref}"{style}><v>{v}</v></c>' + xml[m.end():]

    col, row = re.match(r"([A-Z]+)(\d+)", ref).groups()
    cidx = column_index_from_string(col)
    rm = re.search(r'<row\b[^>]*\br="%s"[^>]*?(?:/>|>.*?</row>)' % row, xml, re.S)
    new_cell = f'<c r="{ref}"><v>{v}</v></c>'
    if not rm:
        raise ValueError(f"row {row} not found on the sheet")
    row_xml = rm.group(0)
    if row_xml.endswith("/>"):
        row_xml = row_xml[:-2] + ">" + new_cell + "</row>"
    else:
        pos = None
        for cm in re.finditer(r'<c\b[^>]*\br="([A-Z]+)\d+"', row_xml):
            if column_index_from_string(cm.group(1)) > cidx:
                pos = cm.start()
                break
        if pos is None:
            pos = row_xml.rindex("</row>")
        row_xml = row_xml[:pos] + new_cell + row_xml[pos:]
    return xml[:rm.start()] + row_xml + xml[rm.end():]


def patch_workbook(src, dst, sheet_name, values):
    """Copy *src* to *dst*, writing {cell ref: number} into *sheet_name*."""
    with zipfile.ZipFile(src) as z:
        part = _sheet_part(z, sheet_name)
        xml = z.read(part).decode("utf-8")

        # Any shared-formula group touching a target is made explicit first,
        # so replacing one cell can never orphan the others.
        for ref in values:
            m = re.search(_CELL_RE.format(ref=ref), xml, re.S)
            if m:
                si = re.search(r'<f\b[^>]*\bt="shared"[^>]*\bsi="(\d+)"', m.group(0)) or \
                     re.search(r'<f\b[^>]*\bsi="(\d+)"[^>]*\bt="shared"', m.group(0))
                if si:
                    xml = _expand_shared(xml, si.group(1))
        for ref, val in values.items():
            xml = _set_cell(xml, ref, val)

        tmp = dst + ".tmp"
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as out:
            for item in z.infolist():
                name = item.filename
                if name == "xl/calcChain.xml":
                    continue                              # Excel rebuilds it
                data = z.read(name)
                if name == part:
                    data = xml.encode("utf-8")
                elif name == "xl/workbook.xml":
                    t = data.decode("utf-8")
                    if "fullCalcOnLoad" not in t:
                        t = re.sub(r"<calcPr\b", '<calcPr fullCalcOnLoad="1"', t, count=1)
                    data = t.encode("utf-8")
                elif name == "xl/_rels/workbook.xml.rels":
                    t = data.decode("utf-8")
                    t = re.sub(r"<Relationship\b[^>]*calcChain[^>]*/>", "", t)
                    data = t.encode("utf-8")
                elif name == "[Content_Types].xml":
                    t = data.decode("utf-8")
                    t = re.sub(r"<Override\b[^>]*calcChain[^>]*/>", "", t)
                    data = t.encode("utf-8")
                out.writestr(item, data)
    os.replace(tmp, dst)


# ══════════════════════════════════════════════════════════════════════════════
#  MAIN
# ══════════════════════════════════════════════════════════════════════════════

def main(source=None, output=None):
    fc.banner("Step 5 - Populate 9+3 Forecast by Project")
    fc.reset_browser_state("Step 5")

    this_month = fc.first_of_month()
    next_month = fc.add_months(this_month, 1)

    source = source or find_source_workbook()
    output = output or os.path.join(os.path.dirname(source), rollup_output_name(source))
    if os.path.abspath(source) == os.path.abspath(output):
        raise ValueError("Source and output are the same file - rename the source.")

    rows, cols = locate_targets(source, this_month, next_month)
    col_act, col_fc, col_next = (cols[k][0] for k in ("actuals", "forecast", "next"))

    print(f"  Source    : {os.path.basename(source)}")
    print(f"  Output    : {os.path.basename(output)}")
    print(f"  Sheet     : {TARGET_SHEET}   PM: {PM_FILTER}")
    print(f"  {col_act:>3} : {this_month:%b %Y} actual cost       "
          f"<- RECONCILED export     ({cols['actuals'][1]})")
    print(f"  {col_fc:>3} : {this_month:%b %Y} total of all costs <- forecast workbook  "
          f"({cols['forecast'][1]})")
    print(f"  {col_next:>3} : {next_month:%b %Y} total of all costs <- forecast workbook  "
          f"({cols['next'][1]})")
    print(f"  Rows for this PM: {len(rows)}\n" + "-" * 66)

    configured = {_id(p["id"]) for p in fc.load_config()}
    values, written, skipped, not_configured = {}, [], [], []
    no_actuals, no_forecast = [], []
    for r, pid in rows:
        if pid not in configured:
            not_configured.append(pid)
            continue
        print(f"\n[{pid}]  row {r}")

        try:
            actual = read_month_actuals(pid, this_month)
        except Exception as exc:                              # noqa: BLE001
            print(f"    ERROR reading RECONCILED export: {exc}")
            actual = None
        try:
            totals = read_project_totals(pid, [this_month, next_month])
        except Exception as exc:                              # noqa: BLE001
            print(f"    ERROR reading workbook: {exc}")
            totals = None

        if actual is not None:
            values[f"{col_act}{r}"] = actual
        else:
            no_actuals.append(pid)
        if totals is not None:
            values[f"{col_fc}{r}"] = totals[this_month]
            values[f"{col_next}{r}"] = totals[next_month]
        else:
            no_forecast.append(pid)

        if actual is None and totals is None:
            skipped.append(pid)
        else:
            written.append(pid)

    if not values:
        print("\nNothing to write - no RECONCILED exports or project workbooks could be read.")
        return 0, len(rows)

    try:
        patch_workbook(source, output, TARGET_SHEET, values)
    except PermissionError:
        print(f"\nERROR: {os.path.basename(output)} is open in Excel - close it and retry.")
        return 0, len(rows)

    # Read back what was written.
    wb = load_workbook(output, read_only=True)
    ws = wb[TARGET_SHEET]
    bad = [ref for ref, v in values.items() if round(float(ws[ref].value or 0), 2) != round(v, 2)]
    wb.close()

    print("\n" + "=" * 66)
    print("  Step 5 complete.")
    print(f"    Projects written : {len(written)}  ({col_act} = {this_month:%b} actuals, "
          f"{col_fc} = {this_month:%b} forecast, {col_next} = {next_month:%b} forecast)")
    partial_a = [p for p in no_actuals if p not in skipped]
    partial_f = [p for p in no_forecast if p not in skipped]
    if partial_a:
        print(f"    No RECONCILED export, {col_act} left as it was: {', '.join(partial_a)}")
    if partial_f:
        print(f"    No forecast workbook, {col_fc}/{col_next} left as they were: "
              f"{', '.join(partial_f)}")
    if skipped:
        print(f"    Nothing to read ({len(skipped)}) : {', '.join(skipped)}  - left as they were")
    if not_configured:
        print(f"    Not on the Configuration tab ({len(not_configured)}): "
              f"{', '.join(not_configured)}  - left as they were")
    if bad:
        print(f"    WARNING: read-back mismatch at {', '.join(bad)}")
    print(f"    Saved: {output}")
    print("    Excel recalculates every formula when the file is opened.")
    print("=" * 66)
    return len(written), len(skipped)


if __name__ == "__main__":
    src = sys.argv[1] if len(sys.argv) > 1 else None
    main(source=src)
