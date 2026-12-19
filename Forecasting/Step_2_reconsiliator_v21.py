"""
Step_2_reconsiliator_v21.py
===========================
Ticks the "MATCH ACTUALS" checkbox in NetSuite for every forecast row that is
still marked "No", for each project and each period being reconciled.

Changes in v21
--------------
* Before every run the browser profile and caches are deleted
  (forecast_common.reset_browser_state). Selenium uses its own profile folder,
  .selenium_profile beside the scripts, so there is one known folder to delete.

Changes from v10
----------------
1. PROJECT LIST FROM CONFIGURATION
   The hard-coded PROJECT_IDS list is gone. Projects come from the
   Configuration tab of MCJ_Capture_Template_v2.xlsx, and each project's
   CURRENT_FORECAST URL is used when one is present (falling back to the
   generic search URL built from the project ID).

2. MULTIPLE PERIODS PER RUN
   v10 reconciled only the previous month. If a month gets skipped, its rows
   stay unreconciled forever. v20 reconciles every month from
   MONTHS_TO_RECONCILE back up to last month, one period at a time.

       Running in September 2026 with MONTHS_TO_RECONCILE = 2
       -> reconciles 7/1/2026 and then 8/1/2026.

   Set MONTHS_TO_RECONCILE = 1 for a normal month where nothing was missed,
   or pin exact periods with PERIODS_OVERRIDE.

3. LAST-ROW BUG FIX
   In v10 the final qualifying row of a period was sometimes left unticked.
   NetSuite commits an inline edit when focus leaves the cell - usually when
   you click the *next* row - so the last edit had nothing to push it out, and
   a bare driver.refresh() could discard it. v20 fixes this three ways:

     a. After the last row is toggled, focus is explicitly moved off the
        editor (commit_pending_edit) before anything else happens.
     b. The page is then refreshed to force the save, with a longer settle.
     c. The period is re-scanned from scratch. If any row still reads "No",
        it is processed again. This repeats up to MAX_PASSES times, so a row
        that slips through one pass is caught by the next. A period is only
        reported complete once a full pass finds zero remaining "No" rows.

4. PER-PROJECT LOGGING
   A reconciliation log is written to
   <monthly dir>/<project id>/<project id> Reconciliation <Month> <Year>.log

Requirements
------------
    pip install selenium openpyxl
"""

import os
import time
from datetime import datetime

from selenium import webdriver
from selenium.webdriver.edge.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import (
    NoSuchElementException,
    TimeoutException,
    StaleElementReferenceException,
    ElementClickInterceptedException,
)

import forecast_common as fc

# ══════════════════════════════════════════════════════════════════════════════
#  DEBUG SETTINGS  <- toggle these before running
# ══════════════════════════════════════════════════════════════════════════════

DEBUG          = True   # True  -> verbose output | False -> silent production
DEBUG_MAX_ROWS = None   # Max rows per page in debug mode | None = no limit
DRY_RUN        = False  # True  -> never click checkboxes (safe test)
                        # False -> click checkboxes for real
DEBUG_PAUSE    = False  # True  -> pause after each project for your approval

# ══════════════════════════════════════════════════════════════════════════════
#  PERIODS TO RECONCILE
# ══════════════════════════════════════════════════════════════════════════════
#
#  MONTHS_TO_RECONCILE counts backwards from LAST month (never the current
#  one - the current month is still being forecast).
#
#      Run date        MONTHS_TO_RECONCILE   Periods reconciled
#      -----------     -------------------   ---------------------------
#      Sept 2026       1                     8/1/2026
#      Sept 2026       2                     7/1/2026, 8/1/2026   <- this run
#      Sept 2026       3                     6/1, 7/1, 8/1/2026
#
#  The August forecast was skipped, so September's run needs July AND August.
#  Set this back to 1 next month once you are caught up.
#
MONTHS_TO_RECONCILE = 2

#  Pin exact periods instead, e.g. ["7/1/2026", "8/1/2026"]. None = automatic.
PERIODS_OVERRIDE = None

#  How many verification passes per period before giving up (see fix #3).
MAX_PASSES = 3

# ══════════════════════════════════════════════════════════════════════════════
#  URLS / XPATHS  <- update if NetSuite changes its DOM
# ══════════════════════════════════════════════════════════════════════════════

NS_FORECAST_BASE = (
    "https://3927086.app.netsuite.com/app/common/search/searchresults.nl"
    "?rectype=943&searchtype=Custom"
    "&BNX_Entity_ENTITYID={pid}"
    "&BNX_Entity_ENTITYIDtype=IS"
    "&report=&grid=&searchid=11135"
)

FILTER_TOGGLE_XPATH = "/html/body/div[1]/div[4]/form[1]/div[2]/div/div[1]/span/span[1]"
FILTER_FROM_XPATH   = "/html/body/div[1]/div[4]/form[1]/div[2]/div/div[2]/div[4]/span[2]/span/input"
FILTER_TO_XPATH     = "/html/body/div[1]/div[4]/form[1]/div[2]/div/div[2]/div[7]/span[2]/span/input"

TABLE_BASE = "/html/body/div[1]/div[4]/form[2]/div[1]/table/tbody"
MATCH_COL  = 22   # td index for "MATCH ACTUALS"

# Seconds to wait after a refresh before trusting the page again.
REFRESH_SETTLE = 5

# ══════════════════════════════════════════════════════════════════════════════
#  LOGGING HELPERS
# ══════════════════════════════════════════════════════════════════════════════

_log_lines = []


def dbg(msg, level="INFO"):
    if DEBUG:
        tag = {
            "INFO": "  [DBG]",
            "WARN": "  [WRN]",
            "PASS": "  [OK ]",
            "FAIL": "  [ERR]",
        }.get(level, "  [DBG]")
        print(f"{tag} {msg}")


def log(msg):
    print(msg)
    _log_lines.append(str(msg))


def write_project_log(project_id):
    """Flush the collected log lines to the project's subfolder."""
    if not _log_lines:
        return
    month, year = fc.month_year()
    path = os.path.join(
        fc.project_dir(project_id),
        f"{project_id} Reconciliation {month} {year}.log",
    )
    try:
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(f"\n===== Run {datetime.now():%Y-%m-%d %H:%M:%S} =====\n")
            fh.write("\n".join(_log_lines) + "\n")
        dbg(f"  Log written: {path}")
    except Exception as exc:                                # noqa: BLE001
        dbg(f"  Could not write log: {exc}", "WARN")
    _log_lines.clear()


# ══════════════════════════════════════════════════════════════════════════════
#  SELENIUM HELPERS
# ══════════════════════════════════════════════════════════════════════════════

def wait_for(driver, by, value, timeout=20):
    return WebDriverWait(driver, timeout).until(
        EC.presence_of_element_located((by, value))
    )


def wait_clickable(driver, by, value, timeout=20):
    return WebDriverWait(driver, timeout).until(
        EC.element_to_be_clickable((by, value))
    )


def scroll_to(driver, element):
    driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", element)
    time.sleep(0.4)


def dump_element(driver, xpath, label):
    if not DEBUG:
        return
    try:
        el = driver.find_element(By.XPATH, xpath)
        dbg(f"{label}:")
        dbg(f"  tag   = {el.tag_name}")
        dbg(f"  text  = '{el.text.strip()}'")
        dbg(f"  class = '{el.get_attribute('class')}'")
        dbg(f"  id    = '{el.get_attribute('id')}'")
    except NoSuchElementException:
        dbg(f"{label}: *** NOT FOUND at {xpath} ***", "WARN")


def dump_row(driver, table_base, row_idx, num_cols=23):
    if not DEBUG:
        return
    cells = []
    for col in range(1, num_cols + 1):
        try:
            cell = driver.find_element(
                By.XPATH, f"{table_base}/tr[{row_idx}]/td[{col}]"
            )
            cells.append(f"td[{col}]='{cell.text.strip()[:30]}'")
        except NoSuchElementException:
            cells.append(f"td[{col}]=<missing>")
    dbg(f"  Row {row_idx}: {' | '.join(cells)}")


def dismiss_launcher(driver):
    """Hide the Oracle Guided Learning iframe that intercepts clicks."""
    try:
        driver.execute_script("""
            var el = document.getElementById('launcher');
            if (el) {
                el.style.display       = 'none';
                el.style.visibility    = 'hidden';
                el.style.pointerEvents = 'none';
            }
        """)
        dbg("  Oracle launcher iframe hidden.")
    except Exception as e:                                  # noqa: BLE001
        dbg(f"  Could not hide launcher iframe: {e}", "WARN")


def safe_click(driver, element, label="element"):
    """Normal click first; JS click if something intercepts it."""
    try:
        element.click()
        dbg(f"  Normal click succeeded on {label}.")
    except ElementClickInterceptedException:
        dbg(f"  Normal click intercepted on {label} - JS fallback.", "WARN")
        dismiss_launcher(driver)
        driver.execute_script("arguments[0].click();", element)
        dbg(f"  JS click executed on {label}.")


def nl_checkbox_click(driver, checkbox_span):
    """
    Trigger NetSuite's NLCheckboxOnClick handler on the checkbox span.
    This updates both the visible checkbox AND the hidden send field.
    """
    try:
        result = driver.execute_script(
            "return NLCheckboxOnClick(arguments[0]);", checkbox_span
        )
        dbg(f"  NLCheckboxOnClick() called -> result={result}")
    except Exception as e:                                  # noqa: BLE001
        dbg(f"  NLCheckboxOnClick() failed ({e}) - JS click on span.", "WARN")
        driver.execute_script("arguments[0].click();", checkbox_span)
        dbg("  JS click on span executed.")


def checkbox_is_checked(driver, checkbox_span):
    try:
        cb = checkbox_span.find_element(By.XPATH, ".//input[@type='checkbox']")
        return cb.is_selected()
    except NoSuchElementException:
        return False


# ══════════════════════════════════════════════════════════════════════════════
#  LAST-ROW FIX  -  commit a pending inline edit before leaving the page
# ══════════════════════════════════════════════════════════════════════════════

def commit_pending_edit(driver):
    """
    Force NetSuite to commit the inline edit that is currently open.

    NetSuite writes an inline edit back when the editor loses focus, which
    normally happens because you clicked the next row. The last row of a page
    has no "next click", so v10 sometimes lost it. Here we deliberately blur
    the editor before refreshing:

      1. Send TAB to the active element (NetSuite's own commit path).
      2. Click a neutral, non-editable cell in the header row.
      3. Blur whatever still holds focus, via JS.
    """
    # 1 - TAB out of the active editor
    try:
        active = driver.switch_to.active_element
        active.send_keys(Keys.TAB)
        dbg("  Commit: TAB sent to active editor.")
        time.sleep(0.6)
    except Exception as e:                                  # noqa: BLE001
        dbg(f"  Commit: TAB failed ({e}).", "WARN")

    # 2 - click a neutral cell (header row, first column) to move focus away
    try:
        dismiss_launcher(driver)
        neutral = driver.find_element(By.XPATH, f"{TABLE_BASE}/tr[1]/td[1]")
        driver.execute_script("arguments[0].click();", neutral)
        dbg("  Commit: neutral cell clicked to blur the editor.")
        time.sleep(0.8)
    except Exception as e:                                  # noqa: BLE001
        dbg(f"  Commit: neutral click failed ({e}).", "WARN")

    # 3 - belt and braces: blur whatever still has focus
    try:
        driver.execute_script(
            "if (document.activeElement && document.activeElement.blur) "
            "{ document.activeElement.blur(); }"
        )
        dbg("  Commit: activeElement blurred.")
        time.sleep(0.5)
    except Exception as e:                                  # noqa: BLE001
        dbg(f"  Commit: blur failed ({e}).", "WARN")


# ══════════════════════════════════════════════════════════════════════════════
#  FILTER HELPERS
# ══════════════════════════════════════════════════════════════════════════════

def expand_filters(driver):
    dbg("Checking filter panel state...")
    try:
        toggle   = wait_clickable(driver, By.XPATH, FILTER_TOGGLE_XPATH, timeout=10)
        expanded = toggle.get_attribute("aria-expanded")
        dbg(f"  Filter toggle aria-expanded='{expanded}'")
        if expanded != "true":
            scroll_to(driver, toggle)
            toggle.click()
            log("  Filter panel expanded.")
            time.sleep(1)
        else:
            log("  Filter panel already expanded.")
    except TimeoutException:
        log("  Filter toggle not found - filters may already be visible.")


def set_field_silent(driver, xpath, value):
    """Set an input value via JS without firing onchange (no page reload)."""
    el = wait_clickable(driver, By.XPATH, xpath, timeout=15)
    scroll_to(driver, el)
    driver.execute_script("arguments[0].value = arguments[1];", el, value)
    dbg(f"  Silent-set '{el.get_attribute('id')}' -> '{value}'")


def set_field_and_trigger(driver, xpath, value):
    """Type a value and send TAB to fire NetSuite's onchange -> page reloads."""
    el = wait_clickable(driver, By.XPATH, xpath, timeout=15)
    scroll_to(driver, el)
    el.click()
    el.clear()
    el.send_keys(value)
    dbg(f"  Typed '{value}' into '{el.get_attribute('id')}'")
    el = driver.find_element(By.XPATH, xpath)   # re-fetch before TAB
    el.send_keys(Keys.TAB)
    dbg("  TAB sent - NetSuite onchange will reload the page")


def apply_period_filter(driver, period):
    """
    Apply a single-month period filter. FROM is set silently (no onchange, so
    no stale elements) and only TO triggers the reload - the v10 behaviour that
    avoids StaleElementReferenceException.
    """
    log(f"  Applying period filter: {period}")
    expand_filters(driver)

    dbg("  Setting FROM field (silent)...")
    dump_element(driver, FILTER_FROM_XPATH, "FROM date input")
    set_field_silent(driver, FILTER_FROM_XPATH, period)
    time.sleep(0.5)

    dbg("  Setting TO field (trigger)...")
    dump_element(driver, FILTER_TO_XPATH, "TO date input")
    set_field_and_trigger(driver, FILTER_TO_XPATH, period)

    log("  Filter submitted - waiting for page reload...")
    time.sleep(4)
    dbg(f"  URL after filter: {driver.current_url}")


# ══════════════════════════════════════════════════════════════════════════════
#  ROW PROCESSING
# ══════════════════════════════════════════════════════════════════════════════

def count_table_rows(driver):
    return len(driver.find_elements(By.XPATH, f"{TABLE_BASE}/tr"))


def count_unreconciled(driver):
    """How many rows still read 'No' in the MATCH ACTUALS column."""
    remaining = 0
    for row_idx in range(1, count_table_rows(driver) + 1):
        try:
            cell = driver.find_element(
                By.XPATH, f"{TABLE_BASE}/tr[{row_idx}]/td[{MATCH_COL}]"
            )
            if cell.text.strip() == "No":
                remaining += 1
        except (NoSuchElementException, StaleElementReferenceException):
            continue
    return remaining


def process_page(driver, project_id):
    """
    Walk every row in the already-filtered table and tick MATCH ACTUALS
    wherever it reads "No".

    Returns (rows_ticked, last_row_index).
    """
    dismiss_launcher(driver)

    total_rows = count_table_rows(driver)
    row_limit  = (
        DEBUG_MAX_ROWS
        if (DEBUG and DEBUG_MAX_ROWS is not None)
        else total_rows
    )

    log(f"  Total rows in filtered table: {total_rows}")
    if DEBUG and DEBUG_MAX_ROWS is not None:
        log(f"  Debug row limit: processing first {row_limit} rows only")

    if total_rows == 0:
        log("  No rows found after filtering - nothing to reconcile.")
        return 0, None

    rows_processed     = 0
    last_processed_row = None

    for row_idx in range(1, row_limit + 1):

        match_span_xpath = (
            f"{TABLE_BASE}/tr[{row_idx}]/td[{MATCH_COL}]"
            "/span[contains(@class,'listEditSpan')]"
        )
        match_cell_xpath    = f"{TABLE_BASE}/tr[{row_idx}]/td[{MATCH_COL}]"
        checkbox_span_xpath = f"{TABLE_BASE}/tr[{row_idx}]/td[{MATCH_COL}]/span/div/span"

        dbg(f"-- Row {row_idx} of {row_limit} ------------------------")
        dump_row(driver, TABLE_BASE, row_idx)

        # -- Read MATCH ACTUALS ------------------------------------------------
        try:
            match_span  = driver.find_element(By.XPATH, match_span_xpath)
            match_value = match_span.text.strip()
            dbg(f"  td[{MATCH_COL}] MATCH ACTUALS = '{match_value}'")
        except NoSuchElementException:
            dbg("  listEditSpan not found - falling back to raw cell text", "WARN")
            try:
                match_cell  = driver.find_element(By.XPATH, match_cell_xpath)
                match_value = match_cell.text.strip()
                dbg(f"  td[{MATCH_COL}] raw text = '{match_value}'")
            except NoSuchElementException:
                dbg(f"  td[{MATCH_COL}] NOT FOUND - skipping row {row_idx}", "WARN")
                continue

        # -- Skip rows already Yes ---------------------------------------------
        if match_value != "No":
            dbg(f"  Row {row_idx}: already '{match_value}' - skipping.")
            continue

        log(f"  Row {row_idx}: MATCH ACTUALS = 'No' -> will check")

        # -- DRY RUN guard -----------------------------------------------------
        if DRY_RUN:
            log(f"    DRY RUN - would check checkbox for row {row_idx}")
            rows_processed += 1
            continue

        # -- Step 1: Click the listEditSpan to open inline edit -----------------
        dismiss_launcher(driver)
        try:
            scroll_to(driver, match_span)
            dbg(f"  Clicking listEditSpan for row {row_idx}...")
            safe_click(driver, match_span, f"listEditSpan row {row_idx}")
            time.sleep(1)
        except (NoSuchElementException, StaleElementReferenceException) as e:
            dbg(f"  Could not click listEditSpan: {e}", "WARN")
            continue

        # -- Step 2: Find the checkbox span and call NLCheckboxOnClick ----------
        try:
            checkbox_span = WebDriverWait(driver, 8).until(
                EC.presence_of_element_located((By.XPATH, checkbox_span_xpath))
            )
            before = checkbox_is_checked(driver, checkbox_span)
            dbg(f"  Checkbox state BEFORE click: checked={before}")

            dismiss_launcher(driver)
            scroll_to(driver, checkbox_span)
            nl_checkbox_click(driver, checkbox_span)
            time.sleep(0.5)

            after = checkbox_is_checked(driver, checkbox_span)
            dbg(f"  Checkbox state AFTER click: checked={after}")

            if after or (not before and not after):
                log(f"    Checkbox toggled for row {row_idx}.")
                rows_processed    += 1
                last_processed_row = row_idx
            else:
                log(f"    Row {row_idx}: checkbox state unchanged "
                    f"(before={before}, after={after}).")

            time.sleep(0.3)

        except TimeoutException:
            log(f"  Row {row_idx}: checkbox span did not appear after clicking 'No'.")
            try:
                mc = driver.find_element(By.XPATH, match_cell_xpath)
                dbg(f"  innerHTML of td[{MATCH_COL}]: "
                    f"{mc.get_attribute('innerHTML')[:600]}")
            except Exception:                               # noqa: BLE001
                pass

    # -- LAST-ROW FIX: commit the final edit, then force the save --------------
    if last_processed_row is not None and not DRY_RUN:
        log(f"  Last qualifying row was {last_processed_row} - committing edit...")
        commit_pending_edit(driver)
        driver.refresh()
        time.sleep(REFRESH_SETTLE)
        log("  Page refreshed - last row's value pushed to NetSuite.")
    elif rows_processed == 0:
        log("  No rows needed checking - no refresh required.")

    return rows_processed, last_processed_row


def reconcile_period(driver, project_id, url, period):
    """
    Reconcile one project for one period, verifying afterwards.

    Each pass re-navigates, re-applies the filter and re-scans from scratch.
    Passes continue until a scan finds no remaining "No" rows or MAX_PASSES is
    reached. This is what guarantees the final row of a period gets ticked.
    """
    total_ticked = 0

    for attempt in range(1, MAX_PASSES + 1):
        log(f"\n  --- {project_id} | period {period} | pass {attempt}/{MAX_PASSES} ---")

        driver.get(url)
        time.sleep(3)

        try:
            wait_for(driver, By.XPATH, TABLE_BASE, timeout=20)
        except TimeoutException:
            log(f"  Results table not found for {project_id} - skipping period.")
            return total_ticked

        try:
            apply_period_filter(driver, period)
        except Exception as e:                              # noqa: BLE001
            log(f"  Filter application failed for {project_id}: {e}")
            return total_ticked

        try:
            wait_for(driver, By.XPATH, TABLE_BASE, timeout=20)
        except TimeoutException:
            log(f"  Filtered table not found for {project_id} - skipping period.")
            return total_ticked

        driver.execute_script("window.scrollTo(0,0);")
        time.sleep(0.5)

        remaining_before = count_unreconciled(driver)
        log(f"  Rows still marked 'No' before this pass: {remaining_before}")

        if remaining_before == 0:
            if attempt == 1:
                log(f"  Nothing to reconcile for {period}.")
            else:
                log(f"  Verified: no rows left unreconciled for {period}.")
            return total_ticked

        ticked, _ = process_page(driver, project_id)
        total_ticked += ticked
        log(f"  Pass {attempt}: {ticked} row(s) ticked.")

        if DRY_RUN:
            log("  DRY RUN - stopping after one pass (nothing was saved).")
            return total_ticked

        if ticked == 0:
            # Rows read "No" but none could be toggled - another pass will not
            # help, so stop rather than looping.
            log(f"  {remaining_before} row(s) still read 'No' but none could be "
                f"toggled. Check {project_id} / {period} manually.")
            return total_ticked

    # Fell out of the loop: one final verification scan.
    remaining = count_unreconciled(driver)
    if remaining:
        log(f"  WARNING: {remaining} row(s) still unreconciled for "
            f"{project_id} / {period} after {MAX_PASSES} passes.")
    return total_ticked


# ══════════════════════════════════════════════════════════════════════════════
#  MAIN
# ══════════════════════════════════════════════════════════════════════════════

def resolve_periods():
    """The list of NetSuite period strings this run should reconcile."""
    if PERIODS_OVERRIDE:
        return list(PERIODS_OVERRIDE)
    return [fc.netsuite_period(d) for d in fc.previous_months(MONTHS_TO_RECONCILE)]


def main(pause_for_login=True):
    fc.banner("Step 2 - NetSuite Reconciliator")
    fc.reset_browser_state("Step 2")

    projects = fc.load_config()
    periods  = resolve_periods()

    log(f"  Today               : {fc.today()}")
    log(f"  Periods to reconcile: {', '.join(periods)}")
    log(f"  Projects to process : {len(projects)}")
    log(f"  DEBUG={DEBUG}  DRY_RUN={DRY_RUN}  "
        f"MAX_PASSES={MAX_PASSES}  DEBUG_MAX_ROWS={DEBUG_MAX_ROWS}\n")

    options = Options()
    options.add_argument(f"--user-data-dir={fc.SELENIUM_PROFILE_DIR}")
    options.add_argument("--profile-directory=Default")

    driver = webdriver.Edge(options=options)
    driver.maximize_window()
    driver.get("https://3927086.app.netsuite.com")

    if pause_for_login:
        log("Browser opened. Please log in to NetSuite if prompted.")
        input("Press ENTER here once you are fully logged in...")

    grand_total = 0

    for proj_num, project in enumerate(projects, start=1):
        project_id = project["id"]
        url = project.get("forecast_url") or NS_FORECAST_BASE.format(pid=project_id)

        log(f"\n{'=' * 66}")
        log(f"  PROJECT {proj_num} of {len(projects)}  -  {project_id}")
        log(f"  URL: {url}")
        log(f"{'=' * 66}")

        project_total = 0
        for period in periods:
            try:
                project_total += reconcile_period(driver, project_id, url, period)
            except Exception as e:                          # noqa: BLE001
                log(f"  ERROR reconciling {project_id} / {period}: {e}")

        grand_total += project_total
        log(f"\n  Rows reconciled for {project_id}: {project_total}")
        write_project_log(project_id)

        if DEBUG_PAUSE:
            log(f"\n  DEBUG_PAUSE is ON.")
            log(f"  Inspect the browser to verify {project_id} was saved correctly.")
            response = input(
                "  Press ENTER to continue to the next project, or type 'stop': "
            ).strip().lower()
            if response == "stop":
                log("  Stopping at user request.")
                break

    log(f"\n{'=' * 66}")
    log(f"  Step 2 complete.")
    log(f"    Periods applied : {', '.join(periods)}")
    log(f"    Total reconciled: {grand_total}")
    if DRY_RUN:
        log("    DRY RUN - no checkboxes were actually clicked.")
    log(f"{'=' * 66}")

    if pause_for_login:
        input("Press ENTER to close the browser...")
    driver.quit()

    return grand_total


if __name__ == "__main__":
    main()
