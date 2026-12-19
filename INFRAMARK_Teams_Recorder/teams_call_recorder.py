#!/usr/bin/env python3
"""
Teams call -> ffmpeg recording -> Whisper transcript -> Claude (CLI) -> meeting note + Fast Task lines -> Obsidian.

Commands (run from this folder):
  py -3.14 teams_call_recorder.py watch                 run in the background (started at logon by install-startup.cmd)
  py -3.14 teams_call_recorder.py status                what the detector sees right now (mic users, Teams windows)
  py -3.14 teams_call_recorder.py list-devices          ffmpeg / WASAPI audio device names for config.json
  py -3.14 teams_call_recorder.py test-record --seconds 20
  py -3.14 teams_call_recorder.py process --audio "<file>"       [--name ..] [--project ..] [--dry-run]
  py -3.14 teams_call_recorder.py process --transcript "<file>"  (Teams/Copilot .vtt/.docx/.txt export)
  py -3.14 teams_call_recorder.py pause | resume | stop
  py -3.14 teams_call_recorder.py check-claude

How it works
  * Call detection: Windows records which app is using the microphone (CapabilityAccessManager registry).
    While Teams holds the mic, a call/meeting is in progress. Teams keeps the mic open while you are muted.
  * Recording: one ffmpeg process. Left channel = your microphone (DirectShow), right channel = what you hear
    (WASAPI loopback fed by this script, or a DirectShow loopback device such as Stereo Mix).
  * Name: the Outlook calendar entry with a Teams link that overlaps the call, else the Teams call window
    title (usually the other party), else "Teams call".
  * Transcription: whisper.cpp (default) or faster-whisper, each channel separately -> "Nick" / "Others".
  * Claude: one stateless `claude -p` call returns minutes + Fast Task lines (JSON). The note goes to the
    project folder in the vault; the lines are appended to taskCaptureInput of the Task Inbox for review,
    using the Outlook script's own Inbox writer and run.lock, so the two tools never write at the same time.
"""
from __future__ import annotations

import argparse
import ctypes
import difflib
import html
import importlib.util
import json
import os
import queue
import re
import shutil
import subprocess
import sys
import threading
import time
import traceback
import uuid
import zipfile
from datetime import datetime, timedelta
from pathlib import Path
from string import Template

HERE = Path(__file__).resolve().parent
TXN_FILE = HERE / "transactions.log"
LOG_FILE = HERE / "recorder.log"
STATUS_FILE = HERE / "status.txt"
LAST_RUN = HERE / "last-run.txt"
PAUSE_FILE = HERE / "pause.flag"
STOP_FILE = HERE / "stop.flag"
RUN_ID = uuid.uuid4().hex[:8]
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
BELOW_NORMAL = 0x4000 if os.name == "nt" else 0  # BELOW_NORMAL_PRIORITY_CLASS: transcription never starves a call

DEFAULTS = {
    "VaultPath": "",
    "TaskInboxName": "P0000000 - 1002 - Task Inbox.md",
    "InboxProperty": "taskCaptureInput",
    "FastTasksScriptPath": "",  # "" = ..\INFRAMARK_Outlook_2_Fast_Task\outlook_to_fast_tasks.py
    "FastTaskSkillPath": "",
    "MyLabel": "Nick",
    "MyNames": [],
    "ClaudeCommand": "claude",
    "ClaudeTimeoutSec": 900,
    "ClaudeExtraArgs": ["--strict-mcp-config"],
    "CheckClaudeLogin": True,
    "LoginTimeoutSec": 300,
    "ShowPopups": True,
    "TimeZoneId": "America/New_York",
    "FfmpegPath": "ffmpeg",
    "MicDevices": [],
    "LoopbackMode": "wasapi",
    "LoopbackDevice": "",
    "AudioCodecArgs": ["-c:a", "libopus", "-b:a", "48k"],
    "AudioExtension": "ogg",
    "RecordingsFolder": "%USERPROFILE%\\Documents\\Teams Call Recordings",
    "TeamsMicKeyPatterns": ["MSTeams", "ms-teams", "Teams.exe"],
    "TeamsProcessNames": ["ms-teams.exe", "teams.exe"],
    "IgnoreWindowTitles": ["Microsoft Teams", "Teams", "Meeting compact view", "Sharing control bar",
                           "Screen sharing toolbar", "Notification", "Microsoft Teams Notification", "Call in progress"],
    "PollSec": 2,
    "StartDebounceSec": 4,
    "StopDebounceSec": 15,
    "MinCallSec": 60,
    "MaxRecordingHours": 4,
    "CalendarLookup": True,
    "CalendarEarlyMin": 15,
    "CalendarLateMin": 10,
    "CalendarRequireTeamsLink": True,
    "TranscribeEngine": "whisper.cpp",
    "WhisperCppExe": "C:\\Tools\\whisper.cpp\\whisper-cli.exe",
    "WhisperModel": "C:\\Tools\\whisper.cpp\\models\\ggml-small.en.bin",
    "WhisperLanguage": "en",
    "WhisperThreads": 0,
    "WhisperPrompt": "Inframark, SCADA, PLC, HMI, VFD, RTU, I/O, FAT, SAT, O&M, RFI, submittal, P&ID, "
                     "control narrative, Studio 5000, HDR.",
    "SplitChannels": True,
    "EchoFilter": True,
    "DeferProcessingDuringCalls": True,
    "MeetingSubfolder": "",
    "UnfiledFolder": "_Unfiled Meetings",
    "CopyAudioToVault": False,
    "LinkTasksToMeetingNote": True,
    "AddToTaskInbox": True,
    "CreateOutlookDraft": True,
    "MaxTranscriptChars": 300000,
}

CALL_ACTIVE = threading.Event()  # set while a Teams call is in progress (worker waits for it to clear)
FT = None  # the Outlook script, loaded as a module (Inbox writer, lock, Claude call, validators)


# ============================================================================ logging / status / config
def write_log(msg: str) -> None:
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(f"{datetime.now():%Y-%m-%dT%H:%M:%S}  {msg}\n")
    except OSError:
        pass


def txn(kind: str, detail: str = "") -> None:
    d = re.sub(r"\r?\n", " | ", str(detail))
    try:
        with open(TXN_FILE, "a", encoding="utf-8") as f:
            f.write(f"{datetime.now():%Y-%m-%d %H:%M:%S}  [{RUN_ID}]  {kind:<18} {d}\n")
    except OSError:
        pass


def set_status(state: str, message: str = "") -> None:
    msg = re.sub(r"\s+", " ", str(message))[:300]
    try:
        STATUS_FILE.write_text(f"state={state}\npid={os.getpid()}\nupdated={datetime.now():%Y-%m-%d %H:%M:%S}\n"
                               f"message={msg}\n", encoding="utf-8")
    except OSError:
        pass


def load_config(path: Path) -> dict:
    cfg = dict(DEFAULTS)
    if path.exists():
        cfg.update(json.loads(path.read_text(encoding="utf-8-sig")))
    return cfg


def expand(p: str) -> Path:
    q = Path(os.path.expandvars(os.path.expanduser(str(p))))
    return q if q.is_absolute() else (HERE / q).resolve()


def load_fast_tasks_module(cfg: dict):
    """Reuse the Outlook script's tested pieces, and its run.lock so only one tool writes the Task Inbox."""
    global FT
    p = expand(cfg["FastTasksScriptPath"]) if cfg["FastTasksScriptPath"] else (
        HERE.parent / "INFRAMARK_Outlook_2_Fast_Task" / "outlook_to_fast_tasks.py")
    if not p.exists():
        raise RuntimeError(f"Outlook Fast Tasks script not found: {p}. Set FastTasksScriptPath in config.json.")
    spec = importlib.util.spec_from_file_location("outlook_to_fast_tasks", p)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["outlook_to_fast_tasks"] = mod
    spec.loader.exec_module(mod)
    # Logs and status go to THIS folder; LOCK_FILE and backup\ stay shared with the Outlook script.
    mod.TXN_FILE, mod.LOG_FILE, mod.STATUS_FILE, mod.RUN_ID = TXN_FILE, LOG_FILE, STATUS_FILE, RUN_ID
    mod.apply_runtime_cfg(cfg)
    FT = mod
    return mod


class RecorderTray:
    """The Outlook script's tray icon, with its own tooltip."""

    def __init__(self) -> None:
        self.t = FT.Tray()
        self.set_tip("Teams Call Recorder")

    def set_tip(self, tip: str) -> None:
        t = self.t
        if not t.hwnd:
            return
        try:
            t.gui.Shell_NotifyIcon(t.gui.NIM_MODIFY, (t.hwnd, 0, t.gui.NIF_TIP, 0, t.hicon, tip[:120]))
        except Exception:
            pass

    def notify(self, text: str, level: str = "info", title: str = "Teams Recorder") -> None:
        self.t.notify(title, text, level)

    def wait(self, s: float) -> None:
        self.t.wait(s)

    def close(self) -> None:
        self.t.close()


def clean_name(s: str, limit: int = 90) -> str:
    s = re.sub(r'[\\/:*?"<>|\[\]#^]', " ", s or "")
    s = re.sub(r"\s+", " ", s).strip(" .-")
    return s[:limit].strip(" .-") or "Teams call"


def read_json(p: Path) -> dict:
    return json.loads(p.read_text(encoding="utf-8"))


def write_json(p: Path, d: dict) -> None:
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, indent=2, default=str), encoding="utf-8")
    os.replace(tmp, p)


# ============================================================================ call detection (Windows)
MIC_KEY = r"Software\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore\microphone"


def mic_users() -> list[tuple[str, bool]]:
    """Every app Windows tracks for microphone use: (registry key name, currently using the mic)."""
    import winreg

    out = []
    for sub in (MIC_KEY, MIC_KEY + r"\NonPackaged"):
        try:
            k = winreg.OpenKey(winreg.HKEY_CURRENT_USER, sub)
        except OSError:
            continue
        with k:
            i = 0
            while True:
                try:
                    name = winreg.EnumKey(k, i)
                except OSError:
                    break
                i += 1
                if name == "NonPackaged":
                    continue
                try:
                    with winreg.OpenKey(k, name) as sk:
                        start = winreg.QueryValueEx(sk, "LastUsedTimeStart")[0]
                        stop = winreg.QueryValueEx(sk, "LastUsedTimeStop")[0]
                except OSError:
                    continue
                out.append((name, bool(start) and stop == 0))
    return out


def teams_in_call(cfg: dict) -> bool:
    pats = [p.lower() for p in cfg["TeamsMicKeyPatterns"]]
    return any(active and any(p in name.lower() for p in pats) for name, active in mic_users())


_PROC_NAMES: dict[int, str] = {}


def process_name(pid: int) -> str:
    if pid in _PROC_NAMES:
        return _PROC_NAMES[pid]
    name = ""
    try:
        k = ctypes.windll.kernel32
        h = k.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if h:
            buf = ctypes.create_unicode_buffer(1024)
            size = ctypes.c_ulong(1024)
            if k.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)):
                name = Path(buf.value).name.lower()
            k.CloseHandle(h)
    except Exception:
        pass
    if len(_PROC_NAMES) > 500:
        _PROC_NAMES.clear()
    _PROC_NAMES[pid] = name
    return name


def teams_window_titles(cfg: dict) -> list[str]:
    try:
        import win32gui
        import win32process
    except ImportError:
        return []
    procs = {p.lower() for p in cfg["TeamsProcessNames"]}
    titles: list[str] = []

    def cb(hwnd, _):
        try:
            if win32gui.IsWindowVisible(hwnd):
                title = win32gui.GetWindowText(hwnd)
                if title:
                    _, pid = win32process.GetWindowThreadProcessId(hwnd)
                    if process_name(pid) in procs:
                        titles.append(title)
        except Exception:
            pass
        return True

    try:
        win32gui.EnumWindows(cb, None)
    except Exception:
        pass
    return titles


NAV_WORDS = {"chat", "activity", "calendar", "teams", "calls", "files", "apps", "copilot", "communities",
             "onedrive", "assignments", "approvals", "planner", "search", "notifications", "settings", "people",
             "meet", "home"}


def title_candidate(title: str, ignore: set[str]) -> tuple[str | None, int]:
    """(name, weight) from one Teams window title. Call/meeting windows weigh more than the main window."""
    t = re.sub(r"\s*\|\s*Microsoft Teams.*$", "", title, flags=re.I).strip()
    if not t or t.lower() in ignore:
        return None, 0
    parts = [p.strip() for p in t.split("|") if p.strip()]
    if not parts:
        return None, 0
    if parts[0].lower() in NAV_WORDS:  # main window, e.g. "Chat | Craig Patton": weak hint
        cand = parts[1] if len(parts) > 1 else None
        return (cand, 1) if cand and cand.lower() not in ignore and cand.lower() not in NAV_WORDS else (None, 0)
    return parts[0], 3


# ============================================================================ Outlook calendar
def find_calendar_meeting(when: datetime, cfg: dict) -> dict | None:
    try:
        import pythoncom
        import win32com.client

        pythoncom.CoInitialize()
        ns = win32com.client.Dispatch("Outlook.Application").GetNamespace("MAPI")
        items = ns.GetDefaultFolder(9).Items  # olFolderCalendar
        items.IncludeRecurrences = True
        items.Sort("[Start]")
        hi = when + timedelta(minutes=int(cfg["CalendarEarlyMin"]))
        lo = when - timedelta(minutes=int(cfg["CalendarLateMin"]))
        flt = f"[Start] <= '{hi:%m/%d/%Y %I:%M %p}' AND [End] >= '{lo:%m/%d/%Y %I:%M %p}'"
        res = items.Restrict(flt)
        best, best_score = None, None
        it, n = res.GetFirst(), 0
        while it is not None and n < 60:
            n += 1
            try:
                if it.Class == 26:  # olAppointment
                    start, end = FT._com_dt(it.Start), FT._com_dt(it.End)
                    body = str(it.Body or "")
                    loc = str(it.Location or "")
                    is_teams = bool(getattr(it, "IsOnlineMeeting", False)) or "teams.microsoft.com" in body.lower() \
                        or "microsoft teams" in loc.lower()
                    declined = int(getattr(it, "ResponseStatus", 0)) == 4
                    if start and end and not declined and (is_teams or not cfg["CalendarRequireTeamsLink"]) \
                            and not getattr(it, "AllDayEvent", False):
                        score = abs((start - when).total_seconds())
                        if best_score is None or score < best_score:
                            best_score = score
                            best = {
                                "subject": str(it.Subject or ""),
                                "organizer": str(it.Organizer or ""),
                                "required": str(it.RequiredAttendees or ""),
                                "optional": str(it.OptionalAttendees or ""),
                                "categories": str(it.Categories or ""),
                                "start": f"{start:%Y-%m-%d %H:%M}",
                                "end": f"{end:%Y-%m-%d %H:%M}",
                                "agenda": trim_invite(body),
                            }
            except Exception as e:
                write_log(f"Calendar item skipped: {e!r}")
            it = res.GetNext()
        return best
    except Exception as e:
        write_log(f"Calendar lookup failed: {e!r}")
        txn("CALENDAR_FAILED", repr(e))
        return None


def trim_invite(body: str) -> str:
    body = body.replace("\r", "")
    cut = re.search(r"^_{10,}|^\s*Microsoft Teams (meeting|Need help)|^\s*Join (on your computer|the meeting)",
                    body, re.M | re.I)
    if cut:
        body = body[: cut.start()]
    return re.sub(r"\n{3,}", "\n\n", body).strip()[:3000]


def project_from(text_cats: str, subject: str) -> str:
    p = FT.get_project_id(text_cats)
    if p != "?":
        return p
    m = re.search(r"\b([PpCc]\d{7})\b", subject or "")
    return m.group(1).upper() if m else "?"


# ============================================================================ audio devices
def dshow_audio_devices(ffmpeg: str) -> list[str]:
    p = subprocess.run([ffmpeg, "-hide_banner", "-list_devices", "true", "-f", "dshow", "-i", "dummy"],
                       capture_output=True, creationflags=NO_WINDOW)
    text = p.stderr.decode("utf-8", "replace")
    return parse_dshow_list(text)


def parse_dshow_list(text: str) -> list[str]:
    devs, section = [], None
    for line in text.splitlines():
        if "DirectShow audio devices" in line:
            section = "audio"
            continue
        if "DirectShow video devices" in line:
            section = "video"
            continue
        if "Alternative name" in line:
            continue
        m = re.search(r'"([^"]+)"\s*(?:\((audio|video|none)\))?\s*$', line)
        if not m:
            continue
        kind = m.group(2) or section
        if kind == "audio" and m.group(1) not in devs:
            devs.append(m.group(1))
    return devs


LOOPBACK_HINTS = ("stereo mix", "virtual-audio-capturer", "what u hear", "loopback", "cable output")


def pick_mic(devs: list[str], prefs: list[str]) -> str | None:
    for p in prefs:
        for d in devs:
            if p.lower() in d.lower():
                return d
    for d in devs:
        if not any(h in d.lower() for h in LOOPBACK_HINTS):
            return d
    return None


class WasapiLoopback:
    """What you hear (Teams' audio output) via WASAPI loopback, streamed as PCM into ffmpeg's stdin.
    WASAPI delivers nothing while the output is silent, so silence is padded against the wall clock to keep
    this channel in step with the microphone."""

    def __init__(self, hint: str = "") -> None:
        import pyaudiowpatch as pa  # pip install PyAudioWPatch

        self.pa_mod = pa
        self.pa = pa.PyAudio()
        wasapi = self.pa.get_host_api_info_by_type(pa.paWASAPI)
        default_out = self.pa.get_device_info_by_index(wasapi["defaultOutputDevice"])
        loops = list(self.pa.get_loopback_device_info_generator())
        dev = None
        if hint:
            dev = next((d for d in loops if hint.lower() in d["name"].lower()), None)
        if dev is None:
            dev = next((d for d in loops if default_out["name"] in d["name"]), None)
        if dev is None:
            self.pa.terminate()
            raise RuntimeError(f"No WASAPI loopback device for '{hint or default_out['name']}'")
        self.dev = dev
        self.name = dev["name"]
        self.rate = int(dev["defaultSampleRate"])
        self.ch = max(1, int(dev["maxInputChannels"]))
        self.q: queue.Queue = queue.Queue()
        self.stop_evt = threading.Event()
        self.stream = None
        self.thread = None
        self.sink = None

    def _cb(self, in_data, frame_count, time_info, status):
        self.q.put(in_data)
        return (None, self.pa_mod.paContinue)

    def start(self, sink) -> None:
        self.sink = sink
        self.stream = self.pa.open(format=self.pa_mod.paInt16, channels=self.ch, rate=self.rate, input=True,
                                   input_device_index=self.dev["index"], frames_per_buffer=1024,
                                   stream_callback=self._cb)
        self.thread = threading.Thread(target=self._writer, daemon=True)
        self.thread.start()

    def _writer(self) -> None:
        frame = self.ch * 2
        bps = self.rate * frame
        t0, written = time.monotonic(), 0
        try:
            while not self.stop_evt.is_set():
                try:
                    chunk = self.q.get(timeout=0.05)
                except queue.Empty:
                    chunk = None
                if chunk:
                    self.sink.write(chunk)
                    written += len(chunk)
                lag = int((time.monotonic() - t0) * bps) - written
                if lag > bps // 4 and self.q.empty():  # >250 ms behind and nothing queued: output is silent
                    pad = lag - lag % frame
                    self.sink.write(b"\0" * pad)
                    written += pad
        except (BrokenPipeError, OSError, ValueError) as e:
            write_log(f"Loopback writer stopped: {e!r}")
        finally:
            try:
                while not self.q.empty():
                    self.sink.write(self.q.get_nowait())
            except Exception:
                pass
            try:
                self.sink.close()  # EOF -> ffmpeg finishes the file
            except Exception:
                pass

    def stop(self) -> None:
        try:
            if self.stream:
                self.stream.stop_stream()
                self.stream.close()
        except Exception:
            pass
        self.stop_evt.set()
        if self.thread:
            self.thread.join(timeout=5)
        try:
            self.pa.terminate()
        except Exception:
            pass


class Recorder:
    """One ffmpeg process. Two sources -> stereo file (left = you, right = others); one source -> mono."""

    def __init__(self, cfg: dict, out_path: Path) -> None:
        self.cfg, self.out = cfg, out_path
        self.proc = None
        self.loop: WasapiLoopback | None = None
        self.layout = ""
        self.mic = ""
        self.loop_name = ""
        self.started = None

    def start(self) -> None:
        cfg = self.cfg
        ff = cfg["FfmpegPath"]
        inputs: list[tuple[str, list[str]]] = []
        devs = dshow_audio_devices(ff)
        mic = pick_mic(devs, list(cfg["MicDevices"]))
        if mic:
            self.mic = mic
            inputs.append(("me", ["-f", "dshow", "-thread_queue_size", "1024", "-audio_buffer_size", "50",
                                  "-i", f"audio={mic}"]))
        mode = str(cfg["LoopbackMode"]).lower()
        if mode == "wasapi":
            try:
                self.loop = WasapiLoopback(cfg["LoopbackDevice"])
                self.loop_name = self.loop.name
                inputs.append(("others", ["-f", "s16le", "-ar", str(self.loop.rate), "-ac", str(self.loop.ch),
                                          "-thread_queue_size", "1024", "-i", "pipe:0"]))
            except Exception as e:
                self.loop = None
                txn("LOOPBACK_FAILED", f"{e!r}  (the other side of the call will NOT be recorded)")
        elif mode == "dshow":
            want = cfg["LoopbackDevice"] or next((d for d in devs if any(h in d.lower() for h in LOOPBACK_HINTS)), "")
            dev = next((d for d in devs if want and want.lower() in d.lower()), None)
            if dev:
                self.loop_name = dev
                inputs.append(("others", ["-f", "dshow", "-thread_queue_size", "1024", "-audio_buffer_size", "50",
                                          "-i", f"audio={dev}"]))
            else:
                txn("LOOPBACK_FAILED", f"DirectShow loopback device '{want}' not found in {devs}")
        if not inputs:
            raise RuntimeError(f"No audio input available (DirectShow devices: {devs})")

        def chan(idx: int, role: str) -> str:  # any channel count -> one mono channel
            return f"[{idx}:a]aresample=48000,aformat=channel_layouts=mono[{role}]"

        if len(inputs) == 2:
            fc = f"{chan(0, 'me')};{chan(1, 'others')};[me][others]amerge=inputs=2,pan=stereo|c0=c0|c1=c1[out]"
            self.layout = "stereo"  # left = me, right = others
        else:
            role = inputs[0][0]
            fc = f"{chan(0, role)};[{role}]anull[out]"
            self.layout = role  # "me" or "others"
        args = [ff, "-hide_banner", "-loglevel", "warning", "-y"]
        for _, a in inputs:
            args += a
        args += ["-filter_complex", fc, "-map", "[out]", *cfg["AudioCodecArgs"],
                 "-t", str(int(float(cfg["MaxRecordingHours"]) * 3600)), str(self.out)]
        self.errlog = open(self.out.with_suffix(".ffmpeg.log"), "w", encoding="utf-8", errors="replace")
        self.proc = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=self.errlog,
                                     creationflags=NO_WINDOW)
        self.started = datetime.now()
        if self.loop:
            self.loop.start(self.proc.stdin)
        txn("FFMPEG_START", f"pid={self.proc.pid} mic='{self.mic}' loopback='{self.loop_name}' layout={self.layout} "
                            f"file={self.out}")

    def alive(self) -> bool:
        return self.proc is not None and self.proc.poll() is None

    def stop(self) -> None:
        if not self.proc:
            return
        if self.loop:
            self.loop.stop()  # closes ffmpeg's stdin -> clean end of file
        else:
            try:
                self.proc.stdin.write(b"q")
                self.proc.stdin.flush()
                self.proc.stdin.close()
            except Exception:
                pass
        try:
            self.proc.wait(timeout=30)
        except subprocess.TimeoutExpired:
            self.proc.terminate()  # Ogg stays readable even if ffmpeg is killed
            try:
                self.proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.proc.kill()
        try:
            self.errlog.close()
        except Exception:
            pass
        txn("FFMPEG_STOP", f"rc={self.proc.returncode} file={self.out}")


# ============================================================================ transcription
def audio_info(ffmpeg: str, path: Path) -> tuple[int, float]:
    p = subprocess.run([ffmpeg, "-hide_banner", "-i", str(path)], capture_output=True, creationflags=NO_WINDOW)
    t = p.stderr.decode("utf-8", "replace")
    ch = 1
    m = re.search(r"Audio:.*?,\s*\d+ Hz,\s*([^,]+)", t)
    if m:
        lay = m.group(1).strip()
        num = re.match(r"(\d+) channels", lay)
        ch = int(num.group(1)) if num else (1 if lay.startswith("mono") else 2)
    d = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", t)
    dur = int(d.group(1)) * 3600 + int(d.group(2)) * 60 + float(d.group(3)) if d else 0.0
    return ch, dur


def to_wav(ffmpeg: str, src: Path, dst: Path, channel: int | None) -> None:
    af = ["-af", f"pan=mono|c0=c{channel}"] if channel is not None else ["-ac", "1"]
    p = subprocess.run([ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-i", str(src), *af, "-ar", "16000",
                        "-c:a", "pcm_s16le", str(dst)], capture_output=True, creationflags=NO_WINDOW)
    if p.returncode != 0:
        raise RuntimeError(f"ffmpeg could not convert {src.name}: {p.stderr.decode('utf-8', 'replace')[:400]}")


_FW_MODEL = None


def transcribe_wav(cfg: dict, wav: Path, prompt: str) -> list[tuple[float, float, str]]:
    engine = str(cfg["TranscribeEngine"]).lower()
    if engine in ("whisper.cpp", "whispercpp", "whisper-cpp"):
        exe, model = expand(cfg["WhisperCppExe"]), expand(cfg["WhisperModel"])
        if not exe.exists():
            raise RuntimeError(f"whisper.cpp not found: {exe} (WhisperCppExe in config.json)")
        if not model.exists():
            raise RuntimeError(f"Whisper model not found: {model} (WhisperModel in config.json)")
        threads = int(cfg["WhisperThreads"]) or max(1, (os.cpu_count() or 4) - 1)
        base = wav.with_suffix("")
        args = [str(exe), "-m", str(model), "-f", str(wav), "-l", cfg["WhisperLanguage"], "-t", str(threads),
                "-oj", "-of", str(base), "-np"]
        if prompt:
            args += ["--prompt", prompt]
        p = subprocess.run(args, capture_output=True, creationflags=NO_WINDOW | BELOW_NORMAL)
        js = base.with_suffix(".json")
        if p.returncode != 0 or not js.exists():
            raise RuntimeError(f"whisper.cpp failed (exit {p.returncode}): {p.stderr.decode('utf-8', 'replace')[-500:]}")
        data = json.loads(js.read_text(encoding="utf-8", errors="replace"))
        js.unlink(missing_ok=True)
        return [(s["offsets"]["from"] / 1000, s["offsets"]["to"] / 1000, s["text"].strip())
                for s in data.get("transcription", [])]
    if engine in ("faster-whisper", "faster_whisper"):
        global _FW_MODEL
        from faster_whisper import WhisperModel  # pip install faster-whisper

        if _FW_MODEL is None:
            _FW_MODEL = WhisperModel(cfg["WhisperModel"], device="cpu", compute_type="int8")
        segs, _info = _FW_MODEL.transcribe(str(wav), language=cfg["WhisperLanguage"] or None, vad_filter=True,
                                           initial_prompt=prompt or None)
        return [(s.start, s.end, s.text.strip()) for s in segs]
    raise RuntimeError(f"TranscribeEngine '{cfg['TranscribeEngine']}' is not supported "
                       "(use whisper.cpp or faster-whisper; or process a Teams/Copilot transcript with --transcript).")


NOISE_RE = re.compile(r"^\s*[\[\(][^\]\)]*[\]\)]\s*$")  # [BLANK_AUDIO], (music), [inaudible]...


def clean_segments(segs: list[tuple[float, float, str]]) -> list[tuple[float, float, str]]:
    out, last, rep = [], "", 0
    for s, e, t in segs:
        t = re.sub(r"\[BLANK_AUDIO\]", "", t).strip()
        if not t or NOISE_RE.match(t):
            continue
        rep = rep + 1 if t == last else 0
        last = t
        if rep >= 2:  # whisper repeating itself on silence
            continue
        out.append((s, e, t))
    return out


def _norm(t: str) -> str:
    return re.sub(r"[^a-z0-9 ]", "", t.lower())


def drop_echo(me: list, others: list) -> tuple[list, int]:
    """Drop mic segments that are only the far side leaking from your speakers into the microphone."""
    kept, dropped = [], 0
    for s, e, t in me:
        nt = _norm(t)
        echo = False
        for s2, e2, t2 in others:
            if s2 > e + 2:
                break
            if e2 < s - 2:
                continue
            if nt and difflib.SequenceMatcher(None, nt, _norm(t2)).ratio() >= 0.75:
                echo = True
                break
        if echo:
            dropped += 1
        else:
            kept.append((s, e, t))
    return kept, dropped


def ts(sec: float) -> str:
    sec = int(sec)
    h, m, s = sec // 3600, sec % 3600 // 60, sec % 60
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


def merge_turns(tagged: list[tuple[float, float, str, str]]) -> str:
    tagged.sort(key=lambda x: x[0])
    turns: list[list] = []
    for s, e, who, t in tagged:
        if turns and turns[-1][1] == who and s - turns[-1][3] < 3:
            turns[-1][2] += " " + t
            turns[-1][3] = e
        else:
            turns.append([s, who, t, e])
    return "\n".join(f"[{ts(s)}] {who}: {t}" for s, who, t, _ in turns)


def transcribe_recording(cfg: dict, audio: Path, layout: str, meta: dict) -> tuple[str, str, list[str]]:
    """Returns (transcript text, label description, notes)."""
    ff = cfg["FfmpegPath"]
    me_label = cfg["MyLabel"]
    cal = meta.get("calendar") or {}
    names = ", ".join(x for x in [cal.get("organizer", ""), cal.get("required", ""), cal.get("optional", "")] if x)
    prompt = (cfg["WhisperPrompt"] + (" Participants: " + names if names else ""))[:800]
    notes: list[str] = []
    work = audio.parent / f"_tmp_{uuid.uuid4().hex[:6]}"
    work.mkdir(exist_ok=True)
    try:
        ch, dur = audio_info(ff, audio)
        txn("TRANSCRIBE", f"file={audio.name} channels={ch} duration_min={dur / 60:.1f} layout={layout} "
                          f"engine={cfg['TranscribeEngine']}")
        if layout == "stereo" and ch >= 2 and cfg["SplitChannels"]:
            wl, wr = work / "me.wav", work / "others.wav"
            to_wav(ff, audio, wl, 0)
            to_wav(ff, audio, wr, 1)
            me = clean_segments(transcribe_wav(cfg, wl, prompt))
            others = clean_segments(transcribe_wav(cfg, wr, prompt))
            if cfg["EchoFilter"]:
                me, dropped = drop_echo(me, others)
                if dropped:
                    notes.append(f"{dropped} microphone segment(s) dropped as speaker echo of the other side.")
            tagged = [(s, e, me_label, t) for s, e, t in me] + [(s, e, "Others", t) for s, e, t in others]
            labels = (f'"{me_label}" = Nick\'s own microphone (reliable). "Others" = everyone else on the call '
                      "(several people, not separated): work out who is speaking from names used, the invite list "
                      "and context. If unsure, say so in \"check\".")
        else:
            w = work / "mix.wav"
            to_wav(ff, audio, w, None)
            who = {"me": me_label, "others": "Others"}.get(layout, "Speaker")
            tagged = [(s, e, who, t) for s, e, t in clean_segments(transcribe_wav(cfg, w, prompt))]
            labels = {"me": f'Only Nick\'s microphone was recorded ("{me_label}"); the other side is missing.',
                      "others": 'Only the other side was recorded ("Others"); Nick\'s microphone is missing.'}.get(
                layout, '"Speaker" = everyone (single mixed track): work out who is speaking from context.')
            if layout == "me":
                notes.append("Only your microphone was recorded (loopback failed): the other side is missing.")
        return merge_turns(tagged), labels, notes
    finally:
        shutil.rmtree(work, ignore_errors=True)


# ============================================================================ existing transcripts (Teams / Copilot)
def read_transcript_file(path: Path) -> tuple[str, str]:
    ext = path.suffix.lower()
    if ext == ".vtt":
        return parse_vtt(path.read_text(encoding="utf-8-sig", errors="replace"))
    if ext == ".docx":
        with zipfile.ZipFile(path) as z:
            xml = z.read("word/document.xml").decode("utf-8", "replace")
        paras = []
        for p in re.findall(r"<w:p[ >].*?</w:p>", xml, re.S):
            t = "".join(re.findall(r"<w:t[^>]*>(.*?)</w:t>", p, re.S))
            if t.strip():
                paras.append(html.unescape(t))
        return "\n".join(paras), "Speaker names as given in the exported transcript."
    return path.read_text(encoding="utf-8-sig", errors="replace"), "Transcript as supplied."


def parse_vtt(text: str) -> tuple[str, str]:
    tagged = []
    for block in re.split(r"\n\s*\n", text.replace("\r", "")):
        lines = [l for l in block.split("\n") if l.strip()]
        ti = next((i for i, l in enumerate(lines) if "-->" in l), None)
        if ti is None:
            continue
        m = re.match(r"\s*(?:(\d+):)?(\d+):(\d+)(?:[.,](\d+))?", lines[ti])
        if not m:
            continue
        start = int(m.group(1) or 0) * 3600 + int(m.group(2)) * 60 + int(m.group(3))
        body = " ".join(lines[ti + 1:])
        sp = re.search(r"<v\s+([^>]+)>", body)
        who = sp.group(1).strip() if sp else "Speaker"
        t = html.unescape(re.sub(r"<[^>]+>", "", body)).strip()
        if t:
            tagged.append((float(start), float(start), who, t))
    return merge_turns(tagged), "Speaker names come from the Teams/Copilot transcript."


# ============================================================================ Claude: minutes + Fast Tasks
MEETING_PROMPT = Template("""\
You are writing meeting minutes and Fast Task lines for Nick (Senior PM, Automation & Intelligence, Inframark) from ONE Teams call transcript. Follow the Fast Task formatting spec below exactly.

=== FAST TASK SPEC (skill) ===
$spec
=== END SPEC === (Ignore any "Output" section of the spec; your reply format is defined at the end of this message.)

=== CONTEXT ===
Today (America/New_York): $today. Every DateOffset is whole days from TODAY.
Meeting: "$name"
Started: $start   Duration: $duration
Relative dates said in the meeting ("tomorrow", "Friday", "next week") are relative to the MEETING date; convert them to offsets from today.
Project ID for EVERY line: $proj   (write it exactly in slot 1. "?" means unknown: keep "?" unless the transcript itself states a project ID, P + 7 digits or C + 7 digits; then use that ID and put it in "project_id".)
Organizer: $organizer
Invited: $invited
Invite text / agenda:
$agenda
$known_tags

=== TRANSCRIPT LABELS ===
$labels

=== RULES ===
- Only what was said. An owner, date or number nobody stated is "not stated" in the minutes and email.
- Decision versus deferred: record as a decision only what the people actually agreed or closed. If one side proposes and the other says "that's for the RFI", it is a deferred question.
- Fast Task lines: only firm commitments and assignments, not options discussed. One action per line; merge repeats; split one sentence holding two actions.
- Nick's Requester/Responsible stay blank, never #Nick.
- Requester = who asked for the work in the meeting. Work someone volunteered, or that Nick asked for: Requester blank. Responsible = who does it. Phrase delegated tasks so the log reads "Nick asked <person> to <task>" ("send the RFI question text to Nick", not "get the RFI question text from the team"). Tasks only Nick can do stay with Responsible blank.
- Tags: use the known tag when the name matches. For other clearly named people (the invite list helps) build #First-Last and list it in "check". If you cannot tell who will do it, leave Responsible blank, phrase it as a follow-up for Nick ("get X from the dev team") and list it in "check".
- DateOffset: a stated date -> its offset from today; nothing stated -> 7 and list it in "check".
- Speech-to-text slips: fix obvious ones in names and terms (SCADA, PLC, HMI, VFD, RTU, I/O, FAT, SAT, O&M, RFI, submittal) using the known names and the invite list; keep numbers, tags, versions and section numbers as transcribed and flag uncertain ones in "check".
- Never put "//" inside a field. Do not add a Reference to the lines; the script links every line to the meeting note.
- Email: plain text, no recipients, ends with "Best regards," and no name. Under about 350 words, same facts as the minutes, dates only where stated. Body layout: "Hi all," / thanks + "Here is a summary of what we covered and agreed. Please reply if I have missed or misstated anything." / "Key points" (one line each) / "Actions" (numbered, "<Owner>: <action> <by date if stated>.") / "Open items" / "Best regards,".
- suggested_name: a short name for this call (meeting topic, or "Call with <Name>"), no date, no project ID.

=== TRANSCRIPT ===
$transcript

=== REPLY FORMAT ===
Reply with ONE JSON object and nothing else (no code fences, no commentary):
{"suggested_name": "", "project_id": "", "speakers": "<who you think was on the call and how you identified them>", "summary": ["<key point>"], "actions": [{"action": "", "owner": "", "expected": "<date or timing stated, else No date stated>"}], "decisions": [{"decision": "", "context": ""}], "questions": [{"question": "", "asked_by": "", "answer": "<answer, or Deferred to ... / Not answered>", "answered_by": ""}], "open_items": ["<request not yet fulfilled, question taken away>"], "email_subject": "Meeting summary: <topic> - <two or three key items>", "email_body": "", "lines": ["<fast task line>"], "check": ["<short assumption or doubt>"]}
Use empty arrays where there is nothing.
""")


def build_prompt(cfg: dict, meta: dict, transcript: str, labels: str, now: datetime) -> str:
    spec = FT.FALLBACK_SPEC
    sp = cfg["FastTaskSkillPath"]
    if sp and expand(sp).exists():
        spec = re.sub(r"\A---.*?---\s*", "", expand(sp).read_text(encoding="utf-8"), count=1, flags=re.S)
    cal = meta.get("calendar") or {}
    lim = int(cfg["MaxTranscriptChars"])
    if len(transcript) > lim:
        transcript = transcript[: lim // 2] + "\n[... middle of the transcript omitted for length ...]\n" + \
                     transcript[-lim // 2:]
    start = datetime.fromisoformat(meta["started"])
    dur = int(meta.get("duration_sec") or 0)
    return MEETING_PROMPT.substitute(
        spec=spec, today=now.strftime("%Y-%m-%d (%A)"), name=meta["name"],
        start=f"{start:%Y-%m-%d %H:%M} ({start:%A})", duration=f"{dur // 60} min" if dur else "unknown",
        proj=meta.get("project", "?"), organizer=cal.get("organizer") or "(not from the calendar)",
        invited="; ".join(x for x in [cal.get("required", ""), cal.get("optional", "")] if x) or "(unknown)",
        agenda=cal.get("agenda") or "(none)", known_tags=FT.KNOWN_TAGS, labels=labels, transcript=transcript)


def add_reference(line: str, ref: str) -> str:
    t = FT.split_line(line)
    while len(t) > 6 and t[-1] == "":
        t.pop()
    n = len(t)
    prio = n >= 7 and re.fullmatch(r"[0-5]", t[6])
    if n == 6:
        t += ["", ref]
    elif n == 7:
        t += ["", ref] if prio else [ref]
    elif n == 8 and prio:
        t.append(ref)
    else:
        return line
    return re.sub(r" {2,}", " ", " // ".join(t))


def find_project_folder(vault: Path, proj: str, cfg: dict) -> Path:
    target = None
    if proj != "?":
        for root, dirs, _files in os.walk(vault):
            dirs[:] = [d for d in dirs if d not in (".obsidian", ".git", ".trash")]
            hit = next((d for d in dirs if d.upper().startswith(proj)), None)
            if hit:
                target = Path(root) / hit
                break
            if len(Path(root).relative_to(vault).parts) >= 5:
                dirs[:] = []
    target = target or (vault / cfg["UnfiledFolder"])
    if cfg["MeetingSubfolder"]:
        target = target / cfg["MeetingSubfolder"]
    return target


def cell(s) -> str:
    return re.sub(r"\s+", " ", str(s or "")).replace("|", "/").strip() or "-"


def render_note(meta: dict, res: dict, lines: list[str], checks: list[str], transcript: str, notes: list[str],
                audio_link: str) -> str:
    q = lambda v: '"' + str(v).replace("\\", "\\\\").replace('"', '\\"') + '"'  # noqa: E731
    cal = meta.get("calendar") or {}
    start = datetime.fromisoformat(meta["started"])
    dur = int(meta.get("duration_sec") or 0)
    out = ["---",
           f"meeting: {q(meta['name'])}",
           f"date: {start:%Y-%m-%d}",
           f"start: {q(f'{start:%H:%M}')}",
           f"duration_min: {dur // 60}",
           f"project: {meta.get('project', '?')}",
           f"organizer: {q(cal.get('organizer', ''))}",
           f"invited: {q('; '.join(x for x in [cal.get('required', ''), cal.get('optional', '')] if x))}",
           f"recording: {q(meta.get('audio', ''))}",
           "source: teams-recorder",
           "---", "", f"# {meta['name']} – Transcript and Minutes", ""]
    if audio_link:
        out += [audio_link, ""]
    if res.get("summary"):
        out += ["## Key points", "", *[f"- {s}" for s in res["summary"]], ""]
    acts = res.get("actions") or []
    out += ["## Agreed actions", ""]
    if acts:
        out += ["| # | Action | Owner | Expected |", "| --- | --- | --- | --- |",
                *[f"| {i} | {cell(a.get('action'))} | {cell(a.get('owner'))} | {cell(a.get('expected'))} |"
                  for i, a in enumerate(acts, 1)]]
    else:
        out.append("No actions were agreed.")
    out.append("")
    decs = res.get("decisions") or []
    out += ["## Decisions", ""]
    out += [f"{i}. **{d.get('decision', '')}** {d.get('context', '')}".rstrip() for i, d in enumerate(decs, 1)] \
        if decs else ["No decisions were recorded."]
    out.append("")
    qs = res.get("questions") or []
    if qs:
        out += ["## Questions and answers", "", "| # | Question (asked by) | Answer (given by) |", "| --- | --- | --- |",
                *[f"| {i} | {cell(x.get('question'))} ({cell(x.get('asked_by'))}) | {cell(x.get('answer'))} "
                  f"({cell(x.get('answered_by'))}) |" for i, x in enumerate(qs, 1)], ""]
    if res.get("open_items"):
        out += ["## Open items", "", *[f"- {s}" for s in res["open_items"]], ""]
    if lines:
        out += ["## Fast Task lines", "", "Added to the Task Inbox capture field for review:", "", "```",
                *lines, "```", ""]
    if checks or notes:
        out += ["## Check", "", *[f"- {c}" for c in [*notes, *checks]], ""]
    if res.get("email_body"):
        out += ["## Summary email (draft)", "", f"**Subject:** {res.get('email_subject', '')}", "", "```text",
                res["email_body"].strip(), "```", ""]
    if res.get("speakers"):
        out += ["## Transcript", "", f"Auto-transcribed; speaker identification by Claude: {res['speakers']}", ""]
    else:
        out += ["## Transcript", ""]
    out += [transcript, ""]
    return "\n".join(out)


def create_outlook_draft(subject: str, body: str) -> None:
    import pythoncom
    import win32com.client

    pythoncom.CoInitialize()
    m = win32com.client.Dispatch("Outlook.Application").CreateItem(0)
    m.Subject = subject
    m.Body = body
    m.Save()


def resolve_vault(cfg: dict) -> tuple[Path, Path]:
    vs = cfg["VaultPath"] or FT.find_vault_root(HERE)
    if not vs or not Path(vs).is_dir():
        raise RuntimeError("Vault not found (no .obsidian folder above the script, and VaultPath is empty or wrong).")
    vault = Path(vs)
    inbox = next(vault.rglob(cfg["TaskInboxName"]), None)
    if inbox is None:
        raise RuntimeError(f"Task Inbox '{cfg['TaskInboxName']}' not found under the vault.")
    return vault, inbox


def summarize_meeting(cfg: dict, meta: dict, transcript: str, labels: str, notes: list[str], tray, dry_run: bool,
                      sidecar: Path | None = None) -> dict:
    vault, inbox = resolve_vault(cfg)
    if cfg["CheckClaudeLogin"]:
        FT.ensure_claude_login(cfg, tray.t)
    set_status("processing", f"Claude: {meta['name']}")
    now = FT.now_in_tz(cfg["TimeZoneId"])
    prompt = build_prompt(cfg, meta, transcript, labels, now)
    txn("CLAUDE_CALL", f"meeting='{meta['name']}' prompt_chars={len(prompt)} transcript_chars={len(transcript)}")
    t0 = time.time()
    raw = FT.invoke_claude(prompt, cfg["ClaudeCommand"], int(cfg["ClaudeTimeoutSec"]))
    write_log(f"Claude raw: {raw}")
    txn("CLAUDE_REPLY", f"seconds={time.time() - t0:.1f} chars={len(raw)}")
    res = FT.parse_reply(raw)
    checks = [str(c) for c in (res.get("check") or []) if c]
    for c in checks:
        txn("CLAUDE_CHECK", c)

    # project: calendar/category first; a stated ID in the transcript only if it really is in the text
    proj = meta.get("project", "?")
    pid = str(res.get("project_id") or "").strip().upper()
    if proj == "?" and re.fullmatch(r"[PC]\d{7}", pid) and pid.lower() in transcript.lower():
        proj = pid
        checks.append(f"Project ID {pid} taken from the transcript (no project category on the calendar entry).")
    meta["project"] = proj

    sug = clean_name(str(res.get("suggested_name") or ""))
    if meta.get("name_source") == "default" and sug and sug != "Teams call":
        meta["name"] = sug
        checks.append(f'Call name "{sug}" was suggested by Claude (no calendar entry or window title).')

    start = datetime.fromisoformat(meta["started"])
    note_name = f"{'NoProject' if proj == '?' else proj} - {start:%Y-%m-%d %H%M} - {clean_name(meta['name'], 80)}"
    folder = find_project_folder(vault, proj, cfg)
    if (folder / f"{note_name}.md").exists():
        note_name += f" ({uuid.uuid4().hex[:4]})"

    lines = []
    for l in [str(x).strip() for x in (res.get("lines") or []) if str(x).strip()]:
        l = FT.set_line_project(l, proj)
        if cfg["LinkTasksToMeetingNote"]:
            l = add_reference(l, f"[[{note_name}]]")
        errs = FT.test_fast_line(l)
        if errs and proj != "?":
            checks.append(f"Line failed validation ({'; '.join(errs)}): {l}")
        txn("LINE_GENERATED", (f"INVALID({'; '.join(errs)})  " if errs else "") + l)
        lines.append(l)
    if proj == "?":
        checks.append('No project ID (calendar category / subject / transcript); slot 1 is "?" so processTasks '
                      "will bounce the lines back for you to fix.")

    # rename the audio if Claude gave a generic call a better name
    audio = Path(meta["audio"]) if meta.get("audio") else None
    if audio and audio.exists() and meta.get("name_source") == "default" and not dry_run:
        new = unique_path(audio.parent, f"{start:%Y-%m-%d %H%M} - {clean_name(meta['name'])}", audio.suffix)
        audio = rename_set(audio, new, sidecar)
        meta["audio"] = str(audio)

    audio_link = ""
    if audio and audio.exists():
        if cfg["CopyAudioToVault"] and not dry_run:
            folder.mkdir(parents=True, exist_ok=True)
            dst = folder / audio.name
            shutil.copy2(audio, dst)
            audio_link = f"![[{dst.name}]]"
        else:
            audio_link = f"[Open recording]({audio.as_uri()})"

    note = render_note(meta, res, lines, checks, transcript, notes, audio_link)
    report = [f"Run {RUN_ID}  {datetime.now():%Y-%m-%d %H:%M:%S}", f"=== {meta['name']}", f"Project: {proj}",
              f"Note: {folder / (note_name + '.md')}", "", "LINES:", *lines, "", "CHECK:",
              *[f"- {c}" for c in [*notes, *checks]], ""]
    LAST_RUN.write_text("\r\n".join(report) + "\r\n", encoding="utf-8")

    added = 0
    if dry_run:
        txn("DRYRUN_NO_WRITE", f"{len(lines)} line(s) generated, vault untouched")
        print("\n".join(report))
    else:
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f"{note_name}.md").write_text(note, encoding="utf-8")
        txn("NOTE_SAVED", str(folder / f"{note_name}.md"))
        if lines and cfg["AddToTaskInbox"]:
            FT.acquire_lock(tray.t)  # shared with the Outlook script
            try:
                added = FT.update_inbox(inbox, cfg["InboxProperty"], lines, [], "")
            finally:
                FT.release_lock()
        if cfg["CreateOutlookDraft"] and res.get("email_body"):
            try:
                create_outlook_draft(str(res.get("email_subject") or f"Meeting summary: {meta['name']}"),
                                     str(res["email_body"]))
                txn("DRAFT_SAVED", "summary email saved in Outlook Drafts")
            except Exception as e:
                txn("DRAFT_FAILED", repr(e))
    return {"note": note_name, "lines": len(lines), "added": added, "checks": len(checks) + len(notes)}


def unique_path(folder: Path, base: str, ext: str) -> Path:
    p = folder / f"{base}{ext}"
    n = 2
    while p.exists():
        p = folder / f"{base} ({n}){ext}"
        n += 1
    return p


def rename_set(audio: Path, new: Path, sidecar: Path | None) -> Path:
    """Rename the audio and its companions (.transcript.txt, .json, .ffmpeg.log)."""
    if new == audio:
        return audio
    old_base, new_base = audio.with_suffix(""), new.with_suffix("")
    for suffix in (".transcript.txt", ".ffmpeg.log"):
        src = Path(str(old_base) + suffix)
        if src.exists():
            os.replace(src, Path(str(new_base) + suffix))
    os.replace(audio, new)
    if sidecar and sidecar.exists():
        os.replace(sidecar, Path(str(new_base) + ".json"))
    txn("AUDIO_RENAMED", f"{audio.name} -> {new.name}")
    return new


# ============================================================================ one recording, start to finish
def process_recording(cfg: dict, sidecar: Path, tray, dry_run: bool = False) -> dict:
    meta = read_json(sidecar)
    audio = Path(meta["audio"])
    cache = Path(str(audio.with_suffix("")) + ".transcript.txt")
    if cache.exists():
        transcript = cache.read_text(encoding="utf-8")
        labels, notes = meta.get("labels", ""), list(meta.get("transcribe_notes", []))
        txn("TRANSCRIPT_CACHED", str(cache))
    else:
        set_status("processing", f"Transcribing: {meta['name']}")
        tray.notify(f"Transcribing \"{meta['name']}\"...")
        t0 = time.time()
        transcript, labels, notes = transcribe_recording(cfg, audio, meta.get("layout", ""), meta)
        cache.write_text(transcript, encoding="utf-8")
        meta.update(state="transcribed", labels=labels, transcribe_notes=notes)
        write_json(sidecar, meta)
        txn("TRANSCRIBED", f"seconds={time.time() - t0:.0f} chars={len(transcript)} file={cache.name}")
    if not transcript.strip():
        meta["state"] = "empty"
        write_json(sidecar, meta)
        txn("EMPTY_TRANSCRIPT", audio.name)
        return {"note": "", "lines": 0, "added": 0, "checks": 0}
    r = summarize_meeting(cfg, meta, transcript, labels, notes, tray, dry_run, sidecar)
    sidecar = Path(str(Path(meta["audio"]).with_suffix("")) + ".json") if meta.get("audio") else sidecar
    if not dry_run:
        meta.update(state="done", note=r["note"], processed=f"{datetime.now():%Y-%m-%d %H:%M:%S}")
        write_json(sidecar, meta)
    return r


def worker(cfg: dict, jobs: queue.Queue, tray) -> None:
    try:
        import pythoncom

        pythoncom.CoInitialize()
    except Exception:
        pass
    while True:
        sidecar = jobs.get()
        if sidecar is None:
            return
        if cfg["DeferProcessingDuringCalls"]:
            while CALL_ACTIVE.is_set():  # never compete with a live call for CPU
                time.sleep(5)
        name = sidecar.stem
        try:
            name = read_json(sidecar).get("name", name)
            r = process_recording(cfg, sidecar, tray)
            msg = (f"\"{name}\": {r['added']} task line(s) added to the Task Inbox"
                   + (f", {r['checks']} item(s) to check" if r["checks"] else "") + ". Note: " + r["note"])
            txn("MEETING_DONE", msg)
            tray.notify(msg)
            if not CALL_ACTIVE.is_set():
                set_status("idle", msg)
        except Exception as e:
            write_log(f"ERROR processing {sidecar}: {traceback.format_exc()}")
            txn("MEETING_FAILED", f"{name}: {e}")
            try:
                m = read_json(sidecar)
                m.update(state="failed", error=str(e))
                write_json(sidecar, m)
            except Exception:
                pass
            set_status("failed", f"{name}: {e}")
            tray.notify(f"Processing \"{name}\" FAILED: {e}", "error")
            FT.popup("Teams Recorder - processing failed",
                     f"{name}\n\n{e}\n\nThe recording is kept. Retry with:\n"
                     f"py -3.14 teams_call_recorder.py process --audio \"<the .ogg file>\"\n\nLogs: {TXN_FILE}", 0x30)


# ============================================================================ watcher
class CallSession:
    def __init__(self, cfg: dict, rec_dir: Path, work: Path) -> None:
        self.cfg, self.rec_dir = cfg, rec_dir
        self.start = datetime.now()
        stamp = f"{self.start:%Y%m%d-%H%M%S}"
        self.tmp_audio = work / f"rec-{stamp}.{cfg['AudioExtension']}"
        self.sidecar = work / f"rec-{stamp}.json"
        self.titles: dict[str, int] = {}
        self.calendar = find_calendar_meeting(self.start, cfg) if cfg["CalendarLookup"] else None
        self.rec = Recorder(cfg, self.tmp_audio)
        self.meta = {"state": "recording", "started": self.start.isoformat(timespec="seconds"),
                     "temp_audio": str(self.tmp_audio), "calendar": self.calendar}
        self.save()

    def save(self) -> None:
        write_json(self.sidecar, self.meta)

    def observe_titles(self) -> None:
        ignore = {t.lower() for t in self.cfg["IgnoreWindowTitles"]}
        for t in teams_window_titles(self.cfg):
            cand, w = title_candidate(t, ignore)
            if cand:
                self.titles[cand] = self.titles.get(cand, 0) + w

    def provisional_name(self) -> tuple[str, str]:
        if self.calendar and self.calendar.get("subject"):
            return clean_name(self.calendar["subject"]), "calendar"
        if self.titles:
            return clean_name(max(self.titles.items(), key=lambda kv: kv[1])[0]), "window"
        return "Teams call", "default"


def finalize_session(meta: dict, rec_dir: Path, tmp_sidecar: Path, end: datetime) -> Path | None:
    """Move a finished recording to its final name; returns the final sidecar (None if discarded)."""
    tmp_audio = Path(meta["temp_audio"])
    start = datetime.fromisoformat(meta["started"])
    meta["ended"] = end.isoformat(timespec="seconds")
    meta["duration_sec"] = int((end - start).total_seconds())
    return finalize_files(meta, rec_dir, tmp_audio, tmp_sidecar)


def finalize_files(meta: dict, rec_dir: Path, tmp_audio: Path, tmp_sidecar: Path) -> Path | None:
    start = datetime.fromisoformat(meta["started"])
    if not tmp_audio.exists() or tmp_audio.stat().st_size < 2048:
        txn("DISCARDED", f"no audio in {tmp_audio.name}")
        tmp_sidecar.unlink(missing_ok=True)
        return None
    cal = meta.get("calendar") or {}
    meta["project"] = project_from(cal.get("categories", ""), cal.get("subject", "") or meta.get("name", ""))
    audio = unique_path(rec_dir, f"{start:%Y-%m-%d %H%M} - {meta['name']}", tmp_audio.suffix)
    os.replace(tmp_audio, audio)
    log = tmp_audio.with_suffix(".ffmpeg.log")
    if log.exists():
        os.replace(log, audio.with_suffix(".ffmpeg.log"))
    meta.update(state="recorded", audio=str(audio))
    final = audio.with_suffix(".json")
    write_json(final, meta)
    tmp_sidecar.unlink(missing_ok=True)
    txn("RECORDING_SAVED", f"{audio}  duration_min={meta.get('duration_sec', 0) / 60:.1f}  name_source="
                           f"{meta.get('name_source')}")
    return final


def recover(cfg: dict, rec_dir: Path, work: Path, jobs: queue.Queue) -> None:
    """After a crash or reboot: finish half-written recordings and queue anything not yet processed."""
    queued: set[str] = set()
    for sc in sorted(work.glob("rec-*.json")):
        try:
            meta = read_json(sc)
            tmp = Path(meta.get("temp_audio", ""))
            end = datetime.fromtimestamp(tmp.stat().st_mtime) if tmp.exists() else datetime.now()
            meta.setdefault("name", "Teams call")
            meta.setdefault("name_source", "default")
            final = finalize_session(meta, rec_dir, sc, end)
            if final:
                if meta["duration_sec"] < int(cfg["MinCallSec"]):
                    txn("DISCARDED_SHORT", f"recovered {final.name}")
                    continue
                txn("RECOVERED", str(final))
                queued.add(final.name)
                jobs.put(final)
        except Exception as e:
            txn("RECOVER_FAILED", f"{sc.name}: {e!r}")
    for sc in sorted(rec_dir.glob("*.json")):
        try:
            if sc.name not in queued and read_json(sc).get("state") in ("recorded", "transcribed"):
                txn("REQUEUED", sc.name)
                jobs.put(sc)
        except Exception:
            pass


def single_instance() -> object:
    try:
        import win32api
        import win32event

        h = win32event.CreateMutex(None, False, "Local\\InframarkTeamsCallRecorder")
        if win32api.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
            return None
        return h
    except ImportError:
        return True


def watch(cfg: dict) -> int:
    mutex = single_instance()
    if mutex is None:
        print("The recorder is already running.")
        return 0
    STOP_FILE.unlink(missing_ok=True)
    tray = RecorderTray()
    rec_dir = expand(cfg["RecordingsFolder"])
    work = rec_dir / "_recording"
    work.mkdir(parents=True, exist_ok=True)
    txn("WATCH_START", f"recordings={rec_dir} loopback={cfg['LoopbackMode']} engine={cfg['TranscribeEngine']}")
    set_status("idle", "Waiting for a Teams call")
    jobs: queue.Queue = queue.Queue()
    threading.Thread(target=worker, args=(cfg, jobs, tray), daemon=True).start()
    recover(cfg, rec_dir, work, jobs)

    sess: CallSession | None = None
    on_since = off_since = None
    poll = float(cfg["PollSec"])
    paused_logged = False
    try:
        while not STOP_FILE.exists():
            now = time.time()
            try:
                active = teams_in_call(cfg)
            except Exception as e:
                write_log(f"Detection failed: {e!r}")
                active = False
            paused = PAUSE_FILE.exists()
            if paused != paused_logged:
                paused_logged = paused
                txn("PAUSED" if paused else "RESUMED", "")
                set_status("paused" if paused else "idle", "Recording paused (pause.flag)" if paused else "")
            if active:
                CALL_ACTIVE.set()
            if sess is None:
                if not active:
                    CALL_ACTIVE.clear()
                if active and not paused:
                    on_since = on_since or now
                    if now - on_since >= float(cfg["StartDebounceSec"]):
                        on_since = None
                        try:
                            sess = CallSession(cfg, rec_dir, work)
                            sess.observe_titles()
                            sess.rec.start()
                            sess.meta.update(layout=sess.rec.layout, mic=sess.rec.mic, loopback=sess.rec.loop_name)
                            name, src = sess.provisional_name()
                            sess.save()
                            txn("CALL_START", f"name='{name}' source={src} calendar="
                                              f"'{(sess.calendar or {}).get('subject', '')}'")
                            set_status("recording", name)
                            tray.set_tip(f"Teams Recorder - RECORDING: {name}")
                            warn = "" if sess.rec.layout == "stereo" else \
                                "  (only ONE side is being recorded - see transactions.log)"
                            tray.notify(f"Recording started: {name}{warn}", "warning" if warn else "info")
                        except Exception as e:
                            write_log(f"Could not start recording: {traceback.format_exc()}")
                            txn("RECORD_FAILED", str(e))
                            tray.notify(f"Could not start recording: {e}", "error")
                            if sess:
                                sess.sidecar.unlink(missing_ok=True)
                            sess = None
                            on_since = now + 60  # don't retry every poll
                else:
                    on_since = None
            else:
                sess.observe_titles()
                ended = False
                if active and not paused and sess.rec.alive():
                    off_since = None
                else:
                    off_since = off_since or now
                    if (not sess.rec.alive()) or paused or now - off_since >= float(cfg["StopDebounceSec"]):
                        ended = True
                if ended:
                    reason = "ffmpeg stopped" if not sess.rec.alive() else ("paused" if paused else "call ended")
                    sess.rec.stop()
                    end = datetime.now() if reason != "call ended" else datetime.fromtimestamp(off_since)
                    name, src = sess.provisional_name()
                    sess.meta.update(name=name, name_source=src, window_titles=sess.titles)
                    txn("CALL_END", f"reason={reason} name='{name}' source={src} titles={sess.titles}")
                    final = finalize_session(sess.meta, rec_dir, sess.sidecar, end)
                    tray.set_tip("Teams Call Recorder")
                    if final and sess.meta["duration_sec"] < int(cfg["MinCallSec"]):
                        txn("DISCARDED_SHORT", f"{final.name} ({sess.meta['duration_sec']} s)")
                        for p in (Path(sess.meta["audio"]), final, Path(sess.meta["audio"]).with_suffix(".ffmpeg.log")):
                            p.unlink(missing_ok=True)
                        set_status("idle", "Short call discarded")
                    elif final:
                        tray.notify(f"Recording saved: {Path(sess.meta['audio']).name}. Processing "
                                    + ("after the call." if active else "now."))
                        jobs.put(final)
                        set_status("idle", f"Queued: {name}")
                    sess = None
                    off_since = None
                    if not active:
                        CALL_ACTIVE.clear()
            tray.wait(poll)
    finally:
        if sess is not None:  # stopped mid-call: keep what we have
            sess.rec.stop()
            name, src = sess.provisional_name()
            sess.meta.update(name=name, name_source=src, window_titles=sess.titles)
            final = finalize_session(sess.meta, rec_dir, sess.sidecar, datetime.now())
            txn("CALL_END", f"reason=recorder stopped  saved={final}")
        jobs.put(None)
        txn("WATCH_STOP", "")
        set_status("stopped", "")
        tray.close()
    return 0


# ============================================================================ CLI helpers
def cmd_status(cfg: dict) -> int:
    print("Apps Windows tracks for microphone use (* = using it now):")
    for name, active in mic_users():
        print(f"  {'*' if active else ' '} {name}")
    print(f"\nTeams in a call: {teams_in_call(cfg)}   (patterns {cfg['TeamsMicKeyPatterns']})")
    print("\nTeams windows:")
    ignore = {t.lower() for t in cfg["IgnoreWindowTitles"]}
    for t in teams_window_titles(cfg):
        cand, w = title_candidate(t, ignore)
        print(f"  {t!r}  ->  name {cand!r} weight {w}")
    print(f"\nPaused: {PAUSE_FILE.exists()}")
    if STATUS_FILE.exists():
        print("\n" + STATUS_FILE.read_text(encoding="utf-8"))
    return 0


def cmd_list_devices(cfg: dict) -> int:
    print("DirectShow audio devices (for MicDevices, or LoopbackDevice when LoopbackMode = dshow):")
    for d in dshow_audio_devices(cfg["FfmpegPath"]):
        print("  ", d)
    try:
        import pyaudiowpatch as pa

        p = pa.PyAudio()
        print("\nWASAPI loopback devices (for LoopbackDevice when LoopbackMode = wasapi; \"\" = Windows default output):")
        for d in p.get_loopback_device_info_generator():
            print(f"   {d['name']}  ({int(d['defaultSampleRate'])} Hz, {d['maxInputChannels']} ch)")
        p.terminate()
    except ImportError:
        print("\nPyAudioWPatch is not installed (needed for LoopbackMode = wasapi).")
    return 0


def cmd_test_record(cfg: dict, seconds: int) -> int:
    rec_dir = expand(cfg["RecordingsFolder"])
    rec_dir.mkdir(parents=True, exist_ok=True)
    out = rec_dir / f"test-{datetime.now():%Y%m%d-%H%M%S}.{cfg['AudioExtension']}"
    r = Recorder(cfg, out)
    r.start()
    print(f"Recording {seconds} s: mic='{r.mic}' loopback='{r.loop_name}' layout={r.layout}")
    print("Talk, and play some audio (e.g. a YouTube video) so both channels get sound.")
    time.sleep(seconds)
    r.stop()
    ch, dur = audio_info(cfg["FfmpegPath"], out)
    print(f"Saved {out}  ({dur:.1f} s, {ch} channel(s); left = you, right = others)")
    return 0


def cmd_process(cfg: dict, args) -> int:
    tray = RecorderTray()
    try:
        if args.audio:
            audio = Path(args.audio).resolve()
            sidecar = audio.with_suffix(".json")
            if sidecar.exists():
                meta = read_json(sidecar)
            else:
                st = datetime.fromtimestamp(audio.stat().st_mtime)
                m = re.match(r"(\d{4}-\d{2}-\d{2}) (\d{2})(\d{2}) - (.+)$", audio.stem)
                if m:
                    st = datetime.fromisoformat(f"{m.group(1)}T{m.group(2)}:{m.group(3)}")
                _ch, dur = audio_info(cfg["FfmpegPath"], audio)
                meta = {"state": "recorded", "started": st.isoformat(timespec="seconds"), "duration_sec": int(dur),
                        "audio": str(audio), "name": m.group(4) if m else clean_name(audio.stem),
                        "name_source": "file", "layout": "", "calendar": None}
                write_json(sidecar, meta)
            apply_overrides(meta, args)
            write_json(sidecar, meta)
            r = process_recording(cfg, sidecar, tray, args.dry_run)
        else:
            path = Path(args.transcript).resolve()
            text, labels = read_transcript_file(path)
            st = datetime.fromisoformat(args.date) if args.date else datetime.fromtimestamp(path.stat().st_mtime)
            meta = {"started": st.isoformat(timespec="seconds"), "name": clean_name(args.name or path.stem),
                    "name_source": "file", "calendar": None, "audio": ""}
            if args.date and cfg["CalendarLookup"]:  # with a start time, the calendar gives name/invitees/project
                cal = find_calendar_meeting(st, cfg)
                if cal:
                    meta["calendar"] = cal
                    if not args.name:
                        meta["name"] = clean_name(cal["subject"])
            apply_overrides(meta, args)
            r = summarize_meeting(cfg, meta, text, labels, [], tray, args.dry_run)
        print(f"Done: {r['lines']} line(s), {r['added']} added to the Task Inbox, note '{r['note']}'. "
              f"See last-run.txt.")
        return 0
    finally:
        tray.close()


def apply_overrides(meta: dict, args) -> None:
    if args.name:
        meta["name"], meta["name_source"] = clean_name(args.name), "manual"
    if args.date:
        meta["started"] = datetime.fromisoformat(args.date).isoformat(timespec="seconds")
    cal = meta.get("calendar") or {}
    meta["project"] = (args.project.upper() if args.project else
                       project_from(cal.get("categories", ""), cal.get("subject", "") or meta.get("name", "")))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["watch", "status", "list-devices", "test-record", "process", "pause",
                                        "resume", "stop", "check-claude"])
    ap.add_argument("--config", default=str(HERE / "config.json"))
    ap.add_argument("--seconds", type=int, default=20)
    ap.add_argument("--audio", default="")
    ap.add_argument("--transcript", default="")
    ap.add_argument("--name", default="")
    ap.add_argument("--project", default="")
    ap.add_argument("--date", default="", help='meeting start, e.g. "2026-12-04 14:00"')
    ap.add_argument("--dry-run", action="store_true", help="do not write the note, the Task Inbox or a draft")
    args = ap.parse_args()

    if args.command == "pause":
        PAUSE_FILE.write_text("paused", encoding="utf-8")
        print("Recording paused. Calls are not recorded until you run: resume")
        return 0
    if args.command == "resume":
        PAUSE_FILE.unlink(missing_ok=True)
        print("Recording resumed.")
        return 0
    if args.command == "stop":
        STOP_FILE.write_text("stop", encoding="utf-8")
        print("The recorder will stop within a few seconds (a call in progress is saved and processed next start).")
        return 0

    cfg = load_config(Path(args.config))
    try:
        load_fast_tasks_module(cfg)
    except Exception as e:
        txn("ERROR", str(e))
        print(e)
        return 1
    txn("RUN_START", f"command={args.command} user={os.environ.get('USERNAME', '')}")
    try:
        if args.command == "watch":
            return watch(cfg)
        if args.command == "status":
            return cmd_status(cfg)
        if args.command == "list-devices":
            return cmd_list_devices(cfg)
        if args.command == "test-record":
            return cmd_test_record(cfg, args.seconds)
        if args.command == "check-claude":
            print("classified as:", FT.claude_state(cfg["ClaudeCommand"]))
            return 0
        if args.command == "process":
            if not (args.audio or args.transcript):
                ap.error("process needs --audio or --transcript")
            return cmd_process(cfg, args)
    except Exception as e:
        write_log(f"ERROR: {traceback.format_exc()}")
        txn("ERROR", f"{e}  (see recorder.log)")
        set_status("failed", str(e))
        print("FAILED:", e)
        FT.popup("Teams Recorder FAILED", f"{e}\n\nLogs:\n{TXN_FILE}\n{LOG_FILE}", 0x10, block=True)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
