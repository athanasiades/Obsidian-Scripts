"""
NetSuite Financial Data Scraper  (v12)
======================================
Changes in v12
--------------
* Before every run the browser profile and caches are deleted
  (forecast_common.reset_browser_state). Selenium now uses its own profile
  folder, .selenium_profile beside the scripts, instead of an anonymous temp
  profile, so there is one known folder to delete.
* The login wait is 5 minutes (was 90 s) - a fresh profile always needs a
  full SSO / MFA sign-in.

Changes from v10
----------------
* Paths, the project list and the output filename all come from
  forecast_common — no path constants duplicated in this file.
* main() accepts arguments so the pipeline runners can call it directly.
* Everything else — the scraping logic, column layout, create/update modes —
  is unchanged.

For each project:
  1. Opens the project Financial tab and captures MJC1-16 + PB Retainage %
  2. Opens the C51 search-results URL and captures Total Forecast Cost
  3. Writes everything to "MCJ Capture for <Month Year>.xlsx"
     - Tab "Before Financial Data"  ← all captured data
     - All other tabs from the template (e.g. ForecastUpdateWorksheet) are preserved as-is

Column layout (A-V  "Before Financial Data" / A-X  "Final Tab"):
  A  Timestamp
  B  Project ID
  C  MJC1  - Original Contract Price
  D  MJC2  - Change Orders
  E  MJC3  - Billing to Date (Gross)
  F  MJC4  - Billing to Date (NET)
  G  MJC5  - Curr Forecast EAC Costs
  H  MJC8  - Accrued Revenue / REVREC
  I  MJC10 - Baseline Total Cost
  J  MJC12 - Actual Labor Cost
  K  MJC13 - Actual Material (Panel) Cost
  L  MJC14 - Actual Material (All Other) Cost
  M  MJC15 - Actual Other Cost
  N  PB Retainage %
  O  MJC16 - Actual Subcontract Cost
  P  Total Actual Costs (MJC12+13+14+15)
  Q  C51   - Total Forecast Cost

  "Before Financial Data" extra columns (from CURRENT_FORECAST URL):
  T  Forecast Cost  (td[19] bold totals row)
  U  Actual Cost    (td[21] bold totals row)
  V  Remaining Cost (td[23] bold totals row)

  "Final Tab" extra columns (same source, 2nd run):
  V  Forecast Cost  (td[19] bold totals row)
  W  Actual Cost    (td[21] bold totals row)
  X  Remaining Cost (td[23] bold totals row)

Requirements:
    pip install selenium openpyxl

Usage:
    python netsuite_scraper.py
"""

import os
import time
from datetime import datetime

from selenium import webdriver
from selenium.webdriver.edge.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import (
    TimeoutException,
    NoSuchElementException,
    ElementClickInterceptedException,
)
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

import forecast_common as fc


# ══════════════════════════════════════════════════════════════════════════════
#  CONFIGURATION LOADER
#  Projects are read from the "Configuration" tab of the capture workbook at
#  runtime by forecast_common.load_config().
#  Columns: A=id  B=Url  C=C51_Url  D=CURRENT_FORECAST  E=WRIKE_URL
#  To add/remove/change projects, edit the Configuration tab — no script edits.
# ══════════════════════════════════════════════════════════════════════════════

def load_config(template_path):
    projects = fc.load_config(template_path)
    print(f"  Configuration loaded: {len(projects)} projects.")
    return projects


# ══════════════════════════════════════════════════════════════════════════════
#  FIELD DEFINITIONS
#  Order here = column order in Excel (starting at column C)
#  Columns A=Timestamp  B=Project ID  C..N=FIELDS  O=MJC16  P=Sum  Q=C51
# ══════════════════════════════════════════════════════════════════════════════

# Maps each scraped field to its Excel column index (D=4 … P=16)
# is_percent=True  → value is divided by 100 before writing (e.g. 10.0 → 0.1)
FIELD_MAP = [
    ("custentity_appf_mjc_1_fs_lbl",             4,  False),  # D  MJC1  - Original Contract Price
    ("custentity_appf_mjc_2_fs_lbl",             5,  False),  # E  MJC2  - Change Orders
    ("custentity_appf_mjc_3_fs_lbl",             6,  False),  # F  MJC3  - Billing to Date (Gross)
    ("custentity_appf_mjc_4_fs_lbl",             7,  False),  # G  MJC4  - Billing to Date (NET)
    ("custentity_appf_mjc_5_fs_lbl",             8,  False),  # H  MJC5  - Curr Forecast EAC Costs
    ("custentity_appf_mjc_8_fs_lbl",             9,  False),  # I  MJC8  - Accrued Revenue / REVREC
    ("custentity_appf_pt_mjc_10_fs_lbl",         10, False),  # J  MJC10 - Baseline Total Cost
    ("custentity_appf_pt_mjc_12_fs_lbl",         11, False),  # K  MJC12 - Actual Labor Cost
    ("custentity_appf_pt_mjc_13_fs_lbl",         12, False),  # L  MJC13 - Actual Material (Panel) Cost
    ("custentity_appf_pt_mjc_14_fs_lbl",         13, False),  # M  MJC14 - Actual Material (All Other) Cost
    ("custentity_appf_pt_mjc_15_fs_lbl",         14, False),  # N  MJC15 - Actual Other Cost
    ("custentity_appf_pt_mjc_16_fs_lbl",         15, False),  # O  MJC16 - Actual Labor Burden
    ("custentity_appf_pb_dflt_rtng_perc_fs_lbl", 16, True),   # P  PB Retainage % → stored as 0-1 decimal
]
C51_COL = 17  # Q

# Keep FIELDS for the scraping loop (order matches FIELD_MAP)
FIELDS = [(aria_id, str(col)) for aria_id, col, _ in FIELD_MAP]

LOGIN_WAIT_SECONDS = 300
PAGE_LOAD_TIMEOUT  = 30
SHORT_PAUSE        = 1.5

# ── File paths ────────────────────────────────────────────────────────────────
# Both of these now come from forecast_common so there is one place to edit.
# TEMPLATE_PATH is the MCJ capture workbook that holds the Configuration tab;
# it is expected to sit beside the scripts.
try:
    TEMPLATE_PATH = fc.find_template()
except FileNotFoundError:
    TEMPLATE_PATH = None

BASE_OUTPUT_DIR = fc.BASE_DIR


# ══════════════════════════════════════════════════════════════════════════════
#  SCRAPING HELPERS
# ══════════════════════════════════════════════════════════════════════════════

def parse_number(text):
    """Convert a NetSuite numeric string like '72,669.00' or '0.0%' to float."""
    if text is None:
        return None
    cleaned = text.strip().replace(",", "").replace("%", "").replace("$", "").strip()
    try:
        return float(cleaned)
    except ValueError:
        return None


def get_field_value(driver, aria_label_id):
    """Read a read-only span by its aria-labelledby attribute."""
    css = f'span.uir-field.inputreadonly[aria-labelledby="{aria_label_id}"]'
    try:
        el = WebDriverWait(driver, PAGE_LOAD_TIMEOUT).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, css))
        )
        return parse_number(el.text)
    except TimeoutException:
        try:
            el = driver.find_element(
                By.CSS_SELECTOR, f'span[aria-labelledby="{aria_label_id}"]'
            )
            return parse_number(el.text)
        except NoSuchElementException:
            return None


def click_financial_tab(driver):
    """Click the Financial tab using three fallback strategies."""
    wait = WebDriverWait(driver, PAGE_LOAD_TIMEOUT)

    # Strategy 1: anchor id
    try:
        tab = wait.until(EC.element_to_be_clickable((By.ID, "financialtxt")))
        driver.execute_script("arguments[0].scrollIntoView({block:'center'});", tab)
        time.sleep(0.4)
        driver.execute_script("arguments[0].click();", tab)
        time.sleep(1.5)
        return True
    except (TimeoutException, ElementClickInterceptedException):
        pass

    # Strategy 2: XPath
    try:
        xpath = ("/html/body/div[1]/div[3]/div[3]/table/tbody/tr[1]/td"
                 "/div/div[1]/table/tbody/tr/td[4]")
        tab = wait.until(EC.element_to_be_clickable((By.XPATH, xpath)))
        driver.execute_script("arguments[0].scrollIntoView({block:'center'});", tab)
        time.sleep(0.4)
        driver.execute_script("arguments[0].click();", tab)
        time.sleep(1.5)
        return True
    except (TimeoutException, ElementClickInterceptedException):
        pass

    # Strategy 3: JS injection
    try:
        driver.execute_script(
            "if(NS&&NS.form&&NS.form.isInited()&&NS.form.isValid())"
            " ShowTab('financial',false);"
        )
        time.sleep(1.5)
        return True
    except Exception:
        return False


def get_c51_total(driver, c51_url):
    """
    Navigate to the C51 search page and return the Total Forecast Cost
    (the bold currency cell in the totals row).
    Returns None if c51_url is blank or the value cannot be found.
    """
    if not c51_url:
        print(f"    C51: no URL configured — skipping.")
        return None

    print(f"    C51: loading search page ...")

    try:
        driver.get(c51_url)
        # Wait for the results table to appear
        WebDriverWait(driver, PAGE_LOAD_TIMEOUT).until(
            EC.presence_of_element_located(
                (By.CSS_SELECTOR, "td.listtextrt.uir-list-row-cell[data-list-cell-type='currency']")
            )
        )
        time.sleep(1)
    except TimeoutException:
        print(f"    C51: results table did not load.")
        return None

    # Strategy 1: find the last bold currency cell in column 19
    # (the totals row is always the last bold row in the results table)
    try:
        bold_cells = driver.find_elements(
            By.CSS_SELECTOR,
            "td.listtextrt.uir-list-row-cell[data-list-cell-type='currency'][style*='font-weight:bold']"
        )
        if bold_cells:
            # The total row has multiple bold cells; we need column 19.
            # Walk backwards through bold cells — the last group belongs to the total row.
            # Identify the total row by finding the parent <tr> of the last bold cell.
            last_bold = bold_cells[-1]
            total_row = driver.execute_script(
                "return arguments[0].closest('tr');", last_bold
            )
            if total_row:
                tds = total_row.find_elements(By.TAG_NAME, "td")
                if len(tds) >= 19:
                    val = parse_number(tds[18].text)   # td[19] is index 18
                    if val is not None:
                        print(f"    C51: {val:,.2f}  (via bold-row strategy)")
                        return val
    except Exception as exc:
        print(f"    C51: bold-row strategy failed ({exc})")

    # Strategy 2: exact XPath as provided (tr[34] may vary — try it anyway)
    try:
        el = driver.find_element(
            By.XPATH,
            "/html/body/div[1]/div[4]/form[2]/div[1]/table/tbody/tr[34]/td[19]"
        )
        val = parse_number(el.text)
        if val is not None:
            print(f"    C51: {val:,.2f}  (via exact XPath)")
            return val
    except NoSuchElementException:
        pass

    # Strategy 3: last row of the results table, td[19]
    try:
        rows = driver.find_elements(
            By.XPATH, "/html/body/div[1]/div[4]/form[2]/div[1]/table/tbody/tr"
        )
        if rows:
            last_row = rows[-1]
            tds = last_row.find_elements(By.TAG_NAME, "td")
            if len(tds) >= 19:
                val = parse_number(tds[18].text)
                if val is not None:
                    print(f"    C51: {val:,.2f}  (via last-row fallback)")
                    return val
    except Exception as exc:
        print(f"    C51: last-row fallback failed ({exc})")

    print(f"    C51: value NOT FOUND")
    return None


# ══════════════════════════════════════════════════════════════════════════════
#  OUTPUT FILE PRE-FLIGHT CHECK
# ══════════════════════════════════════════════════════════════════════════════

def check_output_file(output_path):
    """
    Inspects the output file (if it already exists) and returns one of three
    string tokens that control how the rest of the run proceeds:

      "create"  – file does not exist; build it fresh from the template.
      "update"  – file exists but "Final Tab" columns J and M are empty;
                  run the scrape and write results into "Final Tab" J & M.
      "abort"   – file exists and "Final Tab" columns J and M are already
                  populated; stop immediately to protect existing data.

    "Populated" means at least one data row (row 2 onward) in "Final Tab"
    has a non-blank value in column J (index 10) OR column M (index 13).
    """
    if not os.path.exists(output_path):
        return "create"

    wb = load_workbook(output_path, read_only=True, data_only=True)

    if "Final Tab" not in wb.sheetnames:
        wb.close()
        # File exists but has no Final Tab yet — treat as a fresh create
        # so the normal template-copy path runs and adds the sheet.
        return "create"

    ws = wb["Final Tab"]
    populated = False

    for row in ws.iter_rows(min_row=2, values_only=True):
        j_val = row[9]  if len(row) > 9  else None   # column J (0-based index 9)
        m_val = row[12] if len(row) > 12 else None   # column M (0-based index 12)
        if j_val is not None or m_val is not None:
            populated = True
            break

    wb.close()
    return "abort" if populated else "update"



def get_forecast_eac(driver, forecast_url):
    """
    Navigate to the CURRENT_FORECAST search page for this project and return
    the Post-Update EAC value (FORECAST COST total — bold currency cell).
    Returns None if forecast_url is blank or the value cannot be found.
    Uses the same multi-strategy approach as get_c51_total().
    """
    if not forecast_url:
        print(f"    EAC: no CURRENT_FORECAST URL configured — skipping.")
        return None

    print(f"    EAC: loading forecast page ...")

    try:
        driver.get(forecast_url)
        WebDriverWait(driver, PAGE_LOAD_TIMEOUT).until(
            EC.presence_of_element_located(
                (By.CSS_SELECTOR,
                 "td.listtextrt.uir-list-row-cell[data-list-cell-type='currency']")
            )
        )
        time.sleep(1)
    except TimeoutException:
        print(f"    EAC: results table did not load.")
        return None

    # Strategy 1: last bold-row, td[19]
    try:
        bold_cells = driver.find_elements(
            By.CSS_SELECTOR,
            "td.listtextrt.uir-list-row-cell[data-list-cell-type='currency']"
            "[style*='font-weight:bold']"
        )
        if bold_cells:
            total_row = driver.execute_script(
                "return arguments[0].closest('tr');", bold_cells[-1]
            )
            if total_row:
                tds = total_row.find_elements(By.TAG_NAME, "td")
                if len(tds) >= 19:
                    val = parse_number(tds[18].text)
                    if val is not None:
                        print(f"    EAC: {val:,.2f}  (via bold-row strategy)")
                        return val
    except Exception as exc:
        print(f"    EAC: bold-row strategy failed ({exc})")

    # Strategy 2: exact XPath (tr[51] per spec — may vary by row count)
    try:
        el = driver.find_element(
            By.XPATH,
            "/html/body/div[1]/div[4]/form[2]/div[1]/table/tbody/tr[51]/td[19]"
        )
        val = parse_number(el.text)
        if val is not None:
            print(f"    EAC: {val:,.2f}  (via exact XPath)")
            return val
    except NoSuchElementException:
        pass

    # Strategy 3: last table row, td[19]
    try:
        rows = driver.find_elements(
            By.XPATH,
            "/html/body/div[1]/div[4]/form[2]/div[1]/table/tbody/tr"
        )
        if rows:
            tds = rows[-1].find_elements(By.TAG_NAME, "td")
            if len(tds) >= 19:
                val = parse_number(tds[18].text)
                if val is not None:
                    print(f"    EAC: {val:,.2f}  (via last-row fallback)")
                    return val
    except Exception as exc:
        print(f"    EAC: last-row fallback failed ({exc})")

    print(f"    EAC: value NOT FOUND")
    return None


def get_forecast_totals(driver, forecast_url):
    """
    Navigate to the CURRENT_FORECAST search-results page and capture three
    values from the bold totals row:

      td[19]  – Forecast Cost
      td[21]  – Actual Cost
      td[23]  – Remaining Cost

    Returns a dict  {"forecast_cost": ..., "actual_cost": ..., "remaining_cost": ...}
    with None for any value that cannot be found.
    """
    empty = {"forecast_cost": None, "actual_cost": None, "remaining_cost": None}

    if not forecast_url:
        print(f"    FORECAST TOTALS: no URL configured — skipping.")
        return empty

    print(f"    FORECAST TOTALS: loading forecast page ...")

    try:
        driver.get(forecast_url)
        WebDriverWait(driver, PAGE_LOAD_TIMEOUT).until(
            EC.presence_of_element_located(
                (By.CSS_SELECTOR,
                 "td.listtextrt.uir-list-row-cell[data-list-cell-type='currency']")
            )
        )
        time.sleep(1)
    except TimeoutException:
        print(f"    FORECAST TOTALS: results table did not load.")
        return empty

    def _read_td(tds, one_based_index):
        """Return parsed float from a td list using a 1-based column index."""
        idx = one_based_index - 1
        if len(tds) > idx:
            return parse_number(tds[idx].text)
        return None

    # Strategy 1: locate the bold totals row, then read td[19], td[21], td[23]
    try:
        bold_cells = driver.find_elements(
            By.CSS_SELECTOR,
            "td.listtextrt.uir-list-row-cell[data-list-cell-type='currency']"
            "[style*='font-weight:bold']"
        )
        if bold_cells:
            total_row = driver.execute_script(
                "return arguments[0].closest('tr');", bold_cells[-1]
            )
            if total_row:
                tds = total_row.find_elements(By.TAG_NAME, "td")
                fc = _read_td(tds, 19)
                ac = _read_td(tds, 21)
                rc = _read_td(tds, 23)
                if any(v is not None for v in (fc, ac, rc)):
                    print(f"    FORECAST TOTALS: FC={fc}  AC={ac}  RC={rc}  (bold-row)")
                    return {"forecast_cost": fc, "actual_cost": ac, "remaining_cost": rc}
    except Exception as exc:
        print(f"    FORECAST TOTALS: bold-row strategy failed ({exc})")

    # Strategy 2: exact XPath (tr[51] per spec)
    results = dict(empty)
    for col_label, col_idx in (("FC", 19), ("AC", 21), ("RC", 23)):
        try:
            el = driver.find_element(
                By.XPATH,
                f"/html/body/div[1]/div[4]/form[2]/div[1]/table/tbody/tr[51]/td[{col_idx}]"
            )
            val = parse_number(el.text)
            key = {"FC": "forecast_cost", "AC": "actual_cost", "RC": "remaining_cost"}[col_label]
            results[key] = val
        except NoSuchElementException:
            pass

    if any(v is not None for v in results.values()):
        print(f"    FORECAST TOTALS: FC={results['forecast_cost']}  "
              f"AC={results['actual_cost']}  RC={results['remaining_cost']}  (XPath)")
        return results

    # Strategy 3: last table row, same columns
    try:
        rows = driver.find_elements(
            By.XPATH,
            "/html/body/div[1]/div[4]/form[2]/div[1]/table/tbody/tr"
        )
        if rows:
            tds = rows[-1].find_elements(By.TAG_NAME, "td")
            fc = _read_td(tds, 19)
            ac = _read_td(tds, 21)
            rc = _read_td(tds, 23)
            if any(v is not None for v in (fc, ac, rc)):
                print(f"    FORECAST TOTALS: FC={fc}  AC={ac}  RC={rc}  (last-row fallback)")
                return {"forecast_cost": fc, "actual_cost": ac, "remaining_cost": rc}
    except Exception as exc:
        print(f"    FORECAST TOTALS: last-row fallback failed ({exc})")

    print(f"    FORECAST TOTALS: values NOT FOUND")
    return empty
# ══════════════════════════════════════════════════════════════════════════════

HEADER_FILL  = PatternFill("solid", start_color="1F4E79")
HEADER_FONT  = Font(bold=True, color="FFFFFF", name="Arial", size=10)
ALT_FILL     = PatternFill("solid", start_color="D6E4F0")
NORMAL_FONT  = Font(name="Arial", size=10)
SUM_FILL     = PatternFill("solid", start_color="E2EFDA")
SUM_FONT     = Font(bold=True, name="Arial", size=10, color="375623")
C51_FILL     = PatternFill("solid", start_color="FFF2CC")
C51_FONT     = Font(bold=True, name="Arial", size=10, color="7F6000")
ERR_FILL     = PatternFill("solid", start_color="FCE4D6")
THIN_BORDER  = Border(
    left=Side(style="thin"),  right=Side(style="thin"),
    top=Side(style="thin"),   bottom=Side(style="thin"),
)


def style_cell(cell, fill=None, font=None, h_align="right"):
    if fill:
        cell.fill = fill
    if font:
        cell.font = font
    cell.border    = THIN_BORDER
    cell.alignment = Alignment(horizontal=h_align, vertical="center")


def _write_rows_to_sheet(ws, rows, mode):
    """
    Scan column B of *ws* for project IDs, then write values into matched rows.

    mode="create": write all FIELD_MAP columns (D-P) + C51 (Q)
                   + Forecast Cost (T=20), Actual Cost (U=21), Remaining Cost (V=22)
                   → targets "Before Financial Data"
    mode="update": write col J (Post-Update EAC) and col M (Post-Update C51)
                   + Forecast Cost (V=22), Actual Cost (W=23), Remaining Cost (X=24)
                   → targets "Final Tab"
    """
    row_lookup = {}
    for xl_row in ws.iter_rows():
        cell_b = xl_row[1]          # column B = 0-based index 1
        if cell_b.value is not None:
            row_lookup[str(cell_b.value).strip()] = cell_b.row

    for row_data in rows:
        pid = row_data["project_id"]

        xl_row_num = None
        for key, rn in row_lookup.items():
            if pid in key or key in pid:
                xl_row_num = rn
                break

        if xl_row_num is None:
            print(f"  WARNING: project {pid} not found in column B of "
                  f"sheet '{ws.title}' — row skipped.")
            continue

        if mode == "create":
            # Write all FIELD_MAP values (cols D-P) + C51 (col Q)
            for aria_id, col_idx, is_percent in FIELD_MAP:
                val = row_data.get(aria_id)
                if val is not None and is_percent:
                    val = val / 100.0
                ws.cell(row=xl_row_num, column=col_idx, value=val)
            ws.cell(row=xl_row_num, column=C51_COL, value=row_data.get("c51"))
            # Forecast totals: T=20, U=21, V=22
            ws.cell(row=xl_row_num, column=20, value=row_data.get("forecast_cost"))
            ws.cell(row=xl_row_num, column=21, value=row_data.get("actual_cost"))
            ws.cell(row=xl_row_num, column=22, value=row_data.get("remaining_cost"))

        elif mode == "update":
            # Write col J (10) = Post-Update EAC, col M (13) = Post-Update C51
            ws.cell(row=xl_row_num, column=10, value=row_data.get("eac"))
            ws.cell(row=xl_row_num, column=13, value=row_data.get("c51"))
            # Forecast totals: V=22, W=23, X=24
            ws.cell(row=xl_row_num, column=22, value=row_data.get("forecast_cost"))
            ws.cell(row=xl_row_num, column=23, value=row_data.get("actual_cost"))
            ws.cell(row=xl_row_num, column=24, value=row_data.get("remaining_cost"))

        print(f"  Written row {xl_row_num} for project {pid} → sheet '{ws.title}'")


def build_excel(rows, output_path, mode):
    """
    mode="create" → copy template, write scraped data to "Before Financial Data".
    mode="update" → open existing file, write scraped data to "Final Tab" J & M
                    (same FIELD_MAP column positions, matched by project ID in col C).

    Columns A-C and R onward are never touched in either sheet.
    """
    if mode == "create":
        # ── Build from template ───────────────────────────────────────────────
        if TEMPLATE_PATH and os.path.exists(TEMPLATE_PATH):
            wb = load_workbook(TEMPLATE_PATH)
            print(f"  Template loaded: {TEMPLATE_PATH}")
            if "Before Financial Data" in wb.sheetnames:
                ws = wb["Before Financial Data"]
            else:
                ws = wb.create_sheet("Before Financial Data", 0)
        else:
            if TEMPLATE_PATH:
                print(f"  WARNING: Template not found at {TEMPLATE_PATH} — building fresh workbook.")
            wb = Workbook()
            ws = wb.active
            ws.title = "Before Financial Data"

        _write_rows_to_sheet(ws, rows, mode="create")

    elif mode == "update":
        # ── Open existing file and write to Final Tab ─────────────────────────
        wb = load_workbook(output_path)
        print(f"  Existing file opened for update: {output_path}")

        if "Final Tab" not in wb.sheetnames:
            print("  WARNING: 'Final Tab' sheet not found in existing file — "
                  "creating it now.")
            wb.create_sheet("Final Tab")

        ws = wb["Final Tab"]
        _write_rows_to_sheet(ws, rows, mode="update")

    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    wb.save(output_path)
    print(f"\n  Saved: {output_path}")


# ══════════════════════════════════════════════════════════════════════════════
#  MAIN
# ══════════════════════════════════════════════════════════════════════════════

def main(pause_for_login=True):
    """
    Scrape NetSuite and write the MJC capture workbook.

    Returns the run mode actually used: "create", "update" or "abort".
    """
    print("=" * 60)
    print("  Step 1 — NetSuite Financial Data Scraper")
    print("=" * 60)
    fc.reset_browser_state("Step 1")

    # ── Pre-flight: resolve output path and check existing file ───────────────
    # Folder: "<year> <MM> <month name> Forecasting"  e.g. "2026 09 September Forecasting"
    output_dir = fc.monthly_dir()

    # Filename: "MJC Capture for <month name> <year>.xlsx"
    filename    = fc.capture_filename()
    output_path = os.path.join(output_dir, filename)

    mode = check_output_file(output_path)

    if mode == "abort":
        print(f"\n  STOPPED — output file already exists and 'Final Tab' columns J & M")
        print(f"  are already populated. No data was changed.")
        print(f"  File: {output_path}")
        print("=" * 60)
        return mode

    print(f"\n  Output folder: {output_dir}")
    print(f"  Output file  : {filename}")
    print(f"  Run mode     : {mode.upper()}")
    if mode == "create":
        print(f"    create → write to 'Before Financial Data' (cols D-Q, T-V)")
    else:
        print(f"    update → write to 'Final Tab' (J, M, V-X)")

    options = Options()
    options.add_argument(f"--user-data-dir={fc.SELENIUM_PROFILE_DIR}")
    options.add_argument("--profile-directory=Default")

    driver = webdriver.Edge(options=options)
    driver.maximize_window()
    driver.set_page_load_timeout(60)

    # Manual login
    print(f"\n  Opening NetSuite ...")
    driver.get("https://3927086.app.netsuite.com")

    if pause_for_login:
        print(f"  Please log in within {LOGIN_WAIT_SECONDS} seconds.")
        deadline = time.time() + LOGIN_WAIT_SECONDS
        while time.time() < deadline:
            if ("app.netsuite.com" in driver.current_url
                    and "/login" not in driver.current_url):
                break
            time.sleep(2)
        else:
            print("  Login timeout — continuing anyway ...")

    time.sleep(3)

    # Load project list from the Configuration tab of the template
    try:
        projects = load_config(TEMPLATE_PATH)
    except (FileNotFoundError, ValueError) as exc:
        print(f"\n  ERROR: {exc}")
        driver.quit()
        return "error"

    results = []

    for project in projects:
        pid = project["id"]
        ts  = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        print(f"\n  {'─'*56}")
        print(f"  Project : {pid}")

        row = {"timestamp": ts, "project_id": pid, "_error": False,
               "c51": None, "eac": None,
               "forecast_cost": None, "actual_cost": None, "remaining_cost": None}

        if mode == "create":
            # ── CREATE: scrape Financial tab fields ───────────────────────────
            try:
                driver.get(project["url"])
                WebDriverWait(driver, PAGE_LOAD_TIMEOUT).until(
                    EC.presence_of_element_located((By.ID, "main_form"))
                )
                time.sleep(1)

                if not click_financial_tab(driver):
                    print(f"  WARNING: Could not open Financial tab.")
                    row["_error"] = True
                else:
                    print(f"  Financial tab open.")
                    time.sleep(1)
                    for aria_id, label in FIELDS:
                        val = get_field_value(driver, aria_id)
                        row[aria_id] = val
                        display = f"{val:,.2f}" if val is not None else "NOT FOUND"
                        print(f"    {label:<48} {display}")

            except Exception as exc:
                print(f"  ERROR (financial tab): {exc}")
                row["_error"] = True

            # ── CREATE: C51 (Before) ──────────────────────────────────────────
            try:
                row["c51"] = get_c51_total(driver, project.get("c51_url"))
            except Exception as exc:
                print(f"  ERROR (C51): {exc}")

            # ── CREATE: Forecast Cost / Actual Cost / Remaining Cost ──────────
            try:
                totals = get_forecast_totals(driver, project.get("forecast_url"))
                row.update(totals)
            except Exception as exc:
                print(f"  ERROR (forecast totals): {exc}")

        elif mode == "update":
            # ── UPDATE: Post-Update EAC from CURRENT_FORECAST URL ────────────
            try:
                row["eac"] = get_forecast_eac(driver, project.get("forecast_url"))
            except Exception as exc:
                print(f"  ERROR (EAC): {exc}")

            # ── UPDATE: Post-Update Contingency C51 ──────────────────────────
            try:
                row["c51"] = get_c51_total(driver, project.get("c51_url"))
            except Exception as exc:
                print(f"  ERROR (C51): {exc}")

            # ── UPDATE: Forecast Cost / Actual Cost / Remaining Cost ──────────
            try:
                totals = get_forecast_totals(driver, project.get("forecast_url"))
                row.update(totals)
            except Exception as exc:
                print(f"  ERROR (forecast totals): {exc}")

        results.append(row)
        time.sleep(SHORT_PAUSE)

    driver.quit()

    if not results:
        print("\nNo data collected.")
        return "error"

    build_excel(results, output_path, mode)

    ok    = sum(1 for r in results if not r["_error"])
    erred = len(results) - ok

    print(f"\n{'='*60}")
    if mode == "create":
        print(f"  COMPLETE — output file created.")
        print(f"  'Before Financial Data' tab has been populated (cols D-Q, T-V).")
    else:
        print(f"  COMPLETE — output file updated.")
        print(f"  'Final Tab' cols J (EAC), M (C51), V-X (Forecast/Actual/Remaining) populated.")
    print(f"  File             : {output_path}")
    print(f"  Projects written : {ok}  |  Skipped/errors : {erred}")
    print("=" * 60)

    return mode


if __name__ == "__main__":
    main()
