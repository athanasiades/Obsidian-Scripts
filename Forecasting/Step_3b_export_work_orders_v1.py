"""
Step_3b_export_work_orders_v1.py
================================
Downloads the NetSuite PO monitoring search ("AI PO Monitoring Project ID
Expected Receipt Date", saved search 11989) once per project, for the Work
Order rows Step 4 builds under each MAT cost code.

For each project on the Configuration tab:
  1. Opens the saved search.
  2. Types the project ID into the PROJECT ID filter (CU_Entity_ENTITYID) and
     moves focus away with TAB. ENTER is never pressed - NetSuite's own
     onchange handler reloads the page with the filter applied.
  3. Checks the filter really holds this project ID after the reload.
  4. Clicks "Export - Microsoft Excel" and waits (up to WO_DOWNLOAD_TIMEOUT_S)
     for the file. Downloads go through the same CDP staging folder as Step 3,
     so a page that dies mid-download cannot erase the file.
  5. Saves  <monthly dir>/<pid>/<pid> Work Orders Export <Month> <Year>.xlsx
     (.xls if NetSuite sends a legacy format).

Like every step, it starts by deleting the browser profile and caches, so you
will be asked to sign in.

Usage
-----
    python Step_3b_export_work_orders_v1.py              # every project
    python Step_3b_export_work_orders_v1.py P2501909     # just these
"""

import os
import shutil
import sys
import time

import forecast_common as fc
import Step_3_export_current_forecast_v18 as s3

from playwright.sync_api import (
    sync_playwright,
    TimeoutError as PWTimeoutError,
    Error as PWError,
)

WO_SEARCH_URL = (
    "https://3927086.app.netsuite.com/app/common/search/searchresults.nl"
    "?searchid=11989&whence="
)

PROJECT_FIELD_CSS   = "#CU_Entity_ENTITYID"
PROJECT_FIELD_XPATH = "/html/body/div[1]/div[4]/form[1]/div[2]/div/div[2]/div[1]/span[2]/span/input"

WO_DOWNLOAD_TIMEOUT_S = 300          # this export can be slow
FILTER_RELOAD_TIMEOUT_MS = 90_000


def project_field(page):
    loc = page.locator(PROJECT_FIELD_CSS)
    if loc.count():
        return loc.first
    return page.locator(f"xpath={PROJECT_FIELD_XPATH}").first


def apply_project_filter(page, project_id):
    """
    Type the project ID and TAB out. NetSuite's onchange reloads the page with
    the filter applied. Returns True once the reloaded page shows the ID.
    """
    s3.dismiss_launcher(page)
    field = project_field(page)
    field.wait_for(state="visible", timeout=s3.PAGE_LOAD_TIMEOUT_MS)

    current = (field.input_value() or "").strip()
    if current.upper() == project_id.upper():
        return True                                   # already filtered

    field.click()
    field.fill("")
    field.type(project_id, delay=40)

    try:
        with page.expect_navigation(wait_until="domcontentloaded",
                                    timeout=FILTER_RELOAD_TIMEOUT_MS):
            field.press("Tab")                        # NOT Enter
    except PWTimeoutError:
        # No reload seen; fire the field's own change handler once.
        try:
            with page.expect_navigation(wait_until="domcontentloaded",
                                        timeout=FILTER_RELOAD_TIMEOUT_MS):
                field.dispatch_event("change")
        except PWTimeoutError:
            pass

    # The reloaded page must carry the project ID in the filter.
    deadline = time.time() + 30
    while time.time() < deadline:
        try:
            s3.dismiss_launcher(page)
            value = (project_field(page).input_value(timeout=5000) or "").strip()
            if value.upper() == project_id.upper() and s3.export_button_ready(page):
                return True
        except PWError:
            pass
        time.sleep(1)
    return False


def finish_file(tmp_path, project_id):
    """Give the download its real extension and move it into place."""
    with open(tmp_path, "rb") as fh:
        head = fh.read(8)
    ext = ".xlsx" if head[:2] == b"PK" else ".xls"
    dest = fc.work_orders_path(project_id, ext)
    for other in (".xlsx", ".xls"):                   # drop an older copy
        old = fc.work_orders_path(project_id, other)
        if os.path.exists(old):
            os.remove(old)
    shutil.move(tmp_path, dest)
    return dest


def main(project_ids=None, open_when_done=True, pause_for_login=True):
    fc.banner("Step 3b - NetSuite Work Orders (PO monitoring) export")
    fc.reset_browser_state("Step 3b")

    projects = fc.load_config()
    if project_ids:
        wanted = {str(p).strip().upper() for p in project_ids}
        projects = [p for p in projects if p["id"].upper() in wanted]
    if not projects:
        print("No matching projects on the Configuration tab.")
        return [], []

    print(f"  Projects     : {len(projects)}")
    print(f"  Monthly dir  : {fc.monthly_dir()}")
    print(f"  Search       : {WO_SEARCH_URL}\n")

    s3.preflight()
    succeeded, failed = [], []

    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(
            s3.PROFILE_DIR,
            channel=s3.BROWSER_CHANNEL,
            headless=s3.HEADLESS,
            accept_downloads=False,          # Edge downloads natively (CDP)
        )
        context.set_default_timeout(s3.PAGE_LOAD_TIMEOUT_MS)
        page = context.pages[0] if context.pages else context.new_page()

        cdp = s3.arm_downloads(context, page, s3.DL_STAGING_DIR)
        print(f"  Downloads -> {s3.DL_STAGING_DIR}"
              f"{'' if cdp else '  (CDP unavailable; using ~/Downloads)'}\n")

        if pause_for_login:
            s3.wait_for_login(page, WO_SEARCH_URL)

        for i, project in enumerate(projects, start=1):
            pid = project["id"]
            print(f"[{i}/{len(projects)}] {pid}")
            try:
                page.goto(WO_SEARCH_URL, wait_until="domcontentloaded",
                          timeout=s3.PAGE_LOAD_TIMEOUT_MS)
                if not apply_project_filter(page, pid):
                    print("    FAILED: the PROJECT ID filter did not apply.\n")
                    failed.append(pid)
                    continue
                print("    Filter applied - exporting (this can take a while) ...")

                tmp = os.path.join(fc.project_dir(pid), f"_{pid}_work_orders.download")
                saved = s3.export_to(page, tmp, s3.DL_STAGING_DIR,
                                     timeout_s=WO_DOWNLOAD_TIMEOUT_S)
                if saved:
                    dest = finish_file(tmp, pid)
                    print(f"    Saved -> {pid}\\{os.path.basename(dest)}\n")
                    succeeded.append(pid)
                else:
                    print("    FAILED: no exported file arrived.\n")
                    failed.append(pid)
            except Exception as exc:                          # noqa: BLE001
                print(f"    FAILED: {exc}\n")
                failed.append(pid)

        context.close()

    print("=" * 66)
    print(f"  Step 3b done. {len(succeeded)} succeeded, {len(failed)} failed.")
    if failed:
        print("  Failed project IDs: " + ", ".join(failed))
    print("=" * 66)

    if open_when_done:
        fc.open_folder(fc.monthly_dir())
    return succeeded, failed


if __name__ == "__main__":
    main(project_ids=sys.argv[1:] or None)
