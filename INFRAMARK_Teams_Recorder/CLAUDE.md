# Teams Call Recorder (INFRAMARK_Teams_Recorder)

Handoff from a claude.ai chat. The tool was written there and tested on Linux with stand-ins; this is its
first run on the real Windows laptop. Read README.txt for the user-facing details.

## What it does
Background watcher (`teams_call_recorder.py watch`, started at logon by install-startup.cmd):
Teams takes the mic -> ffmpeg records (stereo: LEFT = Nick's mic via DirectShow, RIGHT = what he hears via
WASAPI loopback fed into ffmpeg's stdin by PyAudioWPatch) -> call ends -> file saved as
`<RecordingsFolder>\YYYY-MM-DD HHMM - <meeting or other party>.ogg` -> whisper.cpp transcribes each channel
("Nick" / "Others") -> one `claude -p` call returns minutes + Fast Task lines as JSON -> meeting note in the
vault's project folder, lines appended to `taskCaptureInput` of `P0000000 - 1002 - Task Inbox.md`, summary
email saved to Outlook Drafts.

## Environment
- Windows, Python 3.14 (`py -3.14`, `pyw -3.14` for windowless), classic Outlook, new Teams (ms-teams.exe).
- User: Nick (Senior PM, Automation & Intelligence, Inframark). Not a developer: explain in plain words,
  give exact commands, prefer Command Prompt over PowerShell scripts.
- Sibling tool `..\INFRAMARK_Outlook_2_Fast_Task\outlook_to_fast_tasks.py` (Outlook button -> Fast Tasks).
  This script imports it as a module and reuses: `update_inbox`, `acquire_lock`/`release_lock` (shared
  run.lock, so both tools never write the Inbox at once), `test_fast_line`, `split_line`,
  `set_line_project`, `get_project_id`, `invoke_claude`, `ensure_claude_login`, `parse_reply`, `Tray`,
  `popup`, `FALLBACK_SPEC`, `KNOWN_TAGS`, `_com_dt`. Its logs/status are redirected to this folder; its
  `backup\` folder still receives Inbox backups. Don't change that script's function signatures without
  updating this one.

## Commands
```
py -3.14 teams_call_recorder.py status            # mic users (* = active), Teams windows -> name candidates
py -3.14 teams_call_recorder.py list-devices      # DirectShow + WASAPI loopback device names
py -3.14 teams_call_recorder.py test-record --seconds 20
py -3.14 teams_call_recorder.py check-claude
py -3.14 teams_call_recorder.py process --audio "<file.ogg>" [--project P2501909] [--name ".."] [--dry-run]
py -3.14 teams_call_recorder.py process --transcript "<file.vtt|.docx|.txt>" --date "YYYY-MM-DD HH:MM"
py -3.14 teams_call_recorder.py pause | resume | stop
```
Logs: transactions.log (one line per step), recorder.log (tracebacks, Claude raw replies), status.txt,
last-run.txt, and `<recording>.ffmpeg.log` beside each recording.

## Tested vs NOT tested
Tested in the chat (Linux, fake Claude CLI, fake whisper-cli, throwaway vault):
- ffmpeg graph `aresample=48000,aformat=channel_layouts=mono` per input -> `amerge` -> `pan=stereo`, with
  mono/stereo/5.1 loopback input; clean stop by closing stdin (wasapi) or sending `q` (dshow).
- Watcher state machine (start/stop debounce, short-call discard, unique names), crash recovery,
  channel split -> transcript merge, echo filter, VTT parsing, note rendering, Inbox write via the
  Outlook module, Reference added to every line (all lines pass `test_fast_line`).

NOT tested (Windows-only, verify first, in this order):
1. `mic_users()` / `teams_in_call()`: registry
   `HKCU\Software\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore\microphone`
   (packaged subkey e.g. `MSTeams_8wekyb3d8bbwe`, or under `NonPackaged`). Active = LastUsedTimeStop == 0.
   Check with `status` during a real call; adjust `TeamsMicKeyPatterns` if needed.
2. `pip install PyAudioWPatch` on Python 3.14 (wheel availability uncertain). Fallbacks: LoopbackMode
   "dshow" with Stereo Mix / virtual-audio-capturer, or a Python 3.13 just for this script.
3. `WasapiLoopback`: silence padding against the wall clock keeps the right channel in step with the mic.
   Check `test-record` output: voice on left, played audio on right, durations match, no drift.
4. DirectShow mic choice (`pick_mic`, `MicDevices`) - must be the mic Teams uses.
5. Teams window titles -> call name (`title_candidate`, `IgnoreWindowTitles`). New Teams title formats
   were assumed ("<Meeting> | Microsoft Teams", "Chat | <Person> | Microsoft Teams"). Check `status`
   during a meeting and during a 1:1 call.
6. `find_calendar_meeting`: Outlook `Items.Restrict` with US date format, IncludeRecurrences, Teams-link
   test, declined meetings skipped.
7. whisper.cpp CLI flags (`-oj -of -np --prompt`) and JSON shape (`transcription[].offsets.from/to`) with
   the installed version.
8. Outlook draft creation from the worker thread (CoInitialize).
9. install-startup.cmd / pyw at logon; single-instance mutex.

## First session plan
1. Confirm folder layout (this folder next to INFRAMARK_Outlook_2_Fast_Task, both inside the vault).
2. Install: `winget install Gyan.FFmpeg`, `py -3.14 -m pip install -r requirements.txt`, whisper.cpp +
   ggml-small.en.bin in C:\Tools\whisper.cpp (or update config.json).
3. Claude login: the CLI warned on 11/30 that the sign-in ends 12/1-12/4. For unattended runs:
   `claude setup-token`, then `setx CLAUDE_CODE_OAUTH_TOKEN "<token>"`, new logon, `check-claude`.
4. Walk through the NOT-tested list above with Nick (he starts a Teams "Meet now" when needed).
5. Dry run the whole chain on the test recording:
   `process --audio "<test file>" --project P2501909 --dry-run`
6. Only then `install-startup.cmd`.

## Rules
- Never write to the real Task Inbox or vault while testing: use `--dry-run`, or point VaultPath at a
  copy. Real writes are backed up in the Outlook tool's `backup\`.
- Fast Task format and rules belong to the Outlook tool / fast-task skill: Nick's Requester/Responsible
  stay blank (never #Nick), `?` when the project is unknown (never guess), DateOffset whole days from
  today, default 7 flagged under "check". Keep every generated line passing `test_fast_line`.
- Project ID = first word of the Outlook category (same as emails), else P/C + 7 digits in the subject,
  else a P/C ID Claude reports AND that literally appears in the transcript.
- Keep recordings outside the vault by default (size, sync). CopyAudioToVault is opt-in.
- Recording consent: Georgia is one-party, but participants may be in all-party states; Inframark policy
  applies. Keep the tray "Recording started" notice and pause-recording.cmd.
- Keep changes small and logged with `txn()`; keep config keys backward compatible (DEFAULTS dict).
