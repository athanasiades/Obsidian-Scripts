INFRAMARK OUTLOOK -> CLAUDE -> FAST TASKS  (Python version)
===========================================================

What it does
  Select an email in Outlook, click one button. The email (plus earlier messages in the
  conversation) goes to Claude on this computer, which extracts the tasks from the latest email
  and formats them as Fast Task lines. The lines are appended to the taskCaptureInput property of
  "P0000000 - 1002 - Task Inbox.md" for you to review. Nothing is processed until you review them.

Files
  outlook_to_fast_tasks.py    the script
  SendToClaudeFastTasks.bas   Outlook macro (the button)
  config.json                 settings
  requirements.txt            Python packages (pywin32, tzdata)
  README.txt                  this file
Batch mode, login check, old-email priority
  - Select several emails and click the button: they are processed one after the other, oldest first.
    Each email gets its own fresh Claude call and its own conversation lookup (no context is shared),
    and the lines are appended to the Task Inbox in that order. If one email fails, the rest continue.
    Open tasks used for matching are re-read from the Task Inbox before every email.
  - Two clicks at once never collide: the second run waits (queued) for the first to finish (run.lock).
  - Every click first checks that Claude is logged in. If not, a login window opens, you log in, and the
    run continues by itself (waits up to LoginTimeoutSec, default 300 s). Turn off with
    "CheckClaudeLogin": false.
  - The macro confirms the script is really running (it waits for status.txt) and shows a message if
    Python or the script cannot start or fails immediately.
  - Received emails (from someone else) older than 7 days (HighPriorityAgeDays) get Priority 2
    (HighPriorityLevel) on every open task line; a higher priority already set by Claude (1) is kept;
    done (x) lines are not touched. Logged as PRIORITY_RAISED.

Created on first run, in the same folder:
  status.txt                  heartbeat: state of the current/last run (read by the macro)
  run.lock                    exists only while a run is in progress
  batch-<token>.txt           the macro's list of selected emails (deleted by the script)
  transactions.log            every action, every run (append-only)
  fasttasks.log               debug log incl. Claude's raw reply and tracebacks
  last-run.txt                lines + "check" notes from the most recent run
  backup\                     copy of the Task Inbox taken before each write

Requirements
  - Classic desktop Outlook (not "New Outlook"; it has no macro support)
  - Python 3.14 (launcher command "py -3.14")
  - Claude Code CLI installed and signed in. Test in a terminal:  claude --version
    and:  echo say hi | claude -p      (must print a reply)

INSTALL
  1. Extract this folder to:
       C:\Users\nathanasiades\Vaults\Life\Athanasiades\3.1 Supporting\Scripts\INFRAMARK_Outlook_2_Fast_Task

  2. Install the Python packages (Command Prompt or PowerShell; no script policy involved):
       cd "C:\Users\nathanasiades\Vaults\Life\Athanasiades\3.1 Supporting\Scripts\INFRAMARK_Outlook_2_Fast_Task"
       py -3.14 -m pip install -r requirements.txt
     (pywin32 is what lets Python talk to Outlook. If pip cannot find a pywin32 build for 3.14,
      tell me the error text.)

  3. Check config.json
       VaultPath   leave "" to auto-detect (the script walks up from its folder to the one
                   containing .obsidian). Set it only if auto-detect picks the wrong vault.
       MyAddresses add any other email addresses you send from (e.g. your Inframark address).
       MyNames     add any display-name forms Outlook shows for you.

  4. Make sure the Task Inbox file has a frontmatter property named taskCaptureInput
     (it can be empty). The script finds "P0000000 - 1002 - Task Inbox.md" anywhere in the vault.

  5. Install the Outlook macro
       a. In Outlook press Alt+F11 (VBA editor).
       b. If you imported an older version, right-click the FastTasks module > Remove FastTasks
          (choose "No" when asked to export). Then File > Import File... > pick
          SendToClaudeFastTasks.bas. A module named FastTasks appears.
       c. If "py -3.14" does not work from a plain Command Prompt, change PY_CMD at the top of the
          module to the full path of python.exe, e.g. "C:\Python314\python.exe".
       d. Close the VBA editor.
       e. File > Options > Trust Center > Trust Center Settings > Macro Settings >
          "Notifications for all macros". Restart Outlook and click "Enable macros" when asked.

  6. Add the button
       File > Options > Quick Access Toolbar > Choose commands from: Macros >
       pick  Project1.FastTasks.SendToClaudeFastTasks  > Add > OK.
       The button gets a shortcut: Alt+<its position number> (e.g. Alt+4).

TEST FIRST (dry run - writes nothing to the vault)
  1. In Outlook select (or open) an email. Give it a category whose first word is the project ID,
     e.g. "P2501909 Newton County".
  2. In a terminal:
       cd "C:\Users\nathanasiades\Vaults\Life\Athanasiades\3.1 Supporting\Scripts\INFRAMARK_Outlook_2_Fast_Task"
       py -3.14 outlook_to_fast_tasks.py --dry-run
     Wait 20-60 seconds. A tray notification appears, the lines print in the console, and
     last-run.txt and transactions.log are written.

RUN FOR REAL
  Select (or open) an email in Outlook and click the Quick Access button (or Alt+<number>).
  A tray notification says "Sending the email to Claude...", then reports how many lines were
  added. Open "P0000000 - 1002 - Task Inbox.md" in Obsidian, review the taskCaptureInput text box,
  edit as needed, and process as usual.

RULES IMPLEMENTED
  All emails
    - Project ID = first word of the email's Outlook category. No usable category -> "?".
    - Every person is a #First-Last tag. Your own fields stay blank (never #Nick).
  Email in Sent Items
    - Requester blank (you). Responsible = To recipients. Recipient is you -> responsible blank.
    - Directed to someone else -> "#Follow-up" added to Outcome.
    - DateOffset from the email text, default 0.
  Email NOT in Sent Items, sent by you
    - Asking someone to do something -> you requester, recipients responsible.
    - Delivering something -> compared with open tasks (- [ ]) for that project in the Task Inbox:
        match    -> line with DateOffset x + Outcome + [[link]] to the saved email (saved as .md + .msg
                    in the project folder in the vault, found by folder name starting with the project
                    ID, else "_Unfiled Emails"); the old task is ticked  [x] (done date).
        no match -> new task, you requester, recipients responsible.
  Email sent by someone else
    - Requester = sender, Responsible blank (you). DateOffset from text, default 7.
    - If the email is more than 7 days old: every open task gets Priority 2 (High).

TROUBLESHOOTING
  - Nothing happens when clicking the button: macros are disabled (step 5e) or the paths/PY_CMD in
    the .bas are wrong. Run the dry-run command above in a terminal to see the error.
  - Tray says FAILED: read the last lines of transactions.log (ERROR line); the full traceback is
    in fasttasks.log.
  - "No module named win32com": run step 2 with the same Python (py -3.14 -m pip install pywin32).
  - Claude not found: put its full path in config.json, ClaudeCommand,
    e.g. "C:\\Users\\nathanasiades\\.local\\bin\\claude.exe".
  - "Task Inbox not found": check TaskInboxName in config.json and the vault location.
  - Lines land with "?" as project: the email has no category starting with a project ID.
    Lines starting with "?" are bounced back to the capture field by processTasks - fix them there.
  - Run seems stuck / "queued": a crashed run can leave run.lock behind; it is ignored automatically
    once its process is gone, or you can delete run.lock.
  - Check what the script is doing right now: open status.txt (state = starting, checking_claude,
    waiting_login, queued, running, done, failed).
  - To undo a run: copy the matching file from backup\ over the Task Inbox.
  - To audit: open transactions.log. Each run has an 8-character run ID shared by all its lines.

WHERE TO LOOK WHEN SOMETHING SEEMS TO DO NOTHING
  status.txt          what the script is doing right now (state=starting/checking_claude/waiting_login/
                      queued/running/done/failed + message)
  transactions.log    one line per step of every run; a CLAUDE_CHECK line shows exactly what the Claude
                      CLI answered (exit code, stdout, stderr). Newest runs are at the bottom.
  fasttasks.log       debug log: Claude's raw replies and full error tracebacks
  last-run.txt        the task lines + "check" notes of the latest run
  To test the Claude CLI call by itself:
      py -3.14 outlook_to_fast_tasks.py --check-claude
  Failures and "Claude login needed" now also pop up a message box (ShowPopups in config.json), because
  Windows often hides tray notifications (Focus Assist / Do Not Disturb).
  ClaudeExtraArgs (config.json) are added to every "claude -p" call; default --strict-mcp-config skips
  your MCP servers/plugins so calls are faster. If the CLI rejects it, set it to [].
