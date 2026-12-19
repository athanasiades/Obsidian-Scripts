"""
Run_Prep_Pipeline.py
====================
The monthly PREP run. Executes, in order:

    a.  Step 3  - export the current NetSuite snapshot   -> PRE RECONCILED
    b.  Step 1  - scrape MJC / C51 / forecast totals into MJC Capture
    c.  Step 2  - reconcile the outstanding periods
    d.  Step 3  - export the snapshot again              -> RECONCILED
    e.  Step 3b - export each project's PO monitoring search (Work Orders)
    f.  Step 4  - build each project's forecasting workbook from the
                  RECONCILED export, Wrike hours and the Work Orders export

Every step deletes the pipeline's browser profiles and caches before it runs,
so each browser step asks you to sign in.

Everything the pipeline touches - the project list, the NetSuite URLs, the
folder layout - comes from the Configuration tab of MCJ_Capture_Template_v2.xlsx
and from forecast_common.py.

Usage
-----
    python Run_Prep_Pipeline.py                # run every stage
    python Run_Prep_Pipeline.py --from c       # resume from stage c
    python Run_Prep_Pipeline.py --only e f     # run just those stages
    python Run_Prep_Pipeline.py --no-confirm   # do not pause between stages

Notes
-----
* Steps 1, 2, 3 and 3b each drive a browser with a freshly deleted profile.
  Steps 3 / 3b use Playwright; Steps 1 and 2 use Selenium and will ask you to
  confirm you are logged in. Expect a login prompt at each of those stages.
* By default the runner pauses before each stage so you can stop cleanly.
"""

import sys
import traceback
from datetime import datetime

import forecast_common as fc

# Step modules are imported inside each stage rather than at the top of the
# file. Steps 1-3 pull in Selenium / Playwright, and importing those eagerly
# would stop the whole runner from starting just because you wanted to re-run
# stage e on a machine without a browser driver installed.


# ── Stage definitions ─────────────────────────────────────────────────────────

def stage_a():
    """Export the pre-reconciliation snapshot."""
    import Step_3_export_current_forecast_v18 as step3
    return step3.main(stage=fc.STAGE_PRE, open_when_done=False)


def stage_b():
    """Capture MJC / C51 / forecast totals."""
    import Step_1_netsuite_scraper_v12 as step1
    return step1.main()


def stage_c():
    """Reconcile the outstanding periods."""
    import Step_2_reconsiliator_v21 as step2
    return step2.main()


def stage_d():
    """Export the post-reconciliation snapshot."""
    import Step_3_export_current_forecast_v18 as step3
    return step3.main(stage=fc.STAGE_RECON, open_when_done=False)


def stage_e():
    """Export each project's Work Orders (PO monitoring) search."""
    import Step_3b_export_work_orders_v1 as step3b
    return step3b.main(open_when_done=False)


def stage_f():
    """Populate each project's forecasting workbook."""
    import Step_4_populate_netsuite_data_v9 as step4
    return step4.main()


def reconcile_periods_label():
    """Periods Step 2 will reconcile, for the header. Never fatal."""
    try:
        import Step_2_reconsiliator_v21 as step2
    except Exception as exc:                                  # noqa: BLE001
        return f"(unknown - Step 2 could not be imported: {exc})"

    if step2.PERIODS_OVERRIDE:
        return ", ".join(step2.PERIODS_OVERRIDE) + "  (PERIODS_OVERRIDE)"
    months = step2.MONTHS_TO_RECONCILE
    return ", ".join(fc.netsuite_period(d) for d in fc.previous_months(months))


STAGES = [
    ("a", "Step 3  - export snapshot  [PRE RECONCILED]", stage_a),
    ("b", "Step 1  - NetSuite financial data capture",   stage_b),
    ("c", "Step 2  - reconcile outstanding periods",     stage_c),
    ("d", "Step 3  - export snapshot  [RECONCILED]",     stage_d),
    ("e", "Step 3b - export Work Orders (PO search)",    stage_e),
    ("f", "Step 4  - populate forecasting templates",    stage_f),
]


def describe_result(result):
    """
    Turn a stage's return value into a status string.

    Steps return (successes, failures) - lists for Step 3, counts for Steps 4
    and 5. A stage that produced nothing must not be reported as "ok"; the
    earlier summary said Step 4 was fine when it had found no files at all.
    """
    if isinstance(result, tuple) and len(result) == 2:
        def n(v):
            if v is None:
                return 0
            return len(v) if hasattr(v, "__len__") else int(v)
        good, bad = n(result[0]), n(result[1])
        if good == 0 and bad == 0:
            return "nothing to do"
        if good == 0:
            return f"FAILED ({bad} failed)"
        if bad:
            return f"partial ({good} ok, {bad} failed)"
        return f"ok ({good})"
    return "ok"


# ── Runner ────────────────────────────────────────────────────────────────────

def parse_args(argv):
    """Return (selected_keys, confirm)."""
    keys    = [k for k, _, _ in STAGES]
    confirm = True
    selected = list(keys)

    i = 1
    while i < len(argv):
        arg = argv[i].lower()
        if arg == "--no-confirm":
            confirm = False
        elif arg == "--from" and i + 1 < len(argv):
            start = argv[i + 1].lower()
            if start not in keys:
                sys.exit(f"Unknown stage '{start}'. Valid stages: {', '.join(keys)}")
            selected = keys[keys.index(start):]
            i += 1
        elif arg == "--only":
            picked = []
            j = i + 1
            while j < len(argv) and not argv[j].startswith("--"):
                k = argv[j].lower()
                if k not in keys:
                    sys.exit(f"Unknown stage '{k}'. Valid stages: {', '.join(keys)}")
                picked.append(k)
                j += 1
            if not picked:
                sys.exit("--only needs at least one stage letter.")
            selected = picked
            i = j - 1
        else:
            sys.exit(f"Unrecognised argument: {argv[i]}")
        i += 1

    return selected, confirm


def main(argv=None):
    argv = argv if argv is not None else sys.argv
    selected, confirm = parse_args(argv)

    started = datetime.now()

    fc.banner("PREP PIPELINE", "#")
    print(f"  Started      : {started:%Y-%m-%d %H:%M:%S}")
    print(f"  Monthly dir  : {fc.monthly_dir()}")
    try:
        projects = fc.load_config()
        print(f"  Projects     : {len(projects)} from the Configuration tab")
    except Exception as exc:                                  # noqa: BLE001
        sys.exit(f"\nCannot read the Configuration tab: {exc}")
    print(f"  Reconciling  : {reconcile_periods_label()}")
    print(f"  Stages       : {', '.join(selected)}\n")

    results = []

    for key, label, func in STAGES:
        if key not in selected:
            continue

        print("\n" + "#" * 66)
        print(f"#  STAGE {key.upper()}  -  {label}")
        print("#" * 66)

        if confirm:
            answer = input("   ENTER to run this stage, 's' to skip, 'q' to quit: ")
            answer = answer.strip().lower()
            if answer == "q":
                print("   Stopping at your request.")
                break
            if answer == "s":
                print("   Skipped.")
                results.append((key, "skipped"))
                continue

        try:
            results.append((key, describe_result(func())))
        except Exception as exc:                              # noqa: BLE001
            print(f"\n   STAGE {key.upper()} FAILED: {exc}")
            traceback.print_exc()
            results.append((key, "failed"))
            if confirm:
                cont = input("   Continue with the next stage anyway? (y/N): ")
                if cont.strip().lower() != "y":
                    break
            else:
                break

    elapsed = datetime.now() - started

    print("\n" + "#" * 66)
    print("#  PREP PIPELINE SUMMARY")
    print("#" * 66)
    for key, label, _ in STAGES:
        status = dict(results).get(key, "not run")
        print(f"   {key}. {label:<45} {status}")
    print(f"\n   Elapsed: {elapsed}")
    print(f"   Output : {fc.monthly_dir()}")
    print("#" * 66)

    fc.open_folder(fc.monthly_dir())


if __name__ == "__main__":
    main()
