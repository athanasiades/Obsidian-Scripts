"""
forecast_common.py
==================
Shared helpers for the forecasting pipeline.

Every Step_* script imports from here so that project lists, folder layout,
and month arithmetic are defined in exactly one place.

Folder layout produced by the pipeline
--------------------------------------
    <BASE_DIR>/
        2026 09 September Forecasting/          <- monthly directory
            MJC Capture for September 2026.xlsx <- Step 1 output (not per-project)
            9+3 Forecast by Project Template 11.09.26.xlsx  <- rollup you drop in
            9+3 Forecast by Project 11.12.26.xlsx           <- Step 5 output
            P2501909/                           <- per-project subfolder
                P2501909 Current Forecast Export September 2026 PRE RECONCILED.xls
                P2501909 Current Forecast Export September 2026 RECONCILED.xls
                P2501909 Current Forecast Export September 2026 FINAL.xls
                P2501909 Work Orders Export September 2026.xlsx   <- Step 3b
                P2501909 Forecast September 2026.xlsx
            P2502123/
                ...
"""

import os
import re
import sys
import time
import shutil
import subprocess
from datetime import date, datetime

from openpyxl import load_workbook

# ══════════════════════════════════════════════════════════════════════════════
#  PATHS  ←  the only two paths you should ever need to change
# ══════════════════════════════════════════════════════════════════════════════

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))

# Root folder that contains the monthly "<Year> <MM> <MonthName> Forecasting" folders.
# FORECAST_BASE_DIR in the environment overrides it (handy for a rehearsal run
# against a copy of the folders).
BASE_DIR = os.environ.get("FORECAST_BASE_DIR") or (
    r"C:\Users\nathanasiades\OneDrive - Inframark, LLC"
    r"\Documents\A&I Non Project\Forecasting and SOV"
)

# Browser state the pipeline owns. All of it lives beside the scripts and is
# deleted before every step runs (see reset_browser_state). Nothing here is
# your everyday Edge profile.
PLAYWRIGHT_PROFILE_DIR = os.path.join(SCRIPT_DIR, ".netsuite_profile")    # Steps 3, 3b
SELENIUM_PROFILE_DIR   = os.path.join(SCRIPT_DIR, ".selenium_profile")    # Steps 1, 2
DOWNLOAD_STAGING_DIR   = os.path.join(SCRIPT_DIR, "_download_staging")    # Steps 3, 3b

RESET_DIRS = (
    PLAYWRIGHT_PROFILE_DIR,
    SELENIUM_PROFILE_DIR,
    DOWNLOAD_STAGING_DIR,
    os.path.join(SCRIPT_DIR, "__pycache__"),
)

# Wrike connection settings (token, root folder, hours per day ...).
WRIKE_CONFIG_PATH = os.path.join(SCRIPT_DIR, "wrike_config.json")

# The capture workbook lives beside the scripts and holds the Configuration tab.
TEMPLATE_CANDIDATES = [
    "MCJ_Capture_Template_v2.xlsx",
    "MJC_Capture_Template_v2.xlsx",
]

CONFIG_SHEET = "Configuration"

# Export-stage labels appended to NetSuite export filenames.
STAGE_PRE   = "PRE RECONCILED"
STAGE_RECON = "RECONCILED"
STAGE_FINAL = "FINAL"
STAGES      = (STAGE_PRE, STAGE_RECON, STAGE_FINAL)


# ══════════════════════════════════════════════════════════════════════════════
#  DEPENDENCY BOOTSTRAP
# ══════════════════════════════════════════════════════════════════════════════

def ensure_packages(*packages):
    """pip-install any of *packages* that are not importable."""
    import importlib.util
    missing = [p for p in packages if importlib.util.find_spec(p) is None]
    if missing:
        print(f'Installing missing packages: {", ".join(missing)} ...')
        subprocess.check_call(
            [sys.executable, "-m", "pip", "install", "--quiet", *missing]
        )
        print("Installation complete.\n")


# ══════════════════════════════════════════════════════════════════════════════
#  CACHE / PROFILE RESET  (run at the start of every step)
# ══════════════════════════════════════════════════════════════════════════════

def _rmtree_retry(path, attempts=5, pause=2.0):
    """Delete *path*; retry while Windows still holds handles from a browser."""
    def onerror(func, p, _exc):
        try:
            os.chmod(p, 0o700)
            func(p)
        except Exception:                                   # noqa: BLE001
            pass

    for _ in range(attempts):
        if not os.path.exists(path):
            return True
        try:
            if sys.version_info >= (3, 12):
                shutil.rmtree(path, onexc=onerror)
            else:
                shutil.rmtree(path, onerror=onerror)
        except Exception:                                   # noqa: BLE001
            pass
        if not os.path.exists(path):
            return True
        time.sleep(pause)
    return not os.path.exists(path)


def reset_browser_state(step_label=""):
    """
    Remove the pipeline's browser profiles and caches before a step runs.

    Deletes .netsuite_profile (Playwright), .selenium_profile (Selenium),
    _download_staging and __pycache__ beside the scripts. Leftovers from an
    earlier run that could not be deleted (*.stale-*) are cleaned up too.

    If Edge still has a profile open, the folder is renamed out of the way so
    the step always starts with a fresh one, and you are told to close Edge.
    """
    label = f" ({step_label})" if step_label else ""
    print(f"  Resetting browser profiles and caches{label} ...")

    # Stale folders from an earlier run that could not be removed at the time.
    for name in os.listdir(SCRIPT_DIR):
        if ".stale-" in name:
            _rmtree_retry(os.path.join(SCRIPT_DIR, name), attempts=1, pause=0)

    for path in RESET_DIRS:
        if not os.path.exists(path):
            continue
        name = os.path.basename(path)
        if _rmtree_retry(path):
            print(f"    removed {name}")
            continue
        stale = f"{path}.stale-{datetime.now():%Y%m%d%H%M%S}"
        try:
            os.rename(path, stale)
            print(f"    {name} is in use - moved aside to {os.path.basename(stale)}")
            print("    (close every Edge window the pipeline opened; it is "
                  "deleted next run)")
        except OSError as exc:
            print(f"    WARNING: could not remove or move {name}: {exc}")
            print("    Close Edge and run the step again for a clean profile.")


# ══════════════════════════════════════════════════════════════════════════════
#  DATE / FOLDER HELPERS
# ══════════════════════════════════════════════════════════════════════════════

def today():
    """Today's date. FORECAST_TODAY=YYYY-MM-DD overrides it for rehearsals."""
    forced = os.environ.get("FORECAST_TODAY")
    if forced:
        return datetime.strptime(forced.strip(), "%Y-%m-%d").date()
    return date.today()


def month_folder_name(d=None):
    """'2026 09 September Forecasting'"""
    d = d or today()
    return f'{d.year} {d.month:02d} {d.strftime("%B")} Forecasting'


def monthly_dir(d=None, create=True):
    """Absolute path to this month's forecasting folder (created if missing)."""
    path = os.path.join(BASE_DIR, month_folder_name(d))
    if create:
        os.makedirs(path, exist_ok=True)
    return path


def project_dir(project_id, d=None, create=True):
    """Absolute path to <monthly dir>/<project id>/ (created if missing)."""
    path = os.path.join(monthly_dir(d, create=create), str(project_id).strip())
    if create:
        os.makedirs(path, exist_ok=True)
    return path


def month_year(d=None):
    """('September', '2026')"""
    d = d or today()
    return d.strftime("%B"), d.strftime("%Y")


def first_of_month(d=None):
    d = d or today()
    return date(d.year, d.month, 1)


def add_months(d, delta):
    """Return the first day of the month *delta* months away from *d*."""
    total = (d.year * 12 + (d.month - 1)) + delta
    return date(total // 12, total % 12 + 1, 1)


def previous_months(count, d=None):
    """
    First day of each of the *count* months immediately before the current
    month, oldest first.

        previous_months(2)  on 2026-09-08  ->  [date(2026,7,1), date(2026,8,1)]
    """
    anchor = first_of_month(d)
    return [add_months(anchor, -offset) for offset in range(count, 0, -1)]


def netsuite_period(d):
    """NetSuite date-filter string for the first of a month: '7/1/2026'."""
    return f"{d.month}/1/{d.year}"


# ══════════════════════════════════════════════════════════════════════════════
#  FILENAME HELPERS
# ══════════════════════════════════════════════════════════════════════════════

def export_filename(project_id, stage, d=None):
    """'<pid> Current Forecast Export <Month> <Year> <STAGE>.xls'"""
    month, year = month_year(d)
    return f"{project_id} Current Forecast Export {month} {year} {stage}.xls"


def export_path(project_id, stage, d=None, create=True):
    return os.path.join(
        project_dir(project_id, d, create=create),
        export_filename(project_id, stage, d),
    )


def forecast_filename(project_id, d=None):
    """'<pid> Forecast <Month> <Year>.xlsx'  (Step 4 output)"""
    month, year = month_year(d)
    return f"{project_id} Forecast {month} {year}.xlsx"


def forecast_path(project_id, d=None, create=True):
    return os.path.join(
        project_dir(project_id, d, create=create),
        forecast_filename(project_id, d),
    )


WORK_ORDERS_STEM = "Work Orders Export"


def work_orders_path(project_id, ext=".xlsx", d=None, create=True):
    """'<pid> Work Orders Export <Month> <Year>.xlsx'  (Step 3b output)"""
    month, year = month_year(d)
    return os.path.join(
        project_dir(project_id, d, create=create),
        f"{project_id} {WORK_ORDERS_STEM} {month} {year}{ext}",
    )


def find_work_orders_export(project_id, d=None):
    """The Work Orders export for this month, whatever extension it arrived with."""
    for ext in (".xlsx", ".xls"):
        path = work_orders_path(project_id, ext, d, create=False)
        if os.path.exists(path):
            return path
    return None


def capture_filename(d=None):
    """'MJC Capture for <Month> <Year>.xlsx'  (Step 1 output)"""
    month, year = month_year(d)
    return f"MJC Capture for {month} {year}.xlsx"


# Matches every export the pipeline writes, with the stage captured.
EXPORT_RE = re.compile(
    r"^(?P<project_id>.+?)\s+Current\s+Forecast\s+Export\s+"
    r"(?P<month>[A-Za-z]+)\s+(?P<year>\d{4})"
    r"(?:\s+(?P<stage>PRE\s+RECONCILED|RECONCILED|FINAL))?\.xls$",
    re.IGNORECASE,
)


def parse_export_name(filename):
    """
    Return a dict for a NetSuite export filename, or None if it does not match.

    Keys: project_id, month, year, stage   (stage is '' for legacy filenames
    written before staged naming was introduced).
    """
    m = EXPORT_RE.match(filename)
    if not m:
        return None
    stage = (m.group("stage") or "").upper()
    stage = re.sub(r"\s+", " ", stage).strip()
    return {
        "project_id": m.group("project_id").strip(),
        "month": m.group("month").capitalize(),
        "year": m.group("year"),
        "stage": stage,
    }


# ══════════════════════════════════════════════════════════════════════════════
#  CONFIGURATION TAB
# ══════════════════════════════════════════════════════════════════════════════

def find_template(template_dir=None):
    """Locate the MCJ capture workbook that holds the Configuration tab."""
    search_dirs = [template_dir] if template_dir else []
    search_dirs.append(SCRIPT_DIR)
    for d in search_dirs:
        if not d:
            continue
        for name in TEMPLATE_CANDIDATES:
            path = os.path.join(d, name)
            if os.path.exists(path):
                return path
    raise FileNotFoundError(
        "Could not find the capture workbook. Expected one of "
        f"{TEMPLATE_CANDIDATES} in {', '.join(str(d) for d in search_dirs)}"
    )


def load_config(template_path=None):
    """
    Read the Configuration sheet and return a list of project dicts.

    Configuration columns (row 1 = header, skipped):
        A  id                – project ID
        B  Url               – NetSuite project page URL (Financial tab)
        C  C51_Url           – C51 search-results URL
        D  CURRENT_FORECAST  – forecast search-results URL
        E  WRIKE_URL         – Wrike folder URL (optional)

    This is the single source of truth for which projects the pipeline
    touches. No script hard-codes a project list.
    """
    template_path = template_path or find_template()

    if not os.path.exists(template_path):
        raise FileNotFoundError(f"Template not found: {template_path}")

    wb = load_workbook(template_path, read_only=True, data_only=True)

    if CONFIG_SHEET not in wb.sheetnames:
        wb.close()
        raise ValueError(
            f"'{CONFIG_SHEET}' sheet not found in {os.path.basename(template_path)}. "
            "Expected headers: id | Url | C51_Url | CURRENT_FORECAST | WRIKE_URL"
        )

    ws = wb[CONFIG_SHEET]
    projects = []

    for row_idx, row in enumerate(ws.iter_rows(values_only=True), start=1):
        if row_idx == 1:
            continue                                   # header

        def cell(i):
            if len(row) > i and row[i] is not None:
                text = str(row[i]).strip()
                return text or None
            return None

        pid = cell(0)
        if not pid:
            continue                                   # blank row

        projects.append({
            "id":           pid,
            "url":          cell(1) or "",
            "c51_url":      cell(2),
            "forecast_url": cell(3),
            "wrike_url":    cell(4),
        })

    wb.close()

    if not projects:
        raise ValueError(f"The '{CONFIG_SHEET}' sheet contains no project rows.")

    return projects


def project_ids(template_path=None):
    """Just the list of project IDs from the Configuration tab."""
    return [p["id"] for p in load_config(template_path)]


# ══════════════════════════════════════════════════════════════════════════════
#  MISC
# ══════════════════════════════════════════════════════════════════════════════

def open_folder(folder_path):
    """Open a folder in Windows Explorer (no-op failure elsewhere)."""
    try:
        subprocess.Popen(["explorer", folder_path])
    except Exception as exc:                            # noqa: BLE001
        print(f"  (Could not open folder automatically: {exc})")


def banner(text, char="=", width=66):
    print(char * width)
    print(f"  {text}")
    print(char * width)


if __name__ == "__main__":
    banner("forecast_common self-test")
    print(f"  BASE_DIR     : {BASE_DIR}")
    print(f"  Monthly dir  : {month_folder_name()}")
    print(f"  Capture file : {capture_filename()}")
    print(f"  Reconcile    : {[netsuite_period(p) for p in previous_months(2)]}")
    try:
        cfg = load_config()
        print(f"  Projects     : {len(cfg)} -> {', '.join(p['id'] for p in cfg)}")
    except Exception as exc:                            # noqa: BLE001
        print(f"  Projects     : could not load ({exc})")
