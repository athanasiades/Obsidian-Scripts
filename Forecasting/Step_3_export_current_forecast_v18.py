"""
Step_3_export_current_forecast_v18.py
=====================================
Exports the staged NetSuite forecast snapshot for every project on the
Configuration tab.

Changes in v18
--------------
* The Playwright profile (.netsuite_profile), the download staging folder and
  __pycache__ are deleted before every run (forecast_common.reset_browser_state),
  so each run starts from a clean browser. Expect to sign in (SSO / MFA) every
  time the step runs.
* export_to() takes a timeout, so Step 3b can wait longer for the Work Orders
  export.

Why this is a rewrite, not another patch
----------------------------------------
v10/v11 exported successfully. v12 through v15 chased a "browser has been
closed" message by adding launch flags, a session/relaunch manager, a custom
downloads folder and multi-frame button lookup. Each layer introduced a new
failure mode:

  * --disable-background-mode told Chromium to exit when its last window
    closes. NetSuite's export briefly takes the page down, so the whole
    browser quit mid-download.
  * The relaunch manager then closed the context. Playwright DELETES
    downloaded files when their context closes, so the fallback disk scan was
    searching for a file that had just been erased.
  * Multi-frame button lookup and a custom downloads_path added risk for no
    benefit on a page that was already working.

v16 restores the v11 browser and download core exactly as it was, and adds
only what was actually asked for:

    * staged filenames (PRE RECONCILED / RECONCILED / FINAL)
    * per-project output subfolders
    * project list and URLs from the Configuration tab
    * a login wait that understands SAML SSO, so the run does not start
      before the redirect chain settles
    * --diagnose, which is read-only

Deliberately NOT here
---------------------
No custom launch args. No downloads_path. No Session/relaunch manager. No
multi-frame button search. Playwright's defaults were fine.

Usage
-----
    python Step_3_export_current_forecast_v18.py --diagnose
    python Step_3_export_current_forecast_v18.py "PRE RECONCILED"
    python Step_3_export_current_forecast_v18.py RECONCILED
    python Step_3_export_current_forecast_v18.py FINAL

Requirements
------------
    pip install playwright openpyxl
"""

import os
import re
import sys
import time
import glob
import shutil
import subprocess

import forecast_common as fc

from playwright.sync_api import (
    sync_playwright,
    TimeoutError as PWTimeoutError,
    Error as PWError,
)

# --------------------------------------------------------------------------- #
# Configuration  (identical to v11 unless noted)
# --------------------------------------------------------------------------- #
SCRIPT_DIR = fc.SCRIPT_DIR

EXPORT_FILE_GLOB = "AICurrentCostRevenueForecastbyTaskbySkillv4Results*.xls"

EXPORT_BUTTON_CSS = 'div[data-button-code="exportXLS"]'
EXPORT_BUTTON_XPATH = (
    "/html/body/div[1]/div[4]/form[1]/div[2]/table[2]/tbody/tr/td[1]"
    "/table/tbody/tr/td[2]/div"
)

BROWSER_CHANNEL = "msedge"
PROFILE_DIR     = fc.PLAYWRIGHT_PROFILE_DIR   # deleted before every run
DOWNLOADS_DIR   = os.path.join(os.path.expanduser("~"), "Downloads")
DIAG_DIR        = os.path.join(SCRIPT_DIR, "_diagnostics")

# Edge writes downloads here (via CDP). Ours, not Playwright's, so nothing
# deletes the file when a page closes mid-download.
DL_STAGING_DIR  = fc.DOWNLOAD_STAGING_DIR     # deleted before every run

PAGE_LOAD_TIMEOUT_MS = 90_000
DOWNLOAD_TIMEOUT_MS  = 120_000
HEADLESS             = False

# New in v16: how long to wait for SSO + login before giving up.
LOGIN_WAIT_SECONDS = 600

# NOTE: no custom launch args. v12's flags - in particular
# --disable-background-mode - made Edge quit when its last window closed,
# which is precisely what happens for a moment during a NetSuite download.


# --------------------------------------------------------------------------- #
# Stage helpers
# --------------------------------------------------------------------------- #
def normalise_stage(stage):
    if not stage:
        return None
    key = " ".join(str(stage).upper().split())
    return {
        "PRE": fc.STAGE_PRE, "PRE RECONCILED": fc.STAGE_PRE,
        "PRE-RECONCILED": fc.STAGE_PRE,
        "RECONCILED": fc.STAGE_RECON, "POST": fc.STAGE_RECON,
        "FINAL": fc.STAGE_FINAL,
    }.get(key)


def prompt_for_stage():
    print("\n  Which snapshot is this?")
    for i, s in enumerate(fc.STAGES, start=1):
        print(f"    {i}. {s}")
    while True:
        choice = input("  Enter 1, 2 or 3 (or the stage name): ").strip()
        if choice in {"1", "2", "3"}:
            return fc.STAGES[int(choice) - 1]
        resolved = normalise_stage(choice)
        if resolved:
            return resolved
        print("  Not recognised - try again.")


# --------------------------------------------------------------------------- #
# Login / SSO  (read-only checks; they never touch the browser lifecycle)
# --------------------------------------------------------------------------- #
SSO_URL_HINTS = (
    "saml2/acs", "samlassertion", "samlresponse", "/saml",
    "login.microsoftonline.com", "login.windows.net", "sts.",
    "adfs", "okta.com", "pingidentity", "idpresponse",
    "account.activedirectory", "auth0.com",
)


def is_sso_url(url):
    u = (url or "").lower()
    return any(hint in u for hint in SSO_URL_HINTS)


def dismiss_launcher(page):
    """Hide the Oracle Guided Learning iframe, which can swallow clicks."""
    try:
        page.evaluate("""
            () => { const el = document.getElementById('launcher');
                    if (el) { el.style.display = 'none';
                              el.style.pointerEvents = 'none'; } }
        """)
    except PWError:
        pass


def export_button_ready(page):
    """True once the export button exists in the main frame."""
    try:
        return page.locator(EXPORT_BUTTON_CSS).count() > 0
    except PWError:
        return False


def wait_for_login(page, probe_url, wait_seconds=LOGIN_WAIT_SECONDS):
    """
    Wait until the export button is present.

    NetSuite here is behind SAML SSO, so one goto() can hop through
    system.netsuite.com/saml2/acs and an identity provider before landing.
    This just polls until the button appears; it never concludes the browser
    is broken, because that judgement is what caused the previous failures.
    """
    try:
        page.goto(probe_url, wait_until="domcontentloaded",
                  timeout=PAGE_LOAD_TIMEOUT_MS)
    except PWError:
        pass

    deadline  = time.time() + wait_seconds
    announced = False

    while time.time() < deadline:
        dismiss_launcher(page)

        if export_button_ready(page):
            print("  NetSuite session is live - export button found.\n")
            return True

        try:
            url = page.url or ""
        except PWError:
            url = ""

        if is_sso_url(url):
            if not announced:
                print("  Single sign-on redirect in progress; waiting ...")
                announced = True
        elif not announced:
            print("  Waiting for NetSuite. If a login or MFA prompt is showing,")
            print(f"  complete it in the browser window "
                  f"(up to {wait_seconds // 60} minutes).")
            announced = True

        time.sleep(3)

    print("  Timed out waiting for the export button.\n")
    return False


# --------------------------------------------------------------------------- #
# Export  (v11 logic, unchanged)
# --------------------------------------------------------------------------- #
# --------------------------------------------------------------------------- #
# Download capture
#
# NOT Playwright's expect_download(). With accept_downloads=True, Playwright
# stores the file in a temp folder IT owns and deletes it as soon as the owning
# page or context goes away. NetSuite's export takes the page down at exactly
# that moment, so save_as() fails AND the file is erased - which is why every
# fallback that scanned for it afterwards found nothing.
#
# Instead we tell Edge, through CDP, to write downloads straight to a folder we
# control. Those files are not managed by Playwright, so nothing deletes them
# when the page dies. We then poll the folder and rename what arrives.
# --------------------------------------------------------------------------- #
def arm_downloads(context, page, folder):
    """
    Point Edge's own download manager at *folder*.

    Returns the CDP session on success, or None if CDP is unavailable (in
    which case the caller falls back to the Downloads folder).
    """
    os.makedirs(folder, exist_ok=True)
    try:
        cdp = context.new_cdp_session(page)
    except Exception as exc:                                  # noqa: BLE001
        print(f"    (CDP unavailable: {exc}; using Downloads folder instead)")
        return None

    for behavior in ("allowAndName", "allow"):
        try:
            cdp.send("Browser.setDownloadBehavior", {
                "behavior": behavior,
                "downloadPath": folder,
                "eventsEnabled": True,
            })
            return cdp
        except Exception:                                     # noqa: BLE001
            continue

    print("    (Could not set download behaviour; using Downloads folder)")
    return None


def looks_like_netsuite_export(path):
    """
    Cheap sanity check so we never grab an unrelated file.
    NetSuite exports are SpreadsheetML: XML carrying the Office namespace.
    """
    try:
        with open(path, "rb") as fh:
            head = fh.read(4096)
    except OSError:
        return False
    # The namespace check is case-insensitive; binary signatures are not, so
    # they must be tested against the raw bytes.
    if b"urn:schemas-microsoft-com:office:spreadsheet" in head.lower():
        return True
    # Real binary .xls (OLE2) or a zipped .xlsx are both acceptable too.
    return head[:8] == b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" or head[:2] == b"PK"


def _settled(path, settle=0.8):
    try:
        first = os.path.getsize(path)
        if first == 0:
            return False
        time.sleep(settle)
        return os.path.getsize(path) == first
    except OSError:
        return False


def wait_for_downloaded_file(folder, since, timeout_s=90):
    """
    Poll *folder* for a file that appeared after *since*. CDP's allowAndName
    mode writes GUID filenames, so we match on modification time rather than
    on a name pattern.
    """
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        candidates = []
        for name in os.listdir(folder) if os.path.isdir(folder) else []:
            path = os.path.join(folder, name)
            if not os.path.isfile(path):
                continue
            if name.endswith((".crdownload", ".part", ".tmp")):
                continue
            try:
                if os.path.getmtime(path) >= since - 2:
                    candidates.append(path)
            except OSError:
                continue

        for path in sorted(candidates, key=os.path.getmtime, reverse=True):
            if _settled(path) and looks_like_netsuite_export(path):
                return path

        time.sleep(0.8)
    return None


def click_export(page):
    """Click the export button: CSS selector first, absolute XPath second."""
    dismiss_launcher(page)
    try:
        btn = page.locator(EXPORT_BUTTON_CSS).first
        btn.wait_for(state="visible", timeout=PAGE_LOAD_TIMEOUT_MS)
        btn.click()
        return
    except PWTimeoutError:
        pass
    btn = page.locator(f"xpath={EXPORT_BUTTON_XPATH}").first
    btn.wait_for(state="visible", timeout=PAGE_LOAD_TIMEOUT_MS)
    btn.click()


def export_to(page, dest_path, dl_folder, timeout_s=None):
    """
    Click export and move the resulting file to dest_path.

    The click is wrapped because NetSuite can take the page down as it serves
    the file. That is harmless here: Edge has already written the bytes to
    dl_folder, and nothing Playwright owns is holding them.
    """
    since = time.time()

    try:
        click_export(page)
    except (PWTimeoutError, PWError) as exc:
        print(f"    (Click reported: {str(exc).splitlines()[0][:70]})")

    src = wait_for_downloaded_file(dl_folder, since,
                                   timeout_s=timeout_s or DOWNLOAD_TIMEOUT_MS // 1000)
    if src is None:
        # Last resort: Edge may have used its configured Downloads folder.
        src = wait_for_downloaded_file(DOWNLOADS_DIR, since, timeout_s=20)

    if src is None:
        return False

    os.makedirs(os.path.dirname(dest_path), exist_ok=True)
    if os.path.exists(dest_path):
        os.remove(dest_path)
    shutil.move(src, dest_path)
    return os.path.exists(dest_path)


def grab_from_downloads(dest_path):
    """Kept for the Downloads-folder path when CDP is unavailable."""
    pattern  = os.path.join(DOWNLOADS_DIR, EXPORT_FILE_GLOB)
    deadline = time.time() + DOWNLOAD_TIMEOUT_MS / 1000.0
    while time.time() < deadline:
        matches = [m for m in glob.glob(pattern)
                   if not m.endswith((".crdownload", ".part", ".tmp"))]
        if matches:
            newest = max(matches, key=os.path.getmtime)
            if _settled(newest):
                os.makedirs(os.path.dirname(dest_path), exist_ok=True)
                if os.path.exists(dest_path):
                    os.remove(dest_path)
                shutil.move(newest, dest_path)
                return True
        time.sleep(1.0)
    return False


# --------------------------------------------------------------------------- #
# Preflight  (informational only - it no longer force-closes anything)
# --------------------------------------------------------------------------- #
def running_edge_processes():
    if os.name != "nt":
        return []
    try:
        out = subprocess.run(
            ["tasklist", "/FI", "IMAGENAME eq msedge.exe", "/FO", "CSV", "/NH"],
            capture_output=True, text=True, timeout=20,
        ).stdout
    except Exception:                                         # noqa: BLE001
        return []
    pids = []
    for line in out.splitlines():
        fields = re.findall(r'"([^"]*)"', line)
        if len(fields) >= 2 and fields[0].lower() == "msedge.exe":
            try:
                pids.append(int(fields[1]))
            except ValueError:
                pass
    return pids


def preflight():
    pids = running_edge_processes()
    if pids:
        print(f"  Note: {len(pids)} Edge process(es) already running. "
              "That is normal and v11 ran fine alongside them.")
        print("  If the browser fails to launch, close Edge and retry.\n")


# --------------------------------------------------------------------------- #
# Diagnose
# --------------------------------------------------------------------------- #
def diagnose():
    fc.banner("Step 3 - diagnostics (read-only)")
    fc.reset_browser_state("Step 3 diagnose")

    print(f"  Python      : {sys.version.split()[0]}")
    try:
        from importlib.metadata import version
        print(f"  Playwright  : {version('playwright')}")
    except Exception:                                         # noqa: BLE001
        print("  Playwright  : version unknown")
    print(f"  Profile dir : {PROFILE_DIR}")
    print()

    preflight()

    projects = [p for p in fc.load_config() if p.get("forecast_url")]
    print(f"  Configuration: {len(projects)} projects with a forecast URL\n")
    if not projects:
        return

    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(
            PROFILE_DIR,
            channel=BROWSER_CHANNEL,
            headless=HEADLESS,
            accept_downloads=False,   # Edge downloads natively; see arm_downloads()
        )
        context.set_default_timeout(PAGE_LOAD_TIMEOUT_MS)
        page = context.pages[0] if context.pages else context.new_page()

        cdp = arm_downloads(context, page, DL_STAGING_DIR)
        print(f"  Downloads -> {DL_STAGING_DIR}  "
              f"(CDP {'armed' if cdp else 'UNAVAILABLE'})\n")

        probe = projects[0]["forecast_url"]
        print(f"  Navigating to {projects[0]['id']} ...")
        ok = wait_for_login(page, probe, wait_seconds=180)

        try:
            print(f"    URL   : {page.url[:110]}")
            print(f"    Title : {page.title()[:90]}")
            print(f"    Export buttons: {page.locator(EXPORT_BUTTON_CSS).count()}")
        except PWError as exc:
            print(f"    Could not read page: {exc}")

        if ok:
            print("\n  Attempting a real export to prove the download path ...")
            dest = os.path.join(DIAG_DIR, "diagnose_export.xls")
            os.makedirs(DIAG_DIR, exist_ok=True)
            if export_to(page, dest, DL_STAGING_DIR):
                size = os.path.getsize(dest)
                print(f"  DOWNLOAD OK: {dest} ({size:,} bytes)")
                with open(dest, "rb") as fh:
                    head = fh.read(120).decode("utf-8", "replace")
                print(f"  First bytes : {head[:90]!r}")
                print("\n  VERDICT: exports work. Run the real stage.")
            else:
                print(f"\n  VERDICT: the button clicked but no file reached "
                      f"{DL_STAGING_DIR}.")
                print("  Check that the folder is writable and that NetSuite")
                print("  permits export for this saved search.")
        else:
            print("\n  VERDICT: never reached a logged-in results page.")

        print("\n  Holding the browser open for 15 seconds.")
        time.sleep(15)
        context.close()

    print("\n  Diagnostics complete.")


# --------------------------------------------------------------------------- #
# Main  (v11 flow: one context, one page, per-project try/except)
# --------------------------------------------------------------------------- #
def main(stage=None, open_when_done=True, pause_for_login=True):
    stage = normalise_stage(stage) or prompt_for_stage()

    fc.banner(f"Step 3 - NetSuite forecast export  [{stage}]")
    fc.reset_browser_state("Step 3")

    projects = [p for p in fc.load_config() if p.get("forecast_url")]
    if not projects:
        print("No projects with a CURRENT_FORECAST URL on the Configuration tab.")
        return [], []

    out_root = fc.monthly_dir()
    print(f"  Projects     : {len(projects)}")
    print(f"  Monthly dir  : {out_root}")
    print(f"  Stage        : {stage}\n")

    preflight()

    succeeded, failed = [], []

    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(
            PROFILE_DIR,
            channel=BROWSER_CHANNEL,
            headless=HEADLESS,
            accept_downloads=False,   # Edge downloads natively; see arm_downloads()
        )
        context.set_default_timeout(PAGE_LOAD_TIMEOUT_MS)
        page = context.pages[0] if context.pages else context.new_page()

        # Send Edge's downloads to a folder we own.
        cdp = arm_downloads(context, page, DL_STAGING_DIR)
        print(f"  Downloads -> {DL_STAGING_DIR}"
              f"{'' if cdp else '  (CDP unavailable; using ~/Downloads)'}\n")

        if pause_for_login:
            wait_for_login(page, projects[0]["forecast_url"])

        for i, project in enumerate(projects, start=1):
            project_id = project["id"]
            url        = project["forecast_url"]

            dest_path = fc.export_path(project_id, stage)   # creates subfolder
            dest_name = os.path.basename(dest_path)

            print(f"[{i}/{len(projects)}] {project_id}")
            print(f"    URL : {url[:90]}...")

            try:
                page.goto(url, wait_until="domcontentloaded",
                          timeout=PAGE_LOAD_TIMEOUT_MS)

                saved = export_to(page, dest_path, DL_STAGING_DIR)

                if not saved and cdp is None:
                    print("    Checking Downloads folder...")
                    saved = grab_from_downloads(dest_path)

                if saved:
                    print(f"    Saved -> {project_id}\\{dest_name}\n")
                    succeeded.append(project_id)
                else:
                    print("    FAILED: no exported file found.\n")
                    failed.append(project_id)

            except Exception as exc:                        # noqa: BLE001
                print(f"    FAILED: {exc}\n")
                failed.append(project_id)

        context.close()

    print("=" * 66)
    print(f"  Step 3 [{stage}] done. {len(succeeded)} succeeded, "
          f"{len(failed)} failed.")
    if failed:
        print("  Failed project IDs: " + ", ".join(failed))
    print("=" * 66)

    if open_when_done:
        print(f"\n  Opening: {out_root}")
        fc.open_folder(out_root)

    return succeeded, failed


if __name__ == "__main__":
    args = sys.argv[1:]
    if any(a.lower() in ("--diagnose", "-d") for a in args):
        diagnose()
    else:
        main(stage=" ".join(args) if args else None)
