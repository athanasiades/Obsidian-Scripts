INFRAMARK TEAMS CALL -> FFMPEG -> WHISPER -> CLAUDE -> MEETING NOTE + FAST TASKS
===============================================================================

What it does
  Runs quietly in the background. When a Teams call or meeting starts, ffmpeg starts recording; when it
  ends, recording stops and the file is saved as
      <Recordings folder>\2026-12-04 1400 - Weekly Coordination.ogg
  (meeting subject from your Outlook calendar, or the other party's name from the Teams call window).
  The audio is transcribed on this computer with Whisper, Claude writes the minutes and the Fast Task
  lines, and then:
    - a meeting note "P2501909 - 2026-12-04 1400 - Weekly Coordination.md" is saved in the project folder
      of the vault (key points, agreed actions, decisions, Q&A, open items, summary email, transcript)
    - the Fast Task lines are appended to taskCaptureInput of "P0000000 - 1002 - Task Inbox.md" for you
      to review, each linked to the meeting note
    - the summary email is saved in Outlook Drafts (no recipients)
  Nothing is processed until you review the lines, exactly like the Outlook button.

Files
  teams_call_recorder.py     the script
  config.json                settings
  requirements.txt           Python packages (pywin32, tzdata, PyAudioWPatch)
  install-startup.cmd        starts the recorder now and at every logon
  pause-recording.cmd        no calls are recorded until you resume
  resume-recording.cmd
  README.txt                 this file
It uses the Outlook tool's outlook_to_fast_tasks.py (Task Inbox writer, Fast Task checks, Claude call,
login check). Both tools share run.lock, so they never write the Task Inbox at the same time. Inbox
backups go to the Outlook tool's backup\ folder as before.

Created as it runs, in this folder:
  status.txt          idle / recording / processing / paused / failed + message
  transactions.log    every step of every call (CALL_START, RECORDING_SAVED, LINE_ADDED, ...)
  recorder.log        debug log incl. Claude's raw reply and tracebacks
  last-run.txt        lines + "check" notes of the latest meeting
In the Recordings folder, per call:
  <date time - name>.ogg               the audio: LEFT channel = you, RIGHT channel = everyone else
  <date time - name>.transcript.txt    the Whisper transcript ("Nick:" / "Others:")
  <date time - name>.json              what the script knows about the call (calendar entry, state)
  <date time - name>.ffmpeg.log        ffmpeg's messages (only useful when something went wrong)
  _recording\                          the call in progress

BEFORE YOU USE IT
  Recording laws differ by state. Georgia needs one party's consent, but participants calling in from
  states such as California, Florida, Illinois, Maryland, Massachusetts, Pennsylvania or Washington may
  need to agree. Check Inframark's policy, and tell people the call is recorded. pause-recording.cmd
  turns recording off for calls you should not record.

Requirements
  - Windows, Teams (new or classic), classic desktop Outlook
  - Python 3.14 ("py -3.14"), the same as the Outlook tool
  - The Outlook tool installed in ..\INFRAMARK_Outlook_2_Fast_Task (or set FastTasksScriptPath)
  - ffmpeg
  - whisper.cpp + a Whisper model (or faster-whisper, see below)
  - Claude Code CLI signed in (see "UNATTENDED CLAUDE LOGIN" below)

INSTALL
  1. Extract this folder next to the Outlook tool:
       C:\Users\nathanasiades\Vaults\Life\Athanasiades\3.1 Supporting\Scripts\INFRAMARK_Teams_Recorder

  2. ffmpeg (Command Prompt):
       winget install Gyan.FFmpeg
     Open a NEW Command Prompt and check:  ffmpeg -version
     If "ffmpeg" is not found, put the full path of ffmpeg.exe in config.json, FfmpegPath.

  3. Python packages:
       cd "C:\Users\nathanasiades\Vaults\Life\Athanasiades\3.1 Supporting\Scripts\INFRAMARK_Teams_Recorder"
       py -3.14 -m pip install -r requirements.txt
     PyAudioWPatch records what you hear (the other side of the call). If pip cannot install it for
     Python 3.14, tell me the error, or see "OTHER SIDE OF THE CALL" below for alternatives.

  4. whisper.cpp (speech to text, runs on this laptop; nothing is uploaded):
       a. From the whisper.cpp GitHub releases page download the Windows x64 binaries zip and extract
          whisper-cli.exe (and the .dll files beside it) to C:\Tools\whisper.cpp\
       b. Download a model into C:\Tools\whisper.cpp\models\ from the whisper.cpp model page on
          Hugging Face (ggerganov/whisper.cpp):
            ggml-small.en.bin   about 470 MB, good accuracy (default in config.json)
            ggml-base.en.bin    about 140 MB, about 3x faster, more mistakes on names and terms
       c. If you put them elsewhere, change WhisperCppExe and WhisperModel in config.json.
     A 1-hour meeting takes roughly 10-30 minutes to transcribe with small.en on a laptop CPU. It runs
     at low priority and waits until you are off any call (DeferProcessingDuringCalls).

  5. Check the devices:
       py -3.14 teams_call_recorder.py list-devices
     MicDevices: leave [] to use the first microphone, or list parts of names in order of preference,
     e.g. ["Jabra", "Headset", "Microphone Array"]. Use the microphone Teams uses.
     LoopbackDevice: leave "" to record the Windows default output. If Teams plays through a headset
     that is NOT the Windows default, put part of the headset's name here.

  6. Test recording (20 s; talk, and play a YouTube video so both channels get sound):
       py -3.14 teams_call_recorder.py test-record --seconds 20
     Open the .ogg: your voice should be on the left, the video on the right.

  7. Test call detection: start a Teams call (or Meet now), then in a Command Prompt:
       py -3.14 teams_call_recorder.py status
     "Teams in a call: True" must show. The Teams window list shows which titles the script would use
     as the call name (useful for ad-hoc calls; see IgnoreWindowTitles).

  8. Start it:
       double-click install-startup.cmd
     It runs now and at every logon (a small file in your Startup folder; delete
     "Teams Call Recorder.cmd" from shell:startup to remove it). Tray messages say "Recording started:
     <name>", "Recording saved", and later how many task lines were added.

UNATTENDED CLAUDE LOGIN
  Your transactions.log of 11/30 shows the Claude CLI warning that its sign-in would end between 12/1 and
  12/4 and suggesting "claude setup-token" for unattended jobs. The recorder processes meetings while you
  are away from the keyboard, so use a long-lived token (this also helps the Outlook button):
       claude setup-token
       setx CLAUDE_CODE_OAUTH_TOKEN "<the token it prints>"
  Then sign out of Windows and back in. Test:  py -3.14 teams_call_recorder.py check-claude
  If the login is missing, the run opens a login window and waits LoginTimeoutSec, as the Outlook tool
  does; if you are not there, the meeting is marked failed and you can rerun it (see below).

RULES IMPLEMENTED
  Call detection
    - Windows records which app holds the microphone. Teams holding it = call in progress
      (TeamsMicKeyPatterns). Teams keeps the mic while you are muted, so muted stretches are recorded
      too, including anything you say while muted.
    - Starts after StartDebounceSec (4 s); stops after the mic has been released for StopDebounceSec
      (15 s), so a quick device switch does not split the call. Calls shorter than MinCallSec (60 s)
      are deleted (device tests, misdials). MaxRecordingHours caps a recording.
  Name
    - Outlook calendar entry with a Teams link that starts within 15 min of the call (or is still
      running), not declined -> its subject. Its first category word is the project ID, as for emails;
      otherwise a P/C + 7-digit ID in the subject; otherwise "?". Organizer, invitees and the agenda are
      given to Whisper (spelling of names) and to Claude (who is who).
    - No calendar entry -> the Teams call window title that was on screen longest (usually the other
      party, e.g. "Craig Patton").
    - Neither -> "Teams call", and Claude's suggested name is used for the note and the file.
  Transcript
    - Left and right channels are transcribed separately, so your words are labelled "Nick" and
      everyone else "Others". Claude works out who "Others" were from names, invitees and context, and
      says how it decided in the note.
    - If you use laptop speakers instead of a headset, your mic picks up the other side; EchoFilter
      drops those duplicates. A headset gives a much cleaner transcript.
  Claude
    - One fresh "claude -p" call per meeting. Same Fast Task spec, known tags and line validation as the
      Outlook tool. Requester = who asked in the meeting; Responsible = who does it; your fields blank.
      Only firm commitments become tasks. No stated date -> 7 and listed under "check".
    - Relative dates ("Friday") are anchored on the meeting date; offsets count from today.
    - A project ID is taken from the transcript only if Claude found one AND it is literally in the text.
    - Every line gets a Reference to the meeting note (LinkTasksToMeetingNote).

COPILOT / TEAMS TRANSCRIPTS
  A local script cannot ask Copilot to transcribe audio: Teams transcripts are only readable through
  Microsoft Graph with permissions your IT admin must grant. When Teams transcription is on for a
  meeting, download the transcript (.vtt or .docx) from the meeting recap and run:
       py -3.14 teams_call_recorder.py process --transcript "C:\...\Weekly Coordination.vtt" --date "2026-12-04 14:00"
  Teams transcripts have real speaker names, so these minutes are often better than Whisper's. With
  --date the calendar entry gives the name, project and invitees; --name and --project override them.

RERUN / FIX A MEETING
  py -3.14 teams_call_recorder.py process --audio "<Recordings folder>\2026-12-04 1400 - Weekly Coordination.ogg"
  The saved transcript is reused (delete the .transcript.txt to transcribe again). Add --project P2501909
  to fix a missing project, --name "..." to rename, --dry-run to see the lines without writing anything.
  To undo the Task Inbox write: copy the matching file from the Outlook tool's backup\ folder back.

OTHER SIDE OF THE CALL (LoopbackMode)
  "wasapi"  (default) PyAudioWPatch captures what the default output device plays (any headset, USB or
            Bluetooth), no admin rights, no extra drivers.
  "dshow"   ffmpeg records a DirectShow loopback device: "Stereo Mix" (if your sound card has it,
            enable it in Sound settings > Recording) or "virtual-audio-capturer" from
            screen-capture-recorder (needs admin to install). Put its name in LoopbackDevice.
            Stereo Mix usually only captures the laptop speakers, not a USB/Bluetooth headset.
  "none"    microphone only.
  If the loopback fails, the recording continues with your mic only, the tray says "only ONE side is
  being recorded", and transactions.log has a LOOPBACK_FAILED line.

faster-whisper instead of whisper.cpp
  py -3.14 -m pip install faster-whisper     (if it installs for 3.14)
  config.json: "TranscribeEngine": "faster-whisper", "WhisperModel": "small.en"

TROUBLESHOOTING
  - Nothing is recorded: run "status" during a call. If Teams is not marked with *, look at the key
    names listed and add the Teams one (or part of it) to TeamsMicKeyPatterns. Check pause.flag is gone.
  - Tray says only ONE side: see LoopbackMode above; "list-devices" shows the loopback devices.
  - Wrong name for ad-hoc calls: run "status" during the call and add unwanted window titles to
    IgnoreWindowTitles. CALL_END lines in transactions.log list the titles that were seen.
  - Processing FAILED: the tray and a message box say why; recorder.log has the traceback. The
    recording is kept; rerun it with "process --audio".
  - Is it running? status.txt (state=idle means waiting for a call). To stop it:
       py -3.14 teams_call_recorder.py stop
    A call in progress is saved and processed the next time it starts.
  - After a crash or reboot mid-call, the next start finishes the half-written file and processes it.
