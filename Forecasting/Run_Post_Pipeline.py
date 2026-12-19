"""
Run_Post_Pipeline.py
====================
The monthly POST run, executed after you have finished editing each project's
"<Month> <Year>" tab. Executes, in order:

    a.  Step 3  - export the current NetSuite snapshot   -> FINAL
    b.  Step 5  - write this month's actuals (W), this month's forecast
                  total (X) and next month's forecast total (AE) into
                  "9+3 Forecast by Project <M>.<D>.<YY>.xlsx"

Usage
-----
    python Run_Post_Pipeline.py                # run both stages
    python Run_Post_Pipeline.py --only b       # just the rollup
    python Run_Post_Pipeline.py --no-confirm   # do not pause between stages
"""

import os
import sys
import traceback
from datetime import datetime

import forecast_common as fc

import Step_5_populate_forecast_by_project_v3 as step5

# Step 3 is imported inside its stage: it pulls in Playwright, and stage b
# should still run on a machine where that is not installed.


# ── Stage definitions ─────────────────────────────────────────────────────────

def stage_a():
    """Export the final snapshot."""
    import Step_3_export_current_forecast_v18 as step3
    return step3.main(stage=fc.STAGE_FINAL, open_when_done=False)


def stage_b():
    """Populate the Forecast by Project rollup."""
    return step5.main()


STAGES = [
    ("a", "Step 3  - export snapshot  [FINAL]",        stage_a),
    ("b", "Step 5  - populate Forecast by Project",    stage_b),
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
    keys     = [k for k, _, _ in STAGES]
    confirm  = True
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
    month, year = fc.month_year()

    fc.banner("POST PIPELINE", "#")
    print(f"  Started      : {started:%Y-%m-%d %H:%M:%S}")
    print(f"  Monthly dir  : {fc.monthly_dir()}")
    try:
        src = step5.find_source_workbook()
        print(f"  Rollup in    : {os.path.basename(src)}")
        print(f"  Rollup out   : {step5.rollup_output_name(src)}")
    except FileNotFoundError as exc:
        print(f"  Rollup       : NOT FOUND - {exc}")
    try:
        projects = fc.load_config()
        print(f"  Projects     : {len(projects)} from the Configuration tab")
    except Exception as exc:                                  # noqa: BLE001
        sys.exit(f"\nCannot read the Configuration tab: {exc}")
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
    print("#  POST PIPELINE SUMMARY")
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
