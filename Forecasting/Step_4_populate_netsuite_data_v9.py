"""
Step_4_populate_netsuite_data_v9.py
===================================
Builds one forecasting workbook per project from the RECONCILED NetSuite
export produced by Step 3, on Forecasting_Template_v5.

Changes in v9
-------------
1. Template v5. Rows are found by their labels (forecast_layout.py), not by
   fixed numbers, so the added rows cannot shift data into the wrong place.
2. Column H is  =D-I  (Budget minus Total) on every cost-code row (was F-I).
3. New cost codes: C09, C10 (labor $), C39 (MAT), C49 (Travel). All section
   totals and the grand total include them.
4. Wrike rows
     Table 1 (hours)   "<desc> - Wrike": Wrike hours for that cost code per
                       month, read live from Wrike (wrike_hours.py, read-only).
     Table 2 (dollars) "<desc> - Wrike": Wrike hours x blended rate, as
                       formulas against the Rates tab
                       (=J4*Rates!$B$3). C09/C10 have no hours row in
                       Table 1, so their formula carries the hours
                       (=12.5*Rates!$B$11).
5. Work Order rows (MAT): "Work Orders - Recognized" and "Work Orders -
   Pending", from the PO monitoring export downloaded by Step 3b
   (work_orders.py has the revenue rule). Every PO line and how it was treated
   is listed on the "Work Orders" tab.
6. Wrike and Work Order rows are never part of a total; each has its own
   =SUM in column I.
7. Rates tab: blended rate per labor cost code, read from
   "Copy of Blended Labor Rates_AI_6.1.26.xlsx" beside the scripts
   (column C = cost code, column B = rate; several rates for one code are
   averaged). Missing rates are left blank for you to type in.
8. --wrike-only refreshes just the Wrike rows of workbooks already built,
   on every tab, leaving everything else as it is (a backup is saved first).
9. Browser profiles and caches are deleted before the step runs.

Earlier changes (v5 - v8): staged RECONCILED exports in per-project folders,
G = F-E, two-decimal formats, locked Export tab, red-on-change month tab,
format sniffing and header-name column mapping.

Usage
-----
    python Step_4_populate_netsuite_data_v9.py                  # all projects
    python Step_4_populate_netsuite_data_v9.py somefile.xls     # one export
    python Step_4_populate_netsuite_data_v9.py --wrike-only     # refresh Wrike rows
    python Step_4_populate_netsuite_data_v9.py --wrike-only P2501909 P2502123
    python Step_4_populate_netsuite_data_v9.py --inspect        # look at exports
    add --no-wrike or --no-work-orders to build without that source
"""

import glob
import os
import re
import sys
import shutil
from datetime import date, datetime

import forecast_common as fc

fc.ensure_packages("pandas", "openpyxl")

import warnings                                              # noqa: E402
warnings.filterwarnings(
    "ignore", message="Workbook contains no default style", module="openpyxl"
)

import pandas as pd                                          # noqa: E402
from openpyxl import load_workbook                            # noqa: E402
from openpyxl.comments import Comment                         # noqa: E402
from openpyxl.styles import PatternFill, Protection, Font, Alignment  # noqa: E402
from openpyxl.formatting.rule import FormulaRule              # noqa: E402
from openpyxl.utils import get_column_letter                  # noqa: E402

import export_reader as er                                    # noqa: E402
import forecast_layout as fl                                  # noqa: E402
import work_orders as wo                                      # noqa: E402

# ── Constants ─────────────────────────────────────────────────────────────────
SCRIPT_DIR  = fc.SCRIPT_DIR
TODAY       = fc.today()
MONTHLY_DIR = fc.monthly_dir()

REQUIRED_STAGE = fc.STAGE_RECON

HOURS_FORMAT   = "#,##0.00"
DOLLARS_FORMAT = '"$"#,##0.00'

GREY_FILL  = PatternFill("solid", fgColor="BFBFBF")
RED_FILL   = PatternFill("solid", fgColor="FF0000")
WRIKE_FILL = PatternFill("solid", fgColor="FCE4D6")      # same as template v5
WO_FILL    = PatternFill("solid", fgColor="E2EFDA")

SHEET_PASSWORD = "protected"

RATES_SHEET = "Rates"
WO_SHEET    = "Work Orders"

# Blended labor rates workbook, beside the scripts.
RATES_GLOB     = "*Blended Labor Rates*.xlsx"
RATES_CODE_COL = 3          # C
RATES_RATE_COL = 2          # B

FIRST_COL = fl.FIRST_PERIOD_COL

XCOLS = ["ID", "ProjectID", "CostCategory", "CostCode", "Parent", "Skills",
         "SkillsDetails", "ProjectTask", "TaskStart", "TaskEnd", "PeriodStart",
         "BaselineHrs", "BaselineRate", "BaselineCost", "ForecastHrs",
         "ForecastRate", "ForecastCost", "ActualHrs", "ActualCost",
         "MatchActuals", "RemainingCost"]

# NetSuite's .xlsx export uses display labels ("Project #") rather than the
# internal field names the old SpreadsheetML export carried. Columns are
# matched on these, so a reordered or extra column cannot silently shift the
# data sideways. Comparison ignores case, spaces and punctuation.
HEADER_SYNONYMS = {
    "ID":            ["id", "internalid", "lineid"],
    "ProjectID":     ["project", "projectid", "projectno", "projectnumber",
                      "projectcode", "job", "jobid"],
    "CostCategory":  ["costcategory", "category"],
    "CostCode":      ["costcode", "code"],
    "Parent":        ["parent", "parentproject"],
    "Skills":        ["skills", "skill"],
    "SkillsDetails": ["skillsdetails", "skilldetails", "skillsdetail"],
    "ProjectTask":   ["projecttask", "task", "taskname"],
    "TaskStart":     ["taskstart", "startdate", "taskstartdate"],
    "TaskEnd":       ["taskend", "enddate", "taskenddate"],
    "PeriodStart":   ["periodstart", "period", "postingperiod",
                      "periodstartdate"],
    "BaselineHrs":   ["baselinehrs", "baselinehours", "budgethrs",
                      "budgethours", "baselinequantity"],
    "BaselineRate":  ["baselinerate", "budgetrate"],
    "BaselineCost":  ["baselinecost", "budgetcost", "budget"],
    "ForecastHrs":   ["forecasthrs", "forecasthours", "eachrs", "eachours"],
    "ForecastRate":  ["forecastrate", "eacrate"],
    "ForecastCost":  ["forecastcost", "eaccost", "eac", "forecast"],
    "ActualHrs":     ["actualhrs", "actualhours"],
    "ActualCost":    ["actualcost", "actuals", "actual"],
    "MatchActuals":  ["matchactuals", "matchactual"],
    "RemainingCost": ["remainingcost", "remaining", "etc", "etccost"],
}


def normalise_header(value):
    """'Project #' -> 'project';  'Baseline Hrs.' -> 'baselinehrs'."""
    if value is None:
        return ""
    return re.sub(r"[^a-z0-9]", "", str(value).strip().lower())


def find_header_row(rows, search_depth=10):
    """
    Index of the row that looks like a header.

    Some exports carry a title or blank line first, so the header is not
    always row 0. The row matching the most known column names wins.
    """
    best_idx, best_score = 0, 0
    wanted = {n for names in HEADER_SYNONYMS.values() for n in names}

    for idx, row in enumerate(rows[:search_depth]):
        score = sum(1 for cell in row if normalise_header(cell) in wanted)
        if score > best_score:
            best_idx, best_score = idx, score

    return best_idx, best_score


def map_columns(header_row):
    """
    Map canonical column name -> index in the export, by header text.

    Returns (mapping, matched_count). Callers fall back to positional order
    when too few columns are recognised.
    """
    seen = {}
    for idx, cell in enumerate(header_row):
        key = normalise_header(cell)
        if key and key not in seen:
            seen[key] = idx

    mapping = {}
    for canonical, names in HEADER_SYNONYMS.items():
        for name in names:
            if name in seen:
                mapping[canonical] = seen[name]
                break

    return mapping, len(mapping)




# ── Discovery helpers ─────────────────────────────────────────────────────────

def find_export_files(explicit=None):
    """
    Return a list of (filepath, info-dict) for every RECONCILED export.

    Without *explicit*, walks <monthly dir>/<project id>/ for each project on
    the Configuration tab. Legacy flat-folder exports in the monthly directory
    are also picked up so older months still process.
    """
    if explicit:
        path = os.path.abspath(explicit)
        info = fc.parse_export_name(os.path.basename(path))
        if not info:
            return []
        return [(path, info)]

    configured = fc.project_ids()
    results = []

    for pid in configured:
        pdir = fc.project_dir(pid, create=False)
        if not os.path.isdir(pdir):
            continue
        for fname in sorted(os.listdir(pdir)):
            info = fc.parse_export_name(fname)
            if info and info["stage"] == REQUIRED_STAGE:
                results.append((os.path.join(pdir, fname), info))

    # Legacy: exports sitting directly in the monthly folder.
    if os.path.isdir(MONTHLY_DIR):
        for fname in sorted(os.listdir(MONTHLY_DIR)):
            info = fc.parse_export_name(fname)
            if (info and info["stage"] == REQUIRED_STAGE
                    and info["project_id"] in configured):
                results.append((os.path.join(MONTHLY_DIR, fname), info))

    return results



# ── Export parsing & aggregation ──────────────────────────────────────────────

def parse_export(filepath, project_id):
    """Read a NetSuite export in whatever format it arrived in."""
    rows, fmt = er.read_rows(filepath, min_width=len(XCOLS))

    hdr_idx, hdr_score = find_header_row(rows)
    header  = rows[hdr_idx]
    data    = rows[hdr_idx + 1:]
    mapping, matched = map_columns(header)

    if matched >= 8:
        # Match by header text - safe against reordered or extra columns.
        table = {}
        for canonical in XCOLS:
            col = mapping.get(canonical)
            table[canonical] = ([row[col] if col < len(row) else None
                                 for row in data]
                                if col is not None else [None] * len(data))
        df = pd.DataFrame(table, columns=XCOLS)
        how = f"by header ({matched}/{len(XCOLS)} columns matched)"
    else:
        # Unrecognised headers: fall back to the original positional order.
        df = pd.DataFrame([row[:len(XCOLS)] for row in data], columns=XCOLS)
        how = f"by position (only {matched} headers recognised)"

    print(f"  Format    : {fmt}, {len(data)} data rows, mapped {how}")

    missing = [c for c in ("ProjectID", "CostCode", "PeriodStart",
                           "ForecastCost") if mapping.get(c) is None]
    if matched >= 8 and missing:
        print(f"  WARNING   : columns not found in the export: "
              f"{', '.join(missing)}")

    # Project IDs can be numeric in NetSuite and read back as ints or floats,
    # so compare as trimmed strings rather than by identity.
    def as_id(value):
        if value is None:
            return ""
        if isinstance(value, float) and value.is_integer():
            value = int(value)
        return str(value).strip()

    df["ProjectID"] = df["ProjectID"].map(as_id)
    df = df[df["ProjectID"] == as_id(project_id)].copy()

    if df.empty:
        raise ValueError(
            f"No rows for project {project_id} in this export (format {fmt}, "
            f"mapped {how}). Check the export really is for this project."
        )

    for col in ["BaselineHrs", "BaselineCost", "ForecastHrs", "ForecastCost",
                "ActualHrs", "ActualCost"]:
        df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0)

    df["PeriodDT"] = pd.to_datetime(
        df["PeriodStart"].astype(str).str[:10], errors="coerce"
    )
    df["Month"] = df["PeriodDT"].map(
        lambda t: date(t.year, t.month, 1) if pd.notna(t) else None)
    return df


def inspect_exports():
    """Report what each RECONCILED export actually is, without processing it."""
    fc.banner("Step 4 - export inspection")
    files = find_export_files(None)
    if not files:
        print(f"No {REQUIRED_STAGE} exports found under {MONTHLY_DIR}")
        return

    for path, info in files:
        name = os.path.basename(path)
        try:
            size = os.path.getsize(path)
            with open(path, "rb") as fh:
                head = fh.read(160)
            fmt = er.sniff_format(head) if size else "empty"
            print(f"\n  {name}")
            print(f"    size   : {size:,} bytes")
            print(f"    format : {fmt}")
            print(f"    bytes  : {head[:80]!r}")
            if size:
                rows, _ = er.read_rows(path, min_width=len(XCOLS))
                hdr_idx, _ = find_header_row(rows)
                header = [c for c in rows[hdr_idx] if c is not None]
                mapping, matched = map_columns(rows[hdr_idx])
                print(f"    rows   : {len(rows) - hdr_idx - 1} data rows "
                      f"(header on row {hdr_idx + 1})")
                print(f"    header : {header}")
                print(f"    mapped : {matched}/{len(XCOLS)} columns by name")
                missing = [c for c in XCOLS if c not in mapping]
                if missing:
                    print(f"    UNMAPPED: {', '.join(missing)}")
        except Exception as exc:                              # noqa: BLE001
            print(f"    READ FAILED: {exc}")


def aggregate(df):
    """Build all aggregation series needed to populate the template."""
    # Budget hours are deduplicated per task+cost code so a task spread across
    # several periods does not have its baseline counted once per period.
    base = df.drop_duplicates(subset=["ProjectTask", "CostCode"])
    return {
        "budget_hrs":  base.groupby("CostCode")["BaselineHrs"].sum(),
        "budget_cost": base.groupby("CostCode")["BaselineCost"].sum(),
        "actual_hrs":  df.groupby("CostCode")["ActualHrs"].sum(),
        "actual_cost": df.groupby("CostCode")["ActualCost"].sum(),
        "eac_hrs":     df.groupby("CostCode")["ForecastHrs"].sum(),
        "eac_cost":    df.groupby("CostCode")["ForecastCost"].sum(),
        "period_hrs":  df.groupby(["CostCode", "Month"])["ForecastHrs"].sum(),
        "period_cost": df.groupby(["CostCode", "Month"])["ForecastCost"].sum(),
    }


def get_val(series, key):
    try:
        return float(series.get(key, 0))
    except Exception:                                        # noqa: BLE001
        return 0.0


def is_yellow(cell):
    """True when the cell carries the formula-fill colour used in the template."""
    try:
        return cell.fill and cell.fill.fgColor and cell.fill.fgColor.rgb == "FFFFFF00"
    except Exception:                                        # noqa: BLE001
        return False


# ── Template ──────────────────────────────────────────────────────────────────

def find_template():
    """The highest-versioned 'Forecasting Template v<N>.xlsx' beside the scripts."""
    found = []
    for fname in os.listdir(SCRIPT_DIR):
        if (re.match(r"forecasting.temp", fname, re.IGNORECASE)
                and fname.lower().endswith(".xlsx") and not fname.startswith("~$")):
            m = re.search(r"v(\d+)", fname, re.IGNORECASE)
            found.append((int(m.group(1)) if m else 0, fname))
    if not found:
        raise FileNotFoundError(
            f"No Forecasting Template .xlsx found in:\n  {SCRIPT_DIR}\n"
            'Expected a file whose name starts with "Forecasting Temp...".'
        )
    return os.path.join(SCRIPT_DIR, max(found)[1])


# ── Blended rates ─────────────────────────────────────────────────────────────

def _rate_value(v):
    try:
        return float(str(v).replace("$", "").replace(",", "").strip())
    except (TypeError, ValueError):
        return None


def load_blended_rates():
    """
    {cost code: (rate, note)} from the blended labor rates workbook
    (column C = cost code, column B = rate). Several rates for one cost code
    are averaged. Falls back to the Rates tab of the MCJ capture workbook
    (A = code, C = rate) when the blended file is not there.
    """
    collected, source = {}, None

    files = [f for f in glob.glob(os.path.join(SCRIPT_DIR, RATES_GLOB))
             if not os.path.basename(f).startswith("~$")]
    if files:
        path = max(files, key=os.path.getmtime)
        source = os.path.basename(path)
        wb = load_workbook(path, read_only=True, data_only=True)
        for ws in wb.worksheets:
            for row in ws.iter_rows(values_only=True):
                if len(row) < max(RATES_CODE_COL, RATES_RATE_COL):
                    continue
                code = str(row[RATES_CODE_COL - 1] or "").strip().upper()[:3]
                rate = _rate_value(row[RATES_RATE_COL - 1])
                if fl.CODE_RE.match(code) and rate is not None:
                    collected.setdefault(code, []).append(rate)
        wb.close()
        if not collected:
            print(f"  WARNING  : no cost code / rate pairs in columns C / B of {source}")

    if not collected:
        try:
            path = fc.find_template()
            wb = load_workbook(path, read_only=True, data_only=True)
            if "Rates" in wb.sheetnames:
                for row in wb["Rates"].iter_rows(values_only=True):
                    code = str(row[0] or "").strip().upper() if row else ""
                    rate = _rate_value(row[2]) if len(row) > 2 else None
                    if fl.CODE_RE.match(code) and rate is not None:
                        collected.setdefault(code, []).append(rate)
                source = f"{os.path.basename(path)} (Rates tab)"
            wb.close()
        except Exception:                                    # noqa: BLE001
            pass

    rates = {}
    for code, vals in collected.items():
        avg = round(sum(vals) / len(vals), 2)
        note = source if len(vals) == 1 else f"{source} - average of {len(vals)} rates"
        rates[code] = (avg, note)
    return rates, source


def ensure_rates_sheet(wb, rates, codes):
    """
    Make sure the Rates tab lists every code in *codes*; return {code: row}.
    Existing rates on the tab are kept (a refresh never overwrites them).
    """
    if RATES_SHEET in wb.sheetnames:
        ws = wb[RATES_SHEET]
    else:
        ws = wb.create_sheet(RATES_SHEET)
        ws["A1"] = "Cost Code"
        ws["B1"] = "Blended Rate ($/h)"
        ws["C1"] = "Source"
        for c in "ABC":
            ws[f"{c}1"].font = Font(bold=True)
        ws.column_dimensions["A"].width = 11
        ws.column_dimensions["B"].width = 18
        ws.column_dimensions["C"].width = 60
        ws["E1"] = ("Wrike $ rows on the forecast tabs = Wrike hours x the rate "
                    "here. Type a rate into column B to fill a blank one.")

    rows = {}
    for r in range(2, ws.max_row + 1):
        code = str(ws.cell(r, 1).value or "").strip().upper()
        if fl.CODE_RE.match(code):
            rows[code] = r

    for code in codes:
        if code in rows:
            continue
        r = ws.max_row + 1
        ws.cell(r, 1, code)
        rate, note = rates.get(code, (None, "rate not found - enter it in column B"))
        ws.cell(r, 2, rate).number_format = DOLLARS_FORMAT
        ws.cell(r, 3, note)
        rows[code] = r
    return rows


# ── Wrike / Work Orders sources ───────────────────────────────────────────────

def wrike_client():
    try:
        import wrike_hours
        return wrike_hours.WrikeClient()
    except Exception as exc:                                  # noqa: BLE001
        print(f"  Wrike     : unavailable - {exc}")
        return None


def fetch_wrike(client, project):
    if client is None:
        return None
    try:
        hours, notes = client.project_hours(project)
        total = sum(hours.values())
        print(f"  Wrike     : {total:,.2f} h across {len({k[0] for k in hours})} "
              f"cost code(s); {'; '.join(notes)}")
        return hours
    except Exception as exc:                                  # noqa: BLE001
        print(f"  Wrike     : FAILED - {exc}")
        return None


def load_work_orders(project_id):
    path = fc.find_work_orders_export(project_id)
    if not path:
        print("  Work Ords : no Work Orders export (run Step 3b) - rows left blank")
        return None, None
    try:
        lines = wo.read_export(path)
        details, buckets = wo.classify(lines, project_id, TODAY)
        rec = sum(v for k, v in buckets.items() if k[2] == "rec")
        pend = sum(v for k, v in buckets.items() if k[2] == "pend")
        unmapped = sum(1 for d in details if "UNMAPPED" in d["treatment"])
        print(f"  Work Ords : {len(details)} PO line(s) - recognized ${rec:,.2f}, "
              f"pending ${pend:,.2f}" + (f", {unmapped} unmapped" if unmapped else ""))
        return details, buckets
    except Exception as exc:                                  # noqa: BLE001
        print(f"  Work Ords : FAILED reading {os.path.basename(path)} - {exc}")
        return None, None


# ── Writers shared by the full build and the Wrike refresh ───────────────────

def write_wrike_rows(ws, L, cols, hours, rate_rows):
    """
    Fill every Wrike row of *ws* for the period columns in *cols*.
    Returns the set of (code, month) keys with hours but no column.
    """
    hours = hours or {}
    hrs_row = {r.code: r.row for r in L.rows_of(fl.KIND_WRIKE, 1)}

    for r in L.rows_of(fl.KIND_WRIKE, 1):
        for m, c in cols.items():
            ws.cell(r.row, c).value = round(hours.get((r.code, m), 0.0), 2)

    for r in L.rows_of(fl.KIND_WRIKE, 2):
        rr = rate_rows.get(r.code)
        rate_ref = f"{RATES_SHEET}!$B${rr}" if rr else None
        own_hours = r.code not in hrs_row
        for m, c in cols.items():
            cl = get_column_letter(c)
            if not rate_ref:
                val = 0
            elif not own_hours:
                val = f"={cl}{hrs_row[r.code]}*{rate_ref}"
            else:
                h = round(hours.get((r.code, m), 0.0), 2)
                val = f"={h}*{rate_ref}" if h else 0
            ws.cell(r.row, c).value = val
        if own_hours:
            ws.cell(r.row, 2).comment = Comment(
                f"No {r.code} hours row in Table 1, so each formula carries the "
                f"Wrike hours: hours x {RATES_SHEET} rate.", "Step 4")

    missing = {k for k in hours if k[1] not in cols and hours[k]}
    return missing


def write_wo_rows(ws, L, cols, buckets):
    buckets = buckets or {}
    placed = set()
    for kind, tag in ((fl.KIND_WO_REC, "rec"), (fl.KIND_WO_PEND, "pend")):
        for r in L.rows_of(kind, 2):
            for m, c in cols.items():
                v = buckets.get((r.code, m, tag), 0.0)
                ws.cell(r.row, c).value = round(v, 2)
                if v:
                    placed.add((r.code, m, tag))
    return {k for k, v in buckets.items() if v and k not in placed}


def write_wo_sheet(wb, project_id, details):
    if WO_SHEET in wb.sheetnames:
        del wb[WO_SHEET]
    ws = wb.create_sheet(WO_SHEET)
    ws["A1"] = f"{project_id} - Work Orders from the NetSuite PO monitoring export"
    ws["A1"].font = Font(bold=True, size=12)
    ws["A2"] = (f"Built {TODAY:%m/%d/%Y}. RECOGNIZED = Closed / Fully Billed / Pending "
                "Bill (assumed received or picked). PENDING = not yet received, placed "
                f"in its expected month; the last {wo.LAST_WEEK_DAYS} days of a month "
                "move to the next month; overdue lines are assumed to arrive now.")
    ws["A2"].alignment = Alignment(wrap_text=False)

    headers = [("PO #", 10), ("PO Date", 11), ("Vendor", 34), ("Item", 22),
               ("Description", 40), ("Created From", 14), ("Task Relationship", 20),
               ("Cost Code", 9), ("PO Status", 22), ("Qty PO", 8), ("Qty Received", 11),
               ("Rate", 11), ("Amount", 13), ("Expected Receipt", 13),
               ("Treatment", 22), ("Recognized $", 13), ("Recognized Month", 13),
               ("Pending $", 13), ("Pending Month", 13), ("Note", 60)]
    hdr = 4
    for i, (h, w) in enumerate(headers, start=1):
        cell = ws.cell(hdr, i, h)
        cell.font = Font(bold=True)
        cell.fill = WO_FILL
        ws.column_dimensions[get_column_letter(i)].width = w

    for n, d in enumerate(details or [], start=hdr + 1):
        values = [d["po"], d["po_date"], d["vendor"], d["item"], d["description"],
                  d["created_from"], d["task_rel"], d["code"], d["status"],
                  d["qty_po"], d["qty_rec"], d["rate"], d["amount"], d["erd"],
                  d["treatment"], d["rec_amount"] or None, d["rec_month"],
                  d["pend_amount"] or None, d["pend_month"], d["note"]]
        for i, v in enumerate(values, start=1):
            ws.cell(n, i, v)
        for i in (2, 14):
            ws.cell(n, i).number_format = "mm/dd/yyyy"
        for i in (17, 19):
            ws.cell(n, i).number_format = "mmm-yy"
        for i in (12, 13, 16, 18):
            ws.cell(n, i).number_format = DOLLARS_FORMAT

    last = hdr + max(len(details or []), 1)
    ws.auto_filter.ref = f"A{hdr}:{get_column_letter(len(headers))}{last}"
    ws.freeze_panes = ws.cell(hdr + 1, 1)


def apply_row_fills(ws, L, last_idx):
    """Wrike / Work Order rows keep their colour in every period column."""
    for r in L.rows:
        if r.kind == fl.KIND_CODE:
            continue
        fill = WRIKE_FILL if r.kind == fl.KIND_WRIKE else WO_FILL
        for c in range(2, last_idx + 1):
            ws.cell(r.row, c).fill = fill


# ── Core processor ────────────────────────────────────────────────────────────

def process_file(forecast_path, template_path, project, snap_label,
                 wrike_hours=None, wo_details=None, wo_buckets=None, rates=None):
    """Populate one template from one RECONCILED export and save the result."""
    project_id  = project["id"]
    output_path = fc.forecast_path(project_id)
    rates = rates or {}

    print(f"  Parsing   : {os.path.basename(forecast_path)}")
    df  = parse_export(forecast_path, project_id)
    agg = aggregate(df)

    ns_months = {m for m in df["Month"].dropna().unique()}
    if not ns_months:
        raise ValueError(f"No dated rows found for project {project_id}.")
    extra = {k[1] for k in (wrike_hours or {}) if wrike_hours[k]} | \
            {k[1] for k in (wo_buckets or {}) if wo_buckets[k]}
    periods = sorted(ns_months | extra)

    period_col = {p: FIRST_COL + i for i, p in enumerate(periods)}
    last_idx   = FIRST_COL + len(periods) - 1
    last_col   = get_column_letter(last_idx)
    cutoff     = fc.first_of_month(TODAY)

    def is_past(p):
        return p < cutoff

    # ── Copy template (original never touched) ────────────────────────────────
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    shutil.copy2(template_path, output_path)
    wb = load_workbook(output_path)
    ws = wb["Export"]
    L  = fl.scan_layout(ws)
    if not L.has_extras():
        print("  WARNING   : template has no Wrike / Work Order rows "
              f"({os.path.basename(template_path)}) - use Forecasting_Template_v5")

    tmpl_width = ws.max_column
    data_rows  = [r.row for r in L.rows] + L.total_rows + [L.grand_row]

    # ── Period headers ────────────────────────────────────────────────────────
    for hdr in L.header_rows:
        for c in range(FIRST_COL, max(tmpl_width, last_idx) + 1):
            ws.cell(hdr, c).value = None
        for p, c in period_col.items():
            cell = ws.cell(hdr, c, datetime(p.year, p.month, 1))
            cell.number_format = "MMM-YY"

    # Clear anything the template left in period columns we no longer use.
    for r in data_rows:
        for c in range(last_idx + 1, tmpl_width + 1):
            ws.cell(r, c).value = None

    # ── Row formulas ──────────────────────────────────────────────────────────
    for sec in L.sections:
        for r in sec.rows:
            n = r.row
            ws.cell(n, 9).value = f"=SUM(J{n}:{last_col}{n})"
            if r.kind == fl.KIND_CODE:
                ws.cell(n, 7).value = f"=F{n}-E{n}"            # G = EAC - Actual
                ws.cell(n, 8).value = f"=D{n}-I{n}"            # H = Budget - Total
            else:
                for c in range(4, 9):
                    ws.cell(n, c).value = None
        if sec.total_row:
            members = [r.row for r in sec.code_rows]
            for c in range(4, last_idx + 1):
                cl = get_column_letter(c)
                ws.cell(sec.total_row, c).value = (
                    "=SUM(" + ",".join(f"{cl}{m}" for m in members) + ")")

    t2_totals = [s.total_row for s in L.table2_sections if s.total_row]
    for c in range(4, last_idx + 1):
        cl = get_column_letter(c)
        ws.cell(L.grand_row, c).value = "=" + "+".join(f"{cl}{t}" for t in reversed(t2_totals))

    # ── NetSuite values: D / E / F and each period column ─────────────────────
    def fill_row(ws_row, code, is_hours):
        bgt = get_val(agg["budget_hrs"] if is_hours else agg["budget_cost"], code)
        act = get_val(agg["actual_hrs"] if is_hours else agg["actual_cost"], code)
        eac = get_val(agg["eac_hrs"]    if is_hours else agg["eac_cost"],    code)
        pdt = agg["period_hrs"] if is_hours else agg["period_cost"]
        for col_idx, val in [(4, bgt), (5, act), (6, eac)]:
            cell = ws.cell(row=ws_row, column=col_idx)
            if not is_yellow(cell):
                cell.value = round(val, 2)
        for p, col_idx in period_col.items():
            ws.cell(row=ws_row, column=col_idx,
                    value=round(get_val(pdt, (code, p)), 2))

    for r in L.rows_of(fl.KIND_CODE, 1):
        fill_row(r.row, r.code, is_hours=True)
    for r in L.rows_of(fl.KIND_CODE, 2):
        fill_row(r.row, r.code, is_hours=False)

    unknown = sorted(set(df["CostCode"].dropna().astype(str).str.strip().str.upper())
                     - set(L.codes(2)) - {""})
    for code in unknown:
        amt = float(df.loc[df["CostCode"].astype(str).str.strip().str.upper() == code,
                           "ForecastCost"].sum())
        print(f"  WARNING   : cost code {code} is in the export (EAC ${amt:,.2f}) "
              "but has no row in the template - not included")

    # ── Rates tab, Wrike rows, Work Order rows ────────────────────────────────
    rate_rows = ensure_rates_sheet(wb, rates, [r.code for r in L.rows_of(fl.KIND_WRIKE, 2)])
    if wrike_hours is not None:
        write_wrike_rows(ws, L, period_col, wrike_hours, rate_rows)
        no_row = sorted({k[0] for k in wrike_hours if wrike_hours[k]}
                        - {r.code for r in L.rows_of(fl.KIND_WRIKE, 1)}
                        - {r.code for r in L.rows_of(fl.KIND_WRIKE, 2)})
        if no_row:
            print(f"  WARNING   : Wrike hours on cost code(s) {', '.join(no_row)} "
                  "have no Wrike row - not shown")
    if wo_buckets is not None:
        left = write_wo_rows(ws, L, period_col, wo_buckets)
        if left:
            print(f"  WARNING   : Work Orders on {', '.join(sorted({k[0] for k in left}))} "
                  "have no Work Order row - see the Work Orders tab")

    # ── Number formats ────────────────────────────────────────────────────────
    for r in L.rows + [fl.DataRow(t, "total", "", s.table, 0)
                       for s in L.sections for t in [s.total_row] if t]:
        fmt = HOURS_FORMAT if r.table == 1 else DOLLARS_FORMAT
        for c in range(4, last_idx + 1):
            ws.cell(r.row, c).number_format = fmt
    for c in range(4, last_idx + 1):
        ws.cell(L.grand_row, c).number_format = DOLLARS_FORMAT

    apply_row_fills(ws, L, last_idx)

    # ── Grey / lock past period columns; unlock everything else ──────────────
    for r in data_rows:
        for c in range(4, last_idx + 1):
            ws.cell(r, c).protection = Protection(locked=False)
    for r in data_rows:
        for p, c in period_col.items():
            if is_past(p):
                cell = ws.cell(r, c)
                cell.fill = GREY_FILL
                cell.protection = Protection(locked=True)
    for p, c in period_col.items():
        if is_past(p):
            for hdr in L.header_rows:
                ws.cell(hdr, c).fill = GREY_FILL

    # ── Reference cells under the grand total ────────────────────────────────
    if L.old_row and L.old_code:
        src = L.find(2, L.old_code)
        if src:
            ws.cell(L.old_row, 9).value = f"=I{src}"
            ws.cell(L.old_row, 9).number_format = DOLLARS_FORMAT
    if L.pre_update_row:
        ws.cell(L.pre_update_row, 6).value = f"=F{L.grand_row}"
        ws.cell(L.pre_update_row, 6).number_format = DOLLARS_FORMAT

    # ── Snapshot tab first, so it copies the Export tab's values ─────────────
    snap = wb.copy_worksheet(ws)
    snap.title = snap_label

    # ── Lock the Export tab completely ───────────────────────────────────────
    for row in ws.iter_rows(min_row=1, max_row=ws.max_row,
                            min_col=1, max_col=ws.max_column):
        for cell in row:
            cell.protection = Protection(locked=True)
    ws.protection.sheet          = True
    ws.protection.password       = SHEET_PASSWORD
    ws.protection.formatColumns  = False
    ws.protection.formatRows     = False
    ws.protection.enable()

    # ── Month tab: unlocked, with red-on-change formatting ───────────────────
    snap.protection.sheet = False
    for row in snap.iter_rows(min_row=1, max_row=snap.max_row,
                              min_col=1, max_col=snap.max_column):
        for cell in row:
            cell.protection = Protection(locked=False)

    cf_min_row = L.first_row
    cf_max_row = L.last_row
    cf_range   = f"D{cf_min_row}:{last_col}{cf_max_row}"
    snap.conditional_formatting.add(
        cf_range,
        FormulaRule(formula=[f"AND(D{cf_min_row}<>\"\",Export!D{cf_min_row}<>D{cf_min_row})"],
                    fill=RED_FILL, stopIfTrue=False),
    )

    # ── Work Orders tab, sheet order ─────────────────────────────────────────
    if wo_details is not None:
        write_wo_sheet(wb, project_id, wo_details)
    order = ["Export", snap_label, RATES_SHEET, WO_SHEET]
    wb._sheets.sort(key=lambda s: order.index(s.title) if s.title in order else 99)
    wb.active = 1

    wb.save(output_path)

    past_n = sum(1 for p in periods if is_past(p))
    print(f"  Saved     : {project_id}\\{os.path.basename(output_path)}")
    print(f"  Periods   : {len(periods)}  ({periods[0]:%b %Y} - {periods[-1]:%b %Y})"
          f"  past/grey {past_n}  |  last col {last_col}")
    print(f"  Highlight : {snap_label}!{cf_range} turns red when it differs from Export")


# ── Wrike-only refresh ────────────────────────────────────────────────────────

def update_wrike_only(project_ids=None):
    """
    Re-read Wrike and rewrite ONLY the Wrike rows of each project's existing
    workbook (Export tab and every month tab). Nothing else is changed. Months
    that have no column in the workbook are reported, not added.
    """
    fc.banner("Step 4 - refresh Wrike rows only")
    fc.reset_browser_state("Step 4 --wrike-only")

    projects = fc.load_config()
    if project_ids:
        wanted = {str(p).strip().upper() for p in project_ids}
        projects = [p for p in projects if p["id"].upper() in wanted]

    client = wrike_client()
    if client is None:
        return 0, len(projects)
    rates, _src = load_blended_rates()

    ok = err = 0
    for project in projects:
        pid  = project["id"]
        path = fc.forecast_path(pid, create=False)
        print(f"\n[{pid}]")
        if not os.path.exists(path):
            print(f"  No workbook at {path} - skipped.")
            continue
        hours = fetch_wrike(client, project)
        if hours is None:
            err += 1
            continue
        try:
            backup = os.path.join(os.path.dirname(path), "_backup",
                                  f"{os.path.splitext(os.path.basename(path))[0]}"
                                  f" before Wrike refresh {datetime.now():%Y%m%d-%H%M%S}.xlsx")
            os.makedirs(os.path.dirname(backup), exist_ok=True)
            shutil.copy2(path, backup)

            wb = load_workbook(path)
            touched, missing = [], set()
            rate_rows = None
            for ws in list(wb.worksheets):
                if ws.title in (RATES_SHEET, WO_SHEET):
                    continue
                try:
                    L = fl.scan_layout(ws)
                except ValueError:
                    continue
                if not L.rows_of(fl.KIND_WRIKE):
                    continue
                if rate_rows is None:
                    rate_rows = ensure_rates_sheet(
                        wb, rates, [r.code for r in L.rows_of(fl.KIND_WRIKE, 2)])
                cols = fl.period_columns(ws, L.header_rows[0])
                missing |= write_wrike_rows(ws, L, cols, hours, rate_rows)
                touched.append(ws.title)

            if not touched:
                print("  No Wrike rows in this workbook (built from template v4?) - skipped.")
                continue
            wb.save(path)
            print(f"  Updated   : Wrike rows on {', '.join(touched)}")
            print(f"  Backup    : _backup\\{os.path.basename(backup)}")
            if missing:
                months = sorted({k[1] for k in missing})
                print(f"  NOTE      : Wrike has hours in {', '.join(f'{m:%b %Y}' for m in months)}, "
                      "which have no column in this workbook - rebuild with Step 4 to show them.")
            ok += 1
        except PermissionError:
            print("  FAILED    : the workbook is open in Excel - close it and retry.")
            err += 1
        except Exception as exc:                              # noqa: BLE001
            print(f"  FAILED    : {exc}")
            err += 1

    print("\n" + "=" * 66)
    print(f"  Wrike refresh : {ok} updated, {err} failed.")
    print("=" * 66)
    return ok, err


# ── Entry point ───────────────────────────────────────────────────────────────

def main(explicit=None, use_wrike=True, use_work_orders=True):
    fc.banner("Step 4 - NetSuite -> Forecast Template  (RECONCILED exports)")
    fc.reset_browser_state("Step 4")
    print(f"  Base dir  : {fc.BASE_DIR}")
    print(f"  Month dir : {fc.month_folder_name()}")
    print(f"  Today     : {TODAY.strftime('%B %d, %Y')}")
    print(f"  Stage     : {REQUIRED_STAGE}")

    if not os.path.isdir(MONTHLY_DIR):
        print(f"\nERROR: Monthly forecasting directory not found:\n  {MONTHLY_DIR}")
        return 0, 1

    try:
        template_path = find_template()
        print(f"  Template  : {os.path.basename(template_path)}")
    except FileNotFoundError as e:
        print(f"\nERROR: {e}")
        return 0, 1

    # sys.argv is deliberately NOT read here - see the README (runner flags).
    if explicit:
        if not os.path.isfile(explicit):
            print(f"\nERROR: not a file: {explicit}")
            return 0, 1
        if not fc.parse_export_name(os.path.basename(explicit)):
            print(f"\nERROR: filename does not look like a NetSuite export: "
                  f"{os.path.basename(explicit)}")
            return 0, 1

    export_files = find_export_files(explicit)
    if not export_files:
        print(f"\nNo {REQUIRED_STAGE} exports found under:\n  {MONTHLY_DIR}")
        print("Expected: <project id>\\<ProjectID> Current Forecast Export "
              f"<Month> <Year> {REQUIRED_STAGE}.xls")
        print("Run Step 3 with the RECONCILED stage first.")
        return 0, 1

    rates, rate_src = load_blended_rates()
    print(f"  Rates     : {len(rates)} cost code(s) from {rate_src or 'nowhere - none found'}")
    client = wrike_client() if use_wrike else None
    config = {p["id"]: p for p in fc.load_config()}

    print(f"\nFiles found : {len(export_files)}\n" + "-" * 66)

    ok = err = 0
    for filepath, info in export_files:
        project_id = info["project_id"]
        project    = config.get(project_id, {"id": project_id})
        snap_label = f'{info["month"]} {info["year"]}'
        print(f'\n[{project_id}]  ->  {snap_label}')
        try:
            hours = fetch_wrike(client, project) if use_wrike else None
            details, buckets = (load_work_orders(project_id) if use_work_orders
                                else (None, None))
            process_file(filepath, template_path, project, snap_label,
                         wrike_hours=hours, wo_details=details, wo_buckets=buckets,
                         rates=rates)
            ok += 1
        except PermissionError:
            print("  ERROR: the project workbook is open in Excel - close it and retry.")
            err += 1
        except Exception as exc:                             # noqa: BLE001
            import traceback
            print(f"  ERROR: {exc}")
            traceback.print_exc()
            err += 1

    print("\n" + "=" * 66)
    print(f"  Step 4 completed : {ok} succeeded,  {err} failed.")
    print("=" * 66)
    return ok, err


if __name__ == "__main__":
    # Only a direct invocation reads the command line.
    argv  = sys.argv[1:]
    flags = {a.lower() for a in argv if a.startswith("-")}
    rest  = [a for a in argv if not a.startswith("-")]
    if flags & {"--inspect", "-i"}:
        inspect_exports()
    elif "--wrike-only" in flags:
        update_wrike_only(rest or None)
    else:
        main(explicit=rest[0] if rest else None,
             use_wrike="--no-wrike" not in flags,
             use_work_orders="--no-work-orders" not in flags)
