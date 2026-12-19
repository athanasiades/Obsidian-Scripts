# Forecasting Pipeline

## Install

Put these files in the scripts folder:

```
C:\Users\nathanasiades\Vaults\Life\Athanasiades\3.1 Supporting\Scripts\Forecasting\
    forecast_common.py                    shared paths, dates, profile reset
    forecast_layout.py                    finds template rows by label
    export_reader.py                      reads any NetSuite Excel export
    wrike_hours.py                        read-only Wrike hours
    work_orders.py                        PO export -> Work Order rows
    Run_Prep_Pipeline.py
    Run_Post_Pipeline.py
    Step_1_netsuite_scraper_v12.py
    Step_2_reconsiliator_v21.py
    Step_3_export_current_forecast_v18.py
    Step_3b_export_work_orders_v1.py
    Step_4_populate_netsuite_data_v9.py
    Step_5_populate_forecast_by_project_v3.py
    build_forecasting_template_v5.py      one-off: v4 -> v5 (already run)
    wrike_config.json                     Wrike token and settings
    MCJ_Capture_Template_v2.xlsx          Configuration tab lives here
    Forecasting_Template_v5.xlsx          Step 4 picks the highest vN
    Copy of Blended Labor Rates_AI_6.1.26.xlsx   (C = cost code, B = rate)
```

The old Step files (v11, v20, v17, v8, Step 5 without a version) can be
deleted. The runners only import the new names.

```
pip install selenium playwright openpyxl pandas
```

`BASE_DIR` is set once, in `forecast_common.py`.

## Run

```
python Run_Prep_Pipeline.py     # a: Step 3  PRE RECONCILED
                                # b: Step 1  MJC capture
                                # c: Step 2  reconcile
                                # d: Step 3  RECONCILED
                                # e: Step 3b Work Orders (PO search) export
                                # f: Step 4  build project workbooks

  ... edit each project's "<Month> <Year>" tab ...

python Run_Post_Pipeline.py     # a: Step 3 FINAL
                                # b: Step 5 9+3 rollup (W / X / AE)
```

```
--from c        resume from stage c
--only e f      run only those stages
--no-confirm    no pauses
```

Standalone:

```
python Step_3b_export_work_orders_v1.py [P2501909 ...]
python Step_4_populate_netsuite_data_v9.py
python Step_4_populate_netsuite_data_v9.py --wrike-only [P2501909 ...]
python Step_4_populate_netsuite_data_v9.py --inspect
python Step_5_populate_forecast_by_project_v3.py ["path\to\rollup.xlsx"]
```

## Fresh browser every step

Every step begins with `forecast_common.reset_browser_state()`, which deletes
beside the scripts:

| Folder | Used by |
|---|---|
| `.netsuite_profile` | Steps 3, 3b (Playwright) |
| `.selenium_profile` | Steps 1, 2 (Selenium; was an anonymous temp profile) |
| `_download_staging` | Steps 3, 3b |
| `__pycache__` | Python |

Your everyday Edge profile is never touched. Because the profile is gone, each
browser step asks you to sign in (SSO / MFA). Step 1 now waits 5 minutes for
that. If Edge still holds a profile open, the folder is renamed
`*.stale-<time>` and deleted on the next run.

## Forecasting_Template_v5

| Change | Where |
|---|---|
| H = **D − I** (Budget − Total) | every cost-code row (G stays F − E) |
| C09, C10 | Table 2 labor $ only |
| C39 / C49 | MAT / Travel |
| `<desc> - Wrike` row (orange) | under each Table 1 hours row: Wrike hours per month |
| `<desc> - Wrike` row (orange) | under each Table 2 labor row: Wrike hours × Rates tab rate |
| `Work Orders - Recognized` / `- Pending` (green) | under each MAT row |

Wrike and Work Order rows are in **no** total. Each has its own `=SUM` in I.
Rows are found by label, not number:
column C = cost code / `Total` / `TOTAL FOR ALL COST CODES`; column B containing
`Wrike` or starting `Work Orders` marks the extra rows.

## Wrike rows

`wrike_hours.py` ports the allocation logic of the Obsidian note
*Wrike Resource Hours*. It only reads from Wrike, it never fixes effort.

* Folder: the `WRIKE_URL` column of the Configuration tab. Projects without
  one are looked up under `root_folder_permalink` by a folder title starting
  with the project ID.
* Cost code: first 3 characters of the task's Cost Code field.
* Cancelled tasks are skipped. Tasks without a cost code are reported, not shown.
* Settings in `wrike_config.json`. `WRIKE_TOKEN` in the environment overrides
  the token.

Wrike $ = Wrike hours × the **Rates** tab of the project workbook, which Step 4
fills from the blended-rates file (several rates for one code are averaged).
A code with no rate is left blank there: type it in and the row updates.

**Refresh after editing Wrike:** `--wrike-only` rewrites only the Wrike cells
on the Export and month tabs. A backup goes to `<pid>\_backup\` first. Months
Wrike has but the workbook lacks are reported, not added.

## Work Order rows

Step 3b opens saved search 11989, types the project ID into PROJECT ID and
TABs out (never ENTER), checks the filter applied, then exports to
`<pid>\<pid> Work Orders Export <Month> <Year>.xlsx`.

Step 4 places each PO line (`work_orders.py`):

| PO status | Row | Month |
|---|---|---|
| Closed, Fully Billed, Pending Bill | Recognized | expected receipt month, never later than this month |
| Anything else open (Pending Receipt ...) | received qty → Recognized; rest → Pending | expected receipt date; overdue = today; last 7 days of a month → next month |
| Rejected / Cancelled | excluded | |

Cost code comes from *MJC Project Task Relationship*
(`MAT: Panel H'ware:` → C32, `MAT: Field Instr:` → C31). Lines with none
(e.g. freight) are listed as UNMAPPED on the **Work Orders** tab, which shows
every line and how it was treated. `LAST_WEEK_DAYS` and the mapping rules are
at the top of `work_orders.py`.

## Step 5 (9+3 rollup)

Drop the rollup (e.g. `9+3 Forecast by Project Template 11.09.26.xlsx`) into
the monthly folder. For each Southeast row whose column A is
`706909 Nicholas A Athanasiades` and whose project is on the Configuration
tab, Step 5 writes:

| Column | Value | Source |
|---|---|---|
| W  (this month Fcst / Costs)   | this month's actual cost: Actual Cost of every line with Period Start in this month, all cost codes | `<pid> Current Forecast Export <Month> <Year> RECONCILED.xls` |
| X  (this month Fcst / Revenue) | this month's total of all costs (TOTAL FOR ALL COST CODES) | `<pid> Forecast <Month> <Year>.xlsx`, "<Month> <Year>" tab |
| AE (next month Fcst / Costs)   | next month's total of all costs | same workbook |

Columns are found from the row 1 / row 2 headers, with W / X / AE as the
fall-back. A project missing one source still gets what the other can fill.
The log also prints project-to-date actuals for a quick check.

Output: `9+3 Forecast by Project <M.DD.YY>.xlsx`. The source is never changed.
Only the target cells inside the Southeast sheet XML change, so the pivot
table, external link and customXml parts are kept byte for byte. Excel
recalculates on open. The R–V and Z–AD breakdown columns are not written.

## Rehearsal

```
set FORECAST_BASE_DIR=C:\temp\ForecastCopy
set FORECAST_TODAY=2026-11-12
```

runs any step against a copy of the folders and a chosen date.

## Do not reintroduce (Step 3)

| Change | Why it broke things |
|---|---|
| `expect_download` + `save_as` | Playwright deletes the file when the page closes mid-download |
| `--disable-background-mode` | Edge quits when its last window closes |
| Relaunch manager | Closing the context deletes in-flight downloads |
| Multi-frame button lookup | the main-frame CSS selector was already right |

Steps never read `sys.argv` inside `main()`; CLI handling lives in each
script's `__main__` block only.
