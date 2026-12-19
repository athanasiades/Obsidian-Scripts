#!/usr/bin/env python3
"""
Outlook email -> Claude (CLI) -> Fast Task lines -> Obsidian "Task Inbox" capture field.

Run from the Outlook macro (passes --entry-id/--store-id), or by hand with an email
selected/open in Outlook:   py -3.14 outlook_to_fast_tasks.py [--dry-run]

Requires: pywin32 (Outlook COM), tzdata (optional), Claude Code CLI on PATH.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import traceback
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from string import Template

HERE = Path(__file__).resolve().parent
TXN_FILE = HERE / "transactions.log"
LOG_FILE = HERE / "fasttasks.log"
LAST_RUN = HERE / "last-run.txt"
RUN_ID = uuid.uuid4().hex[:8]
STATUS_FILE = HERE / "status.txt"  # heartbeat read by the Outlook macro
LOCK_FILE = HERE / "run.lock"  # serialises runs so two clicks never write the Inbox at once
TOKEN = ""  # set from --token; lets the macro recognise "its" run in status.txt
SHOW_POPUPS = True
CLAUDE_EXTRA_ARGS: list = []
FINAL_POPUP: tuple | None = None  # (title, text) shown after the run releases the lock

DEFAULTS = {
    "VaultPath": "",
    "TaskInboxName": "P0000000 - 1002 - Task Inbox.md",
    "InboxProperty": "taskCaptureInput",
    "MyAddresses": [],
    "MyNames": [],
    "ClaudeCommand": "claude",
    "ClaudeTimeoutSec": 300,
    "MaxConversationItems": 10,
    "FastTaskSkillPath": "",
    "EmailSubfolder": "",
    "UnfiledFolder": "_Unfiled Emails",
    "MarkMatchedTasksComplete": True,
    "TimeZoneId": "America/New_York",
    "HighPriorityAgeDays": 7,  # received emails older than this -> tasks get HighPriorityLevel
    "HighPriorityLevel": 2,  # 1 highest ... 5 lowest (2 = High)
    "CheckClaudeLogin": True,
    "LoginTimeoutSec": 300,
    "ShowPopups": True,  # message boxes for login needed / failures (tray balloons are often suppressed)
    # Extra flags for every `claude -p` call. --strict-mcp-config skips your MCP servers/plugins, which makes
    # calls much faster and avoids their sign-in noise. Set to [] if your CLI rejects it.
    "ClaudeExtraArgs": ["--strict-mcp-config"],
}


# ----------------------------------------------------------------------------- logging
def write_log(msg: str) -> None:
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(f"{datetime.now():%Y-%m-%dT%H:%M:%S}  {msg}\n")
    except OSError:
        pass


def txn(kind: str, detail: str = "") -> None:
    """Transaction log: one line per action, append-only."""
    d = re.sub(r"\r?\n", " | ", str(detail))
    try:
        with open(TXN_FILE, "a", encoding="utf-8") as f:
            f.write(f"{datetime.now():%Y-%m-%d %H:%M:%S}  [{RUN_ID}]  {kind:<18} {d}\n")
    except OSError:
        pass


# ----------------------------------------------------------------------------- tray notification
class Tray:
    """Windows notification-area balloon via pywin32; silently degrades to print()."""

    def __init__(self) -> None:
        self.hwnd = None
        try:
            import win32api, win32con, win32gui  # noqa: E401

            self.api, self.con, self.gui = win32api, win32con, win32gui
            wc = win32gui.WNDCLASS()
            hinst = wc.hInstance = win32api.GetModuleHandle(None)
            wc.lpszClassName = f"FastTasksTray{os.getpid()}"
            wc.lpfnWndProc = {win32con.WM_DESTROY: lambda *a: 0}
            cls = win32gui.RegisterClass(wc)
            self.hwnd = win32gui.CreateWindow(cls, "FastTasks", 0, 0, 0, 0, 0, 0, 0, hinst, None)
            self.hicon = win32gui.LoadIcon(0, win32con.IDI_INFORMATION)
            win32gui.Shell_NotifyIcon(
                win32gui.NIM_ADD,
                (self.hwnd, 0, win32gui.NIF_ICON | win32gui.NIF_TIP, 0, self.hicon, "Fast Tasks"),
            )
        except Exception as e:  # pragma: no cover
            write_log(f"Tray unavailable: {e!r}")
            self.hwnd = None

    def notify(self, title: str, text: str, level: str = "info") -> None:
        write_log(f"{title} - {text}")
        if not self.hwnd:
            print(f"{title}: {text}")
            return
        try:
            flags = {"info": 1, "warning": 2, "error": 3}.get(level, 1)
            self.gui.Shell_NotifyIcon(
                self.gui.NIM_MODIFY,
                (self.hwnd, 0, self.gui.NIF_INFO, 0, self.hicon, "", text[:250], 10, title[:60], flags),
            )
        except Exception as e:  # pragma: no cover
            write_log(f"Balloon failed: {e!r}")

    def wait(self, seconds: float) -> None:
        end = time.time() + seconds
        while time.time() < end:
            if self.hwnd:
                try:
                    self.gui.PumpWaitingMessages()
                except Exception:
                    pass
            time.sleep(0.1)

    def close(self) -> None:
        if self.hwnd:
            try:
                self.gui.Shell_NotifyIcon(self.gui.NIM_DELETE, (self.hwnd, 0))
                self.gui.DestroyWindow(self.hwnd)
            except Exception:
                pass


# ----------------------------------------------------------------------------- config
def load_config(path: Path) -> dict:
    cfg = dict(DEFAULTS)
    cfg.update(json.loads(path.read_text(encoding="utf-8-sig")))
    return cfg


def find_vault_root(start: Path) -> str:
    for d in [start, *start.parents]:
        if (d / ".obsidian").exists():
            return str(d)
    return ""


# ----------------------------------------------------------------------------- email model
@dataclass
class Msg:
    subject: str
    sender_name: str
    sender_email: str
    to: list = field(default_factory=list)  # [(name, email)]
    cc: list = field(default_factory=list)
    sent: datetime | None = None
    body: str = ""
    categories: str = ""
    entry_id: str = ""
    folder_path: str = ""
    com: object = None  # the Outlook item (for SaveAs)

    @property
    def sent_str(self) -> str:
        return self.sent.strftime("%Y-%m-%d %H:%M") if self.sent else ""


def format_msg(m: Msg, limit: int) -> str:
    body = m.body.replace("\r", "")
    body = re.sub(r"\n{3,}", "\n\n", body)
    if len(body) > limit:
        body = body[:limit] + "\n[...truncated...]"
    fmt = lambda lst: "; ".join(f"{n} <{e}>" for n, e in lst)  # noqa: E731
    return "\n".join(
        [
            f"Subject: {m.subject}",
            f"From: {m.sender_name} <{m.sender_email}>",
            f"To: {fmt(m.to)}",
            f"Cc: {fmt(m.cc)}",
            f"Sent: {m.sent_str}",
            "",
            body,
        ]
    )


# ----------------------------------------------------------------------------- Outlook (COM)
def _smtp_of(ae) -> str:
    if ae is None:
        return ""
    for fn in ("GetExchangeUser", "GetExchangeDistributionList"):
        try:
            u = getattr(ae, fn)()
            if u is not None and u.PrimarySmtpAddress:
                return str(u.PrimarySmtpAddress)
        except Exception:
            pass
    try:
        return str(ae.Address)
    except Exception:
        return ""


def _com_dt(d) -> datetime | None:
    try:
        return datetime(d.year, d.month, d.day, d.hour, d.minute)
    except Exception:
        return None


def to_msg(item) -> Msg:
    sender_email = ""
    try:
        if item.SenderEmailType == "SMTP":
            sender_email = str(item.SenderEmailAddress)
        else:
            sender_email = _smtp_of(item.Sender) or str(item.SenderEmailAddress)
    except Exception:
        pass
    to, cc = [], []
    try:
        for r in item.Recipients:
            entry = (str(r.Name), _smtp_of(r.AddressEntry))
            if r.Type == 2:
                cc.append(entry)
            elif r.Type == 1:
                to.append(entry)
    except Exception:
        pass
    try:
        folder_path = str(item.Parent.FolderPath)
    except Exception:
        folder_path = ""
    return Msg(
        subject=str(item.Subject or ""),
        sender_name=str(item.SenderName or ""),
        sender_email=sender_email,
        to=to,
        cc=cc,
        sent=_com_dt(item.SentOn),
        body=str(item.Body or ""),
        categories=str(item.Categories or ""),
        entry_id=str(item.EntryID),
        folder_path=folder_path,
        com=item,
    )


def get_selected_item(ns, ol, entry_id: str, store_id: str):
    if entry_id:
        return ns.GetItemFromID(entry_id, store_id) if store_id else ns.GetItemFromID(entry_id)
    win = ol.ActiveWindow()
    if win.Class == 34:  # olExplorer
        return win.Selection.Item(1)
    if win.Class == 35:  # olInspector
        return win.CurrentItem
    return None


def earlier_messages(ns, item, newest: Msg, maximum: int) -> list[Msg]:
    out: list[Msg] = []
    try:
        conv = item.GetConversation()
        if conv:
            tbl = conv.GetTable()
            while not tbl.EndOfTable:
                row = tbl.GetNextRow()
                try:
                    it = ns.GetItemFromID(row.Item("EntryID"))
                    if it.Class != 43 or str(it.EntryID) == newest.entry_id:
                        continue
                    mm = to_msg(it)
                except Exception:
                    continue
                if mm.sent and newest.sent and mm.sent >= newest.sent:
                    continue
                out.append(mm)
    except Exception as e:
        write_log(f"Conversation lookup failed: {e!r}")
    out.sort(key=lambda x: x.sent or datetime.min)
    return out[-maximum:] if maximum > 0 else []


def is_in_sent(ns, item, m: Msg) -> bool:
    try:
        if str(item.Parent.EntryID) == str(ns.GetDefaultFolder(5).EntryID):
            return True
    except Exception:
        pass
    return bool(re.search(r"(Sent Items|Sent Mail)$", m.folder_path))


# ----------------------------------------------------------------------------- project id / Fast Task lines
def get_project_id(categories: str) -> str:
    for c in re.split(r"[;,]", categories or ""):
        c = c.strip()
        if not c:
            continue
        word = c.split()[0]
        m = re.match(r"[PpCc]?\d{4,}", word)
        if m:
            return m.group(0).upper()
    return "?"


def split_line(s: str) -> list[str]:
    return [t.strip().replace("\0", "://") for t in s.replace("://", "\0").split("//")]


def set_line_project(line: str, proj: str) -> str:
    t = split_line(line)
    t[0] = proj
    out = re.sub(r" {2,}", " ", " // ".join(t))
    return re.sub(r"\s*//\s*$", "", out)


def test_fast_line(s: str) -> list[str]:
    t = split_line(s)
    while len(t) > 6 and t[-1] == "":
        t.pop()
    n = len(t)
    if not 6 <= n <= 9:
        return [f"{n} tokens (need 6-9)"]
    e: list[str] = []
    ids = [i.strip() for i in t[0].split(",") if i.strip()]
    if not ids:
        e.append("ProjectIDs empty")
    for i in ids:
        if i == "all":
            continue
        if re.fullmatch(r"#?[cC]\d+", i) and not re.fullmatch(r"#?[cC]\d{7}", i):
            e.append(f"case {i} must be C+7 digits")
        elif not re.search(r"\d", i):
            e.append(f"project '{i}' has no digits")
    if not (t[5].lower() == "x" or re.fullmatch(r"-?\d+", t[5])):
        e.append(f"DateOffset '{t[5]}'")
    if not t[4]:
        e.append("empty task")
    if n >= 7 and re.fullmatch(r"\d", t[6]) and not re.fullmatch(r"[0-5]", t[6]):
        e.append("Priority must be 0-5")
    if n == 9 and not re.fullmatch(r"[0-5]", t[6]):
        e.append("9 tokens need Priority in slot 7")
    return e


def ensure_priority(line: str, level: int = 2) -> tuple[str, bool]:
    """Make sure an open task line carries Priority <= level (1 is highest). 'x' (done) lines are left alone."""
    t = split_line(line)
    while len(t) > 6 and t[-1] == "":
        t.pop()
    if len(t) < 6 or t[5].lower() == "x":
        return line, False
    changed = False
    if len(t) == 6:
        t.append(str(level))
        changed = True
    elif re.fullmatch(r"\d", t[6]):  # slot 7 is the Priority
        if int(t[6]) == 0 or int(t[6]) > level:
            t[6] = str(level)
            changed = True
    else:  # slot 7 is an Outcome (or blank): insert the Priority before it
        t.insert(6, str(level))
        changed = True
    if len(t) > 9:
        return line, False
    return re.sub(r" {2,}", " ", " // ".join(t)), changed


# ----------------------------------------------------------------------------- vault
def save_email_to_vault(m: Msg, proj: str, vault: Path, subfolder: str, unfiled: str) -> str:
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
    if target is None:
        target = vault / unfiled
    if subfolder:
        target = target / subfolder
    target.mkdir(parents=True, exist_ok=True)

    sent = m.sent or datetime.now()
    subj = re.sub(r"\s+", " ", re.sub(r'[\\/:*?"<>|\[\]#^]', " ", m.subject)).strip()[:80].strip()
    pfx = "NoProject" if proj == "?" else proj
    name = f"{pfx} - {sent:%Y-%m-%d %H%M} - {subj}"
    if (target / f"{name}.md").exists():
        name += f" ({uuid.uuid4().hex[:4]})"
    base = target / name

    q = lambda v: '"' + str(v).replace("\\", "\\\\").replace('"', '\\"') + '"'  # noqa: E731
    md = "\n".join(
        [
            "---",
            f"subject: {q(m.subject)}",
            f"from: {q(m.sender_name)}",
            f"to: {q('; '.join(n for n, _ in m.to))}",
            f"cc: {q('; '.join(n for n, _ in m.cc))}",
            f"sent: {m.sent_str}",
            f"project: {proj}",
            "source: outlook",
            "---",
            "",
            f"# {m.subject}",
            "",
            m.body.replace("\r", ""),
        ]
    )
    Path(f"{base}.md").write_text(md, encoding="utf-8")
    txn("EMAIL_SAVED", f"note={base}.md")
    try:
        m.com.SaveAs(f"{base}.msg", 3)
        txn("EMAIL_SAVED", f"msg={base}.msg")
    except Exception as e:
        write_log(f"Could not save .msg: {e!r}")
        txn("MSG_SAVE_FAILED", repr(e))
    return name


def read_text_raw(path: Path) -> str:
    with open(path, "r", encoding="utf-8", newline="") as f:
        return f.read()


def get_open_tasks(path: Path, proj: str) -> list[tuple[int, str]]:
    if proj == "?":
        return []
    res = []
    for i, line in enumerate(read_text_raw(path).split("\n"), start=1):
        line = line.rstrip("\r")
        if re.match(r"^\s*[-*]\s\[ \]", line) and proj.lower() in line.lower():
            res.append((i, line.strip()))
    return res[:100]


def update_inbox(path: Path, prop: str, new_lines: list[str], complete_ids: list[int], done_stamp: str) -> int:
    text = read_text_raw(path)
    nl = "\r\n" if "\r\n" in text else "\n"

    # 1) tick matched tasks (ids are line numbers of the file as read)
    if complete_ids:
        arr = text.split("\n")
        for tid in complete_ids:
            i = tid - 1
            if 0 <= i < len(arr) and re.match(r"^\s*[-*]\s\[ \]", arr[i]):
                txn("TASK_TICKED", f"{path} line {tid}: {arr[i].strip()}")
                cr = arr[i].endswith("\r")
                l = re.sub(r"^(\s*[-*]\s)\[ \]", r"\1[x]", arr[i].rstrip("\r"), count=1)
                arr[i] = l + " " + done_stamp + ("\r" if cr else "")
            else:
                txn("TICK_SKIPPED", f"line {tid} is not an open task any more")
        text = "\n".join(arr)

    # 2) append to the capture property in the YAML frontmatter
    m = re.match(r"\A---\r?\n(.*?)^---[ \t]*(?:\r?\n|\Z)", text, re.S | re.M)
    fm = re.split(r"\r?\n", m.group(1).rstrip("\r\n")) if (m and m.group(1).strip("\r\n")) else []
    key = re.compile(r"^" + re.escape(prop) + r"\s*:")
    idx = next((i for i, l in enumerate(fm) if key.match(l)), -1)

    existing: list[str] = []
    end = idx
    if idx >= 0:
        first = key.sub("", fm[idx], count=1).strip()
        if re.fullmatch(r"[|>][+-]?\d*", first):
            j, blk = idx + 1, []
            while j < len(fm) and (re.match(r"[ \t]", fm[j]) or fm[j].strip() == ""):
                blk.append(fm[j])
                j += 1
            end = j - 1
            ind = min((len(l) - len(l.lstrip()) for l in blk if l.strip()), default=0)
            existing = [l[ind:] if len(l) >= ind else "" for l in blk]
        elif first.startswith('"'):
            v = first[1:]
            v = v[:-1] if v.endswith('"') else v
            existing = v.replace("\\n", "\n").replace('\\"', '"').replace("\\\\", "\\").split("\n")
        elif first.startswith("'"):
            v = first[1:]
            v = v[:-1] if v.endswith("'") else v
            existing = v.replace("''", "'").split("\n")
        elif first:
            existing = [first]
    existing = [l for l in existing if l.strip()]

    added = 0
    for l in new_lines:
        if l not in existing:
            existing.append(l)
            added += 1
            txn("LINE_ADDED", l)
        else:
            txn("LINE_SKIPPED_DUP", l)

    block = [f"{prop}: |-"] + ["  " + l for l in existing]
    if m:
        if idx >= 0:
            fm[idx : end + 1] = block
        else:
            fm.extend(block)
        text = text[: m.start(1)] + nl.join(fm) + nl + text[m.end(1) :]
    else:
        text = "---" + nl + nl.join(block) + nl + "---" + nl + text

    bak_dir = HERE / "backup"
    bak_dir.mkdir(exist_ok=True)
    bak = bak_dir / f"TaskInbox-{datetime.now():%Y%m%d-%H%M%S}.md"
    shutil.copy2(path, bak)
    txn("INBOX_BACKUP", str(bak))
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(text)
    txn("INBOX_WRITE", f"{path}  property={prop}  lines_added={added}  tasks_ticked={len(complete_ids)}")
    return added


# ----------------------------------------------------------------------------- Claude
def _run_claude(prompt: str, cmd: str, timeout: int) -> tuple[int, str, str]:
    exe = shutil.which(cmd) or cmd
    p = subprocess.run(
        [exe, "-p", "--output-format", "text", *CLAUDE_EXTRA_ARGS],
        input=prompt.encode("utf-8"),
        capture_output=True,
        timeout=timeout,
        cwd=tempfile.gettempdir(),
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    return p.returncode, p.stdout.decode("utf-8", "replace"), p.stderr.decode("utf-8", "replace")


def invoke_claude(prompt: str, cmd: str, timeout: int) -> str:
    """One fresh, stateless Claude call per email (no shared context between emails)."""
    rc, out, err = _run_claude(prompt, cmd, timeout)
    if rc != 0 or not out.strip():
        raise RuntimeError(f"Claude CLI failed (exit {rc}): {err[:500]} {out[:300]}")
    return out


# ----------------------------------------------------------------------------- prompt text
FALLBACK_SPEC = """\
Fast Task line format (tokens separated by " // "):
ProjectIDs // Requester // Responsible // Deliverable // Task // DateOffset [// Priority] [// Outcome [// Reference]]
- The first six tokens are always present; empty fields keep their "//". Valid lengths: 6, 7 (Priority OR Outcome), 8 (Outcome+Reference, or Priority+Outcome), 9 (Priority+Outcome+Reference). A bare single digit in slot 7 is always read as Priority.
- Requester/Responsible: blank means Nick (never write #Nick). Everyone else is a tag #First-Last; several people are space-separated.
- Deliverable: short grouping label (Submittals, Procurement, Schedule, Control Narrative, Billing, Startup, Punch List, FAT, SAT, RFI, Resourcing, Drawings, Meetings, Admin).
- Task: one action starting with a verb; the log reads "Nick asked Craig Patton to <task> by <date>". No "//" inside. PO/SO numbers bare (PO1234567).
- DateOffset: whole calendar days from today (today=0, past due negative); "x" = already done today. Convert dates/words yourself (tomorrow=1, end of week = that Friday, ASAP=0).
- Priority 0-5 only when signalled (1 safety/stop-work/escalation, 2 urgent/critical, 4 low). Otherwise omit.
- Outcome: with x, the result reported. "#Follow-up [N]" with x records the done item and spawns a follow-up due in N days.
- Reference: a link/note name, needs the Outcome slot (blank is fine).
- A task is an action a specific person must take or Nick must track: requests, commitments, deadlines, approvals, items to chase, items reported done (as x). Skip pleasantries, signatures, background.
Example lines:
P2502429 // // #Miles-Lynch // Schedule // update the HMI screen milestones in Wrike // 2
P2501923 // // // Submittals // resubmit the O&M manual to the engineer // x // Sent 11/5 #Follow-up 3
"""

KNOWN_TAGS = (
    "Known tags: #Craig-Patton, #Alan-Newsom, #Cooper-Foster, #David-Castona (Dave), #Keith-Louie, "
    "#Antonio-Davis, #Deonte-Dawson, #Dillon-Hoehn, #Jimmy-Hidalgo, #Kyle-Krause, #Hechun-Zhang, "
    "#Rita-Neely, #Carter-Farley, #John-Infanger, #Justin-McNair, #David-Kock, #Scot-Edwards, #Len-Ponn, "
    "#Ian-Maddox, #Adrian-Knight, #Shana-Norton, #Neil-Pansey (Nick's boss), #Dan-Gregorio, #Miles-Lynch, "
    "#Sterling-Patterson. For anyone else build #First-Last from the name and list it under \"check\"."
)

RULES_SENT = """\
The latest email was SENT BY NICK (it is in his Sent Items).
- Requester: Nick -> leave Requester BLANK.
- Responsible: the To recipients, as #First-Last tags. Cc recipients are not responsible unless the text assigns them something.
- If a recipient is Nick himself (a note to self), the task is Nick's own: leave Responsible BLANK and do not add #Follow-up.
- If a task is directed to someone other than Nick, add "#Follow-up" to that line's Outcome slot (e.g. "... // 3 // #Follow-up"; if a Priority is warranted put it in slot 7 and #Follow-up in slot 8).
- DateOffset: work out the completion/due date from the email. If it cannot be determined, use 0.
- Do not use OPEN TASKS in this mode.
"""

RULES_RECV_ME = """\
The latest email is in a RECEIVED folder but was SENT BY NICK. Decide per task:
A) Nick is asking someone to do something -> Requester BLANK (Nick), Responsible = the To recipients (tags). DateOffset from the text; if none, 7 and flag it in "check".
B) Nick is responding with a DELIVERABLE -> compare with OPEN TASKS below.
   B1) It matches an existing open task -> write ONE line that completes it: DateOffset = x, Outcome = a concise statement of what was delivered, Reference = {{EMAIL_LINK}} (write that placeholder exactly; the script saves the email in the project folder and replaces it with a link). Reuse the Requester/Responsible/Deliverable of the existing task when they can be read from its text; otherwise Requester = the recipient (tag) and Responsible BLANK. Put the matched task's id in matched_task_ids.
   B2) No open task matches -> a NEW task with Requester BLANK (Nick) and Responsible = the To recipients (tags). DateOffset from the text; if none, 7 and flag it in "check".
Match on meaning (same deliverable/document/question), not on identical wording. If unsure, treat as B2 and flag it in "check".
"""

RULES_RECV_OTHER = """\
The latest email was SENT BY SOMEONE ELSE to Nick (or Nick is cc'd).
- Requester = the sender (tag). Responsible = BLANK (Nick).
- DateOffset from the text; if none, 7 and flag it in "check".
- Only include tasks that Nick must do or track.
"""

PROMPT = Template(
    """\
You are extracting tasks from ONE email for Nick (Senior PM, Automation & Intelligence, Inframark). Follow the Fast Task formatting spec below exactly.

=== FAST TASK SPEC (skill) ===
$spec
=== END SPEC === (Ignore any "Output" section of the spec; your reply format is defined at the end of this message.)

=== CONTEXT ===
Today (America/New_York): $today. Every DateOffset is whole days from today.
Project ID for EVERY line, fixed from the Outlook category "$cats": $proj   (write it exactly in slot 1; "?" means unknown, keep the "?")
Nick = the person whose mailbox this is. Nick's addresses/names: $me
MODE: $mode
$known_tags

=== MODE RULES ===
$rules

=== GENERAL RULES ===
- Extract tasks ONLY from the new content of the LATEST email. The quoted chain below it and the earlier messages are context: they show who owns what and whether an ask was already closed.
- Every person name becomes a tag #First-Last (Outlook shows "Last, First": flip it). Nick's own Requester/Responsible stay blank, never #Nick.
- One action per line; merge repeats; split two actions in one sentence. Skip pleasantries, signatures, boilerplate.
- Never put "//" inside a field.

=== LATEST EMAIL (extract from this) ===
$latest

=== EARLIER MESSAGES IN THE CONVERSATION (oldest first, context only) ===
$earlier

=== OPEN TASKS FOR PROJECT $proj (id = line number) ===
$open_tasks

=== REPLY FORMAT ===
Reply with ONE JSON object and nothing else (no code fences, no commentary):
{"lines": ["<fast task line>", ...], "matched_task_ids": [<ids of OPEN TASKS completed by this email>], "check": ["<short assumption or doubt>", ...]}
Use an empty "lines" array if the email contains no task.
"""
)


def now_in_tz(tz_id: str) -> datetime:
    try:
        from zoneinfo import ZoneInfo

        return datetime.now(ZoneInfo(tz_id))
    except Exception:
        return datetime.now().astimezone()


# ----------------------------------------------------------------------------- main flow
def build_prompt(cfg: dict, m: Msg, mode: str, proj: str, earlier: list[Msg], open_tasks: list, now: datetime) -> str:
    spec = FALLBACK_SPEC
    sp = cfg["FastTaskSkillPath"]
    if sp and Path(sp).exists():
        spec = re.sub(r"\A---.*?---\s*", "", Path(sp).read_text(encoding="utf-8"), count=1, flags=re.S)
    rules = {"SENT": RULES_SENT, "RECEIVED_FROM_ME": RULES_RECV_ME}.get(mode, RULES_RECV_OTHER)
    if mode == "RECEIVED_FROM_ME":
        open_txt = "\n".join(f"[id {i}] {t}" for i, t in open_tasks) or "(no open tasks found for this project)"
    else:
        open_txt = "(not used in this mode)"
    earlier_txt = (
        "\n\n-----\n\n".join(format_msg(e, 5000) for e in earlier)
        if earlier
        else "(none found; the latest email body may still quote earlier messages)"
    )
    return PROMPT.substitute(
        spec=spec,
        today=now.strftime("%Y-%m-%d (%A)"),
        cats=m.categories,
        proj=proj,
        me=", ".join(list(cfg["MyAddresses"]) + list(cfg["MyNames"])),
        mode=mode,
        known_tags=KNOWN_TAGS,
        rules=rules,
        latest=format_msg(m, 25000),
        earlier=earlier_txt,
        open_tasks=open_txt,
    )


def parse_reply(raw: str) -> dict:
    s, e = raw.find("{"), raw.rfind("}")
    if s < 0 or e <= s:
        raise ValueError("Claude did not return JSON (see fasttasks.log).")
    return json.loads(raw[s : e + 1])


def process_result(
    res: dict, m: Msg, proj: str, open_tasks: list, cfg: dict, vault: Path, dry_run: bool, boost: bool = False
) -> tuple[list[str], list[int], list[str]]:
    lines = [str(x).strip() for x in (res.get("lines") or []) if str(x).strip()]
    valid_ids = {i for i, _ in open_tasks}
    matched = []
    for x in res.get("matched_task_ids") or []:
        try:
            if int(x) in valid_ids:
                matched.append(int(x))
        except (TypeError, ValueError):
            pass
    checks = [str(c) for c in (res.get("check") or []) if c]
    for c in checks:
        txn("CLAUDE_CHECK", c)
    if not lines:
        return [], matched, checks

    link_note = None
    if any("{{EMAIL_LINK}}" in l for l in lines) and not dry_run:
        link_note = save_email_to_vault(m, proj, vault, cfg["EmailSubfolder"], cfg["UnfiledFolder"])

    final = []
    for l in lines:
        l = set_line_project(l, proj)
        if "{{EMAIL_LINK}}" in l:
            if link_note:
                l = l.replace("{{EMAIL_LINK}}", f"[[{link_note}]]")
            elif dry_run:
                l = l.replace("{{EMAIL_LINK}}", "[[<saved-email-note>]]")
            else:
                l = re.sub(r"\s*//\s*\{\{EMAIL_LINK\}\}", "", l)
        if boost:
            l2, changed = ensure_priority(l, int(cfg["HighPriorityLevel"]))
            if changed:
                txn("PRIORITY_RAISED", f"{l}  ->  {l2}")
                l = l2
        errs = test_fast_line(l)
        if errs and proj != "?":
            checks.append(f"Line failed validation ({'; '.join(errs)}): {l}")
        txn("LINE_GENERATED", (f"INVALID({'; '.join(errs)})  " if errs else "") + l)
        final.append(l)
    if proj == "?":
        checks.append(
            'No project ID in the Outlook category; slot 1 is "?" so processTasks will bounce the lines '
            "back for you to fix."
        )
    return final, matched, checks


# ----------------------------------------------------------------------------- status / lock / Claude login
def set_status(state: str, message: str = "") -> None:
    """Heartbeat file the Outlook macro (and you) can read to see that the script is alive."""
    msg = re.sub(r"\s+", " ", str(message))[:300]
    try:
        STATUS_FILE.write_text(
            f"token={TOKEN}\nstate={state}\npid={os.getpid()}\n"
            f"updated={datetime.now():%Y-%m-%d %H:%M:%S}\nmessage={msg}\n",
            encoding="utf-8",
        )
    except OSError:
        pass


def pid_alive(pid: int) -> bool:
    try:
        import ctypes

        k = ctypes.windll.kernel32
        h = k.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return False
        code = ctypes.c_ulong()
        k.GetExitCodeProcess(h, ctypes.byref(code))
        k.CloseHandle(h)
        return code.value == 259  # STILL_ACTIVE
    except Exception:
        return True


def acquire_lock(tray: Tray, timeout_s: int = 3 * 3600) -> None:
    """Only one run at a time; a second click simply queues behind the first."""
    start, announced = time.time(), False
    while True:
        try:
            fd = os.open(LOCK_FILE, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(fd, str(os.getpid()).encode())
            os.close(fd)
            return
        except FileExistsError:
            try:
                age = time.time() - LOCK_FILE.stat().st_mtime
                pid = int(LOCK_FILE.read_text().strip() or 0)
            except Exception:
                age, pid = 0.0, 0
            if (pid and not pid_alive(pid)) or (not pid and age > 60) or age > 4 * 3600:
                try:
                    LOCK_FILE.unlink()
                except OSError:
                    pass
                continue
            if not announced:
                announced = True
                set_status("queued", "Waiting for the previous run to finish")
                txn("QUEUED", f"waiting for run holding the lock (pid {pid})")
                tray.notify("Fast Tasks", "Another run is in progress; yours is queued and will start next.")
            if time.time() - start > timeout_s:
                raise RuntimeError("Timed out waiting for the previous run to finish.")
            tray.wait(3)


def release_lock() -> None:
    try:
        if LOCK_FILE.read_text().strip() == str(os.getpid()):
            LOCK_FILE.unlink()
    except OSError:
        pass


def popup(title: str, text: str, icon: int = 0x40, block: bool = False) -> None:
    """Message box that cannot be missed (tray balloons are often hidden by Windows Focus Assist)."""
    if not SHOW_POPUPS:
        return

    def _show() -> None:
        try:
            import ctypes

            ctypes.windll.user32.MessageBoxW(0, text, title, icon | 0x40000 | 0x10000)  # topmost + foreground
        except Exception:
            pass

    if block:
        _show()
    else:
        threading.Thread(target=_show, daemon=True).start()


def apply_runtime_cfg(cfg: dict) -> None:
    global SHOW_POPUPS, CLAUDE_EXTRA_ARGS
    SHOW_POPUPS = bool(cfg.get("ShowPopups", True))
    CLAUDE_EXTRA_ARGS = [str(a) for a in (cfg.get("ClaudeExtraArgs") or [])]


# Only the CLI's real "you must log in" messages count; generic words like "authenticate" in plugin/MCP
# warnings must NOT be mistaken for a missing login.
LOGIN_RE = re.compile(
    r"(?i)(not logged in|please run /login|run /login|invalid api key|please log ?in|"
    r"authentication (failed|error|required)|oauth token (has )?expired|\b401\b)"
)


def claude_state(cmd: str, timeout: int = 90) -> str:
    """'ok' if Claude answers, 'login' if it needs logging in; raises for any other problem."""
    if not shutil.which(cmd) and not Path(cmd).exists():
        raise RuntimeError(f"Claude CLI '{cmd}' not found. Install Claude Code or set ClaudeCommand in config.json.")
    t0 = time.time()
    try:
        rc, out, err = _run_claude("Reply with exactly: OK", cmd, timeout)
    except subprocess.TimeoutExpired:
        txn("CLAUDE_CHECK", f"TIMEOUT after {timeout}s")
        raise RuntimeError(f"Claude did not answer the check within {timeout}s. Run:  py -3.14 outlook_to_fast_tasks.py --check-claude")
    txn("CLAUDE_CHECK", f"rc={rc} seconds={time.time() - t0:.1f} stdout={out.strip()[:200]!r} stderr={err.strip()[:300]!r}")
    if rc == 0 and out.strip() and not (len(out) < 300 and LOGIN_RE.search(out)):
        return "ok"
    if LOGIN_RE.search(out) or LOGIN_RE.search(err):
        return "login"
    raise RuntimeError(f"Claude CLI check failed (exit {rc}): {(err or out).strip()[:300]}")


def ensure_claude_login(cfg: dict, tray: Tray) -> None:
    cmd = cfg["ClaudeCommand"]
    set_status("checking_claude", "Checking that Claude is logged in")
    if claude_state(cmd) == "ok":
        txn("CLAUDE_LOGIN_OK", "Claude answered the check")
        return

    timeout = int(cfg["LoginTimeoutSec"])
    txn("CLAUDE_NOT_LOGGED_IN", "opening a login window")
    set_status("waiting_login", "Claude is not logged in - complete the login in the window that opened")
    tray.notify("Fast Tasks", "Claude is not logged in. A login window opened: log in there; the run continues "
                              "automatically.", "warning")
    popup("Fast Tasks - Claude login needed",
          "Claude Code is not logged in (see transactions.log, line CLAUDE_CHECK).\n\n"
          "A Claude window has opened. Log in / approve there; this run continues automatically "
          f"(waits up to {timeout} s).", 0x30)
    exe = shutil.which(cmd) or cmd
    proc = subprocess.Popen([exe], creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0), cwd=str(Path.home()))
    try:
        deadline = time.time() + timeout
        while time.time() < deadline:
            tray.wait(10)
            if claude_state(cmd) == "ok":
                txn("CLAUDE_LOGIN_OK", "login completed")
                tray.notify("Fast Tasks", "Claude login confirmed. Continuing...")
                return
        raise RuntimeError(f"Claude login was not completed within {timeout}s.")
    finally:
        if proc.poll() is None:
            proc.terminate()  # close the login window; credentials are already saved


# ----------------------------------------------------------------------------- one email
def process_one(item, ns, cfg: dict, inbox: Path, vault: Path, dry_run: bool, tag: str) -> dict:
    """Full, isolated pipeline for ONE email: its own conversation, its own Claude call."""
    m = to_msg(item)
    my_addr = {a.lower() for a in cfg["MyAddresses"]}
    my_names = {n.lower() for n in cfg["MyNames"]}
    from_me = m.sender_email.lower() in my_addr or m.sender_name.lower() in my_names
    in_sent = is_in_sent(ns, item, m)
    mode = "SENT" if in_sent else ("RECEIVED_FROM_ME" if from_me else "RECEIVED_FROM_OTHER")
    proj = get_project_id(m.categories)
    age_days = (datetime.now() - m.sent).total_seconds() / 86400 if m.sent else None
    boost = mode == "RECEIVED_FROM_OTHER" and age_days is not None and age_days > float(cfg["HighPriorityAgeDays"])

    txn("EMAIL", f"{tag} subject='{m.subject}'  from={m.sender_email}  sent={m.sent_str}  "
                 f"folder={m.folder_path}  categories='{m.categories}'")
    txn("CLASSIFIED", f"mode={mode}  project={proj}  from_me={from_me}  in_sent_folder={in_sent}  "
                      f"age_days={'' if age_days is None else f'{age_days:.1f}'}  priority_boost={boost}")

    # Open tasks are re-read from the Inbox for every email, so earlier emails in the batch are already reflected.
    open_tasks = get_open_tasks(inbox, proj) if mode == "RECEIVED_FROM_ME" else []
    earlier = earlier_messages(ns, item, m, int(cfg["MaxConversationItems"]))
    prompt = build_prompt(cfg, m, mode, proj, earlier, open_tasks, now_in_tz(cfg["TimeZoneId"]))

    write_log(f"{tag} Mode={mode} Project={proj} Subject={m.subject}")
    txn("CLAUDE_CALL", f"prompt_chars={len(prompt)}  earlier_msgs={len(earlier)}  open_tasks_sent={len(open_tasks)}")
    t0 = time.time()
    raw = invoke_claude(prompt, cfg["ClaudeCommand"], int(cfg["ClaudeTimeoutSec"]))
    write_log(f"Claude raw: {raw}")
    txn("CLAUDE_REPLY", f"seconds={time.time() - t0:.1f}  chars={len(raw)}")

    final, matched, checks = process_result(parse_reply(raw), m, proj, open_tasks, cfg, vault, dry_run, boost)
    result = {"subject": m.subject, "status": "NO_TASKS", "added": 0, "ticked": 0, "checks": len(checks), "lines": len(final)}
    if not final:
        return result
    if boost:
        checks.append(f"Email is {age_days:.0f} days old: open tasks raised to priority {cfg['HighPriorityLevel']}.")

    report = [f"=== {tag}  {m.subject}", f"Mode: {mode}  Project: {proj}", "", "LINES:", *final, "",
              f"MATCHED EXISTING TASK IDS: {', '.join(map(str, matched))}", "", "CHECK:", *[f"- {c}" for c in checks], ""]
    with open(LAST_RUN, "a", encoding="utf-8") as f:
        f.write("\r\n".join(report) + "\r\n")
    result["checks"] = len(checks)

    if dry_run:
        txn("DRYRUN_NO_WRITE", f"{len(final)} line(s) generated, vault untouched")
        print("\n".join(report))
        result["status"] = "DRYRUN"
    else:
        ids = matched if cfg["MarkMatchedTasksComplete"] else []
        stamp = "✅ " + now_in_tz(cfg["TimeZoneId"]).strftime("%Y-%m-%d")
        result["added"] = update_inbox(inbox, cfg["InboxProperty"], final, ids, stamp)
        result["ticked"] = len(ids)
        result["status"] = "OK"
    return result


# ----------------------------------------------------------------------------- batch run
def collect_items(ns, ol, args) -> list:
    """Mail items to process: from the macro's batch file, one --entry-id, or the current Outlook selection."""
    items = []

    def add(it):
        try:
            if it is not None and it.Class == 43:
                items.append(it)
        except Exception as e:
            write_log(f"Skipped an item: {e!r}")

    if args.batch_file:
        bf = Path(args.batch_file)
        for line in bf.read_text(encoding="utf-8-sig").splitlines():
            if "|" not in line:
                continue
            eid, sid = line.strip().split("|", 1)
            try:
                add(ns.GetItemFromID(eid, sid) if sid else ns.GetItemFromID(eid))
            except Exception as e:
                txn("ITEM_UNREADABLE", repr(e))
        try:
            bf.unlink()
        except OSError:
            pass
    elif args.entry_id:
        add(ns.GetItemFromID(args.entry_id, args.store_id) if args.store_id else ns.GetItemFromID(args.entry_id))
    else:
        win = ol.ActiveWindow()
        if win.Class == 34:
            sel = win.Selection
            for i in range(1, sel.Count + 1):
                add(sel.Item(i))
        elif win.Class == 35:
            add(win.CurrentItem)

    seen, unique = set(), []
    for it in items:  # de-duplicate, then oldest first so tasks land in the Inbox chronologically
        eid = str(it.EntryID)
        if eid not in seen:
            seen.add(eid)
            unique.append(it)
    unique.sort(key=lambda it: _com_dt(it.SentOn) or datetime.min)
    return unique


def run(args, tray: Tray) -> str:
    txn("RUN_START", f"user={os.environ.get('USERNAME', '')}  host={os.environ.get('COMPUTERNAME', '')}  "
                     f"dryrun={args.dry_run}  batch_file={args.batch_file}  entryid={args.entry_id}")
    cfg = load_config(Path(args.config))
    apply_runtime_cfg(cfg)
    vault_s = cfg["VaultPath"]
    if not vault_s or "Path\\To" in vault_s:
        vault_s = find_vault_root(HERE)
    if not vault_s or not Path(vault_s).is_dir():
        raise RuntimeError("Vault not found (no .obsidian folder above the script, and VaultPath in config.json is empty or wrong).")
    vault = Path(vault_s)
    inbox = next(vault.rglob(cfg["TaskInboxName"]), None)
    if inbox is None:
        raise RuntimeError(f"Task Inbox '{cfg['TaskInboxName']}' not found under the vault.")

    try:
        import win32com.client  # noqa: E402  (Windows only)
    except ImportError:
        raise RuntimeError("pywin32 is not installed. Run: py -3.14 -m pip install -r requirements.txt")

    ol = win32com.client.Dispatch("Outlook.Application")
    ns = ol.GetNamespace("MAPI")
    items = collect_items(ns, ol, args)
    if not items:
        raise RuntimeError("No email selected.")
    total = len(items)
    txn("BATCH", f"{total} email(s) to process")

    acquire_lock(tray)
    try:
        if cfg["CheckClaudeLogin"]:
            ensure_claude_login(cfg, tray)

        with open(LAST_RUN, "w", encoding="utf-8") as f:
            f.write(f"Run {RUN_ID}  {datetime.now():%Y-%m-%d %H:%M:%S}  {total} email(s)\r\n\r\n")

        results, failed = [], 0
        for n, item in enumerate(items, start=1):
            tag = f"[{n}/{total}]"
            try:
                subj = str(item.Subject)
            except Exception:
                subj = "?"
            set_status("running", f"{tag} {subj}")
            tray.notify("Fast Tasks", f"Processing {tag}: {subj}")
            txn("EMAIL_START", f"{tag} {subj}")
            try:
                r = process_one(item, ns, cfg, inbox, vault, args.dry_run, tag)
                txn("EMAIL_END", f"{tag} status={r['status']} lines={r['lines']} added={r['added']} ticked={r['ticked']}")
                results.append(r)
            except Exception as e:  # one bad email never stops the rest of the batch
                failed += 1
                write_log(f"ERROR {tag}: {traceback.format_exc()}")
                txn("EMAIL_END", f"{tag} status=FAILED  {e}")
                results.append({"subject": subj, "status": "FAILED", "added": 0, "ticked": 0, "checks": 0, "lines": 0})
                with open(LAST_RUN, "a", encoding="utf-8") as f:
                    f.write(f"=== {tag}  {subj}\r\nFAILED: {e}\r\n\r\n")

        added = sum(r["added"] for r in results)
        ticked = sum(r["ticked"] for r in results)
        checks = sum(r["checks"] for r in results)
        none = sum(1 for r in results if r["status"] == "NO_TASKS")
        if total == 1 and not failed:
            r = results[0]
            if r["status"] == "NO_TASKS":
                summary = "No tasks found in that email."
            elif args.dry_run:
                summary = f"Dry run: {r['lines']} line(s) generated - see last-run.txt."
            else:
                summary = f"{added} task line(s) added to the Task Inbox for review."
                if ticked:
                    summary += f" {ticked} existing task(s) ticked complete."
                if checks:
                    summary += f" {checks} item(s) to check - see last-run.txt."
        else:
            summary = (f"{total} email(s): {total - failed - none} with tasks ({added} line(s) added, {ticked} ticked), "
                       f"{none} without tasks, {failed} failed. See transactions.log.")
        set_status("done", summary)
        if failed:
            global FINAL_POPUP
            FINAL_POPUP = ("Fast Tasks - some emails failed", f"{summary}\n\nDetails: {TXN_FILE}")
        tray.notify("Fast Tasks" + (" (dry run)" if args.dry_run else ""), summary, "warning" if failed else "info")
        return "FAILED" if failed == total else "OK"
    finally:
        release_lock()


def main() -> int:
    global TOKEN
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--entry-id", default="", help="single email (Outlook EntryID)")
    ap.add_argument("--store-id", default="")
    ap.add_argument("--batch-file", default="", help="text file, one 'EntryID|StoreID' per line (written by the macro)")
    ap.add_argument("--token", default="", help="run token echoed to status.txt (used by the macro)")
    ap.add_argument("--config", default=str(HERE / "config.json"))
    ap.add_argument("--dry-run", action="store_true", help="generate lines but do not touch the vault")
    ap.add_argument("--check-claude", action="store_true", help="diagnose the Claude CLI call and exit")
    args = ap.parse_args()
    if args.check_claude:
        cfg = load_config(Path(args.config))
        apply_runtime_cfg(cfg)
        cmd = cfg["ClaudeCommand"]
        print("Command:", cmd, "->", shutil.which(cmd))
        print("Extra args:", CLAUDE_EXTRA_ARGS)
        t0 = time.time()
        try:
            rc, out, err = _run_claude("Reply with exactly: OK", cmd, 120)
        except Exception as e:
            print("FAILED to run:", repr(e))
            return 1
        print(f"exit code: {rc}   ({time.time() - t0:.1f}s)\n--- stdout ---\n{out}\n--- stderr ---\n{err}")
        try:
            print("classified as:", claude_state(cmd))
        except Exception as e:
            print("classification error:", e)
        return 0
    TOKEN = args.token
    set_status("starting", "Script started")

    tray = Tray()
    status = "OK"
    fail_msg = ""
    try:
        status = run(args, tray)
    except Exception as e:
        status = "FAILED"
        fail_msg = str(e)
        write_log(f"ERROR: {traceback.format_exc()}")
        txn("ERROR", f"{e}  (see fasttasks.log for traceback)")
        set_status("failed", str(e))
        tray.notify("Fast Tasks FAILED", str(e), "error")
    finally:
        txn("RUN_END", f"status={status}")
        tray.wait(8)
        tray.close()
    if fail_msg:
        popup("Fast Tasks FAILED", f"{fail_msg}\n\nLogs:\n{TXN_FILE}\n{LOG_FILE}", 0x10, block=True)
    elif FINAL_POPUP:
        popup(FINAL_POPUP[0], FINAL_POPUP[1], 0x30, block=True)
    return 0 if status != "FAILED" else 1


if __name__ == "__main__":
    sys.exit(main())
