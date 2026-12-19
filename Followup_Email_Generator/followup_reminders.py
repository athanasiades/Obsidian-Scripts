#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""
followup_reminders.py
=====================

Automates follow-up e-mail reminders from an Obsidian task-inbox markdown file,
using Microsoft Outlook on Windows.

WHAT IT DOES
------------
1. Reads the markdown file and finds every *incomplete* task line ("- [ ] ...")
   whose `task::` property contains the tag "#Follow-up".
2. Keeps only the tasks whose due date (the 📅 date) falls inside a window
   around today  ->  [ today - DAYS_BACK , today + DAYS_FORWARD ].
3. For each remaining task it builds an Outlook e-mail:

   A) If there is NO `Reference::` property, or it does not point to a .msg file:
        - To .......: e-mail(s) of the person(s) in `responsible::`
                      * "#Nick"        -> a Windows toast notification (not an e-mail)
                      * "#First-Last"  -> looked up in the Global Address List (GAL),
                                          falling back to senders of received e-mail
                      * not found      -> that tag is skipped
        - Subject ..: "[<ProjectID>] - Update request for <deliverable>"
        - Body .....: greeting + "check on the status of ..." + sign-off
        - Category .: the Outlook category whose first word == <ProjectID>

   B) If `Reference::` points to a .msg file:
        - Opens that message and creates a Reply.
        - Prepends a greeting + "wanted to follow up ..." + sign-off to the body.
        - Category:
            * none present        -> add the matching <ProjectID> category
            * more than one       -> clear them, then add the matching one
            * exactly one         -> leave untouched

By default the script only *creates and displays* drafts so you can review them.
Set SEND_EMAILS = True to send automatically.

REQUIREMENTS
------------
    Windows + Microsoft Outlook (desktop, signed in)
    Python 3.8+
    pip install pywin32
    (optional, for nicer toasts) pip install win11toast   # or win10toast / plyer

USAGE
-----
    python followup_reminders.py
    python followup_reminders.py --file "C:\path\to\Task_Inbox.md"
    python followup_reminders.py --send          # actually send instead of draft
    python followup_reminders.py --dry-run       # parse & report only, touch nothing

Every assumption that could reasonably differ from your intent is a named
constant in the CONFIG block below so you can tune it without hunting through code.
"""

import argparse
import os
import re
import sys
from datetime import date, datetime, timedelta

# ---------------------------------------------------------------------------
# CONFIG  -- edit these to taste
# ---------------------------------------------------------------------------

# Path to the Obsidian task-inbox markdown file.
MD_FILE_PATH = r"P0000000_-_1002_-_Task_Inbox.md"

# Due-date window (see step 2 above). "In the next 7 days and back" is read as a
# symmetric ±7-day window. Set DAYS_BACK very large (e.g. 3650) if you would
# rather remind on EVERYTHING overdue.
DAYS_FORWARD = 7
DAYS_BACK = 7

# Vault root used to resolve a relative .msg path in a Reference:: property.
# Only relevant for Option B. Adjust to your actual Obsidian vault folder.
VAULT_PATH = r""

# The self tag that triggers a Windows notification instead of an e-mail.
SELF_TAG = "#Nick"

# Sign-off name placed at the bottom of every message body.
SIGNATURE_NAME = "Nicholas"

# False -> create drafts and .Display() them for review (SAFE default).
# True  -> .Send() each message automatically.
SEND_EMAILS = False

# If True, do not touch Outlook at all; just parse and print what WOULD happen.
DRY_RUN = False

# The tag we treat as "the task needs a follow-up".
FOLLOWUP_TAG = "#Follow-up"

# How many recent Inbox items to scan when resolving a sender's e-mail.
INBOX_SCAN_LIMIT = 1500

# ---------------------------------------------------------------------------
# Markdown parsing
# ---------------------------------------------------------------------------

# An incomplete task line starts with "- [ ]". Completed "- [x]" / cancelled
# "- [-]" lines are ignored.
INCOMPLETE_TASK_RE = re.compile(r"^\s*-\s*\[\s\]\s")

# Project ID: "#P" followed by exactly 7 digits.
PROJECT_ID_RE = re.compile(r"#(P\d{7})")

# Due date: the 📅 marker followed by an ISO date (optional space between).
DUE_DATE_RE = re.compile(r"📅\s*(\d{4}-\d{2}-\d{2})")

# Fields we care about. Values are extracted with a bracket-depth-aware scanner
# (extract_field) so that nested () or [] inside a value do not truncate it.
FIELDS = ("requester", "responsible", "deliverable", "task", "outcome",
          "platform", "reference")


def extract_field(line, key):
    """
    Return the trimmed value of an inline dataview field written as either
    "[key:: value ]" or "(key:: value )", or None if the field is absent.

    Bracket-depth aware: handles values that themselves contain the same kind
    of bracket, e.g. "(deliverable:: Control Narrative (40 61 96) )".
    Matching of the key is case-insensitive.
    """
    # Find "[key::" or "(key::" (allowing whitespace after the opener/key).
    opener_re = re.compile(r"[\[(]\s*" + re.escape(key) + r"\s*::", re.IGNORECASE)
    m = opener_re.search(line)
    if not m:
        return None

    opener_char = line[m.start()]
    close_char = "]" if opener_char == "[" else ")"

    # Start scanning right after the "::".
    i = m.end()
    depth = 1
    value_chars = []
    while i < len(line) and depth > 0:
        c = line[i]
        if c == opener_char:
            depth += 1
            value_chars.append(c)
        elif c == close_char:
            depth -= 1
            if depth == 0:
                break
            value_chars.append(c)
        else:
            value_chars.append(c)
        i += 1

    return "".join(value_chars).strip()


def parse_due_date(line):
    """Return the due date as a datetime.date, or None if absent/unparseable."""
    m = DUE_DATE_RE.search(line)
    if not m:
        return None
    try:
        return datetime.strptime(m.group(1), "%Y-%m-%d").date()
    except ValueError:
        return None


def parse_responsible_tags(responsible_value):
    """
    Split a responsible:: value into individual '#Tag' tokens.
    e.g. "#Domingo-Bugg #Craig-Patton" -> ["#Domingo-Bugg", "#Craig-Patton"]
    Returns [] when empty.
    """
    if not responsible_value:
        return []
    return re.findall(r"#[^\s#]+", responsible_value)


def tag_to_display_name(tag):
    """'#First-Last' -> 'First Last'; '#msnyder' -> 'msnyder'."""
    return tag.lstrip("#").replace("-", " ").strip()


def tag_to_first_name(tag):
    """'#First-Last' -> 'First'; '#msnyder' -> 'msnyder'."""
    name = tag.lstrip("#")
    return name.split("-")[0].strip()


def strip_followup(task_text):
    """Remove the #Follow-up tag from the task text and tidy whitespace."""
    cleaned = re.sub(re.escape(FOLLOWUP_TAG), "", task_text, flags=re.IGNORECASE)
    return re.sub(r"\s+", " ", cleaned).strip()


def parse_tasks(md_path):
    """
    Parse the markdown file and return a list of dicts, one per qualifying task:
        {
          'project_id', 'responsible', 'deliverable', 'task', 'task_clean',
          'reference', 'due_date', 'raw'
        }
    Only incomplete tasks whose task:: field contains #Follow-up are returned;
    due-date filtering happens later so the dry-run report can show everything.
    """
    if not os.path.isfile(md_path):
        raise FileNotFoundError(f"Markdown file not found: {md_path}")

    with open(md_path, "r", encoding="utf-8") as fh:
        lines = fh.readlines()

    tasks = []
    for raw in lines:
        if not INCOMPLETE_TASK_RE.match(raw):
            continue

        task_value = extract_field(raw, "task")
        if not task_value or FOLLOWUP_TAG.lower() not in task_value.lower():
            continue

        pid_match = PROJECT_ID_RE.search(raw)
        project_id = pid_match.group(1) if pid_match else None

        tasks.append({
            "project_id": project_id,
            "responsible": extract_field(raw, "responsible") or "",
            "deliverable": extract_field(raw, "deliverable") or "",
            "task": task_value,
            "task_clean": strip_followup(task_value),
            "reference": extract_field(raw, "reference"),
            "due_date": parse_due_date(raw),
            "raw": raw.rstrip("\n"),
        })

    return tasks


def within_window(due, today, days_back, days_forward):
    """True if due date is inside [today - days_back, today + days_forward]."""
    if due is None:
        return False
    start = today - timedelta(days=days_back)
    end = today + timedelta(days=days_forward)
    return start <= due <= end


# ---------------------------------------------------------------------------
# Reference handling
# ---------------------------------------------------------------------------

def resolve_reference_msg(reference):
    """
    If the reference points to a .msg file, return an absolute path to it,
    else return None.

    Accepts Obsidian wikilinks ("[[folder/file.msg]]"), plain paths, or
    "file:"/"obsidian://" style values. Relative paths are joined to VAULT_PATH.
    """
    if not reference:
        return None

    ref = reference.strip()

    # Strip Obsidian wikilink brackets and any display alias after "|".
    wl = re.search(r"\[\[([^\]]+)\]\]", ref)
    if wl:
        ref = wl.group(1)
    ref = ref.split("|")[0].strip()

    # Pull a path out of an obsidian:// URI if present.
    if ref.lower().startswith("obsidian://"):
        m = re.search(r"file=([^&]+)", ref)
        if m:
            from urllib.parse import unquote
            ref = unquote(m.group(1))

    if not ref.lower().endswith(".msg"):
        return None

    if not os.path.isabs(ref) and VAULT_PATH:
        ref = os.path.join(VAULT_PATH, ref)

    return ref if os.path.isfile(ref) else ref  # return even if missing; caller warns


# ---------------------------------------------------------------------------
# Outlook helpers
# ---------------------------------------------------------------------------

PR_SMTP_ADDRESS = "http://schemas.microsoft.com/mapi/proptag/0x39FE001E"

OL_MAIL_ITEM = 0          # olMailItem
OL_FORMAT_HTML = 2        # olFormatHTML

# module-level caches so we don't rescan the Inbox / categories repeatedly
_inbox_sender_cache = None


def get_outlook():
    """Return (application, namespace) or raise a helpful error."""
    try:
        import win32com.client  # noqa
    except ImportError:
        raise RuntimeError(
            "pywin32 is not installed. Run:  pip install pywin32")
    app = win32com.client.Dispatch("Outlook.Application")
    namespace = app.GetNamespace("MAPI")
    return app, namespace


def smtp_from_address_entry(addr_entry):
    """Best-effort extraction of an SMTP address from an AddressEntry."""
    if addr_entry is None:
        return None
    # Exchange user -> primary SMTP
    try:
        exch = addr_entry.GetExchangeUser()
        if exch is not None and exch.PrimarySmtpAddress:
            return exch.PrimarySmtpAddress
    except Exception:
        pass
    # PropertyAccessor fallback
    try:
        smtp = addr_entry.PropertyAccessor.GetProperty(PR_SMTP_ADDRESS)
        if smtp and "@" in smtp:
            return smtp
    except Exception:
        pass
    # Plain SMTP address entry
    try:
        if addr_entry.Address and "@" in addr_entry.Address:
            return addr_entry.Address
    except Exception:
        pass
    return None


def resolve_via_gal(namespace, display_name):
    """Resolve a person against the address book / GAL. Returns SMTP or None."""
    try:
        recipient = namespace.CreateRecipient(display_name)
        recipient.Resolve()
        if recipient.Resolved:
            return smtp_from_address_entry(recipient.AddressEntry)
    except Exception:
        pass
    return None


def build_inbox_sender_index(namespace, scan_limit=None):
    """
    Build {lower(sender display name): smtp} from recent Inbox items so we can
    resolve people who have e-mailed us but are not in the GAL.
    """
    global _inbox_sender_cache
    if scan_limit is None:
        scan_limit = INBOX_SCAN_LIMIT
    if _inbox_sender_cache is not None:
        return _inbox_sender_cache

    index = {}
    try:
        inbox = namespace.GetDefaultFolder(6)  # olFolderInbox
        items = inbox.Items
        items.Sort("[ReceivedTime]", True)     # newest first
        count = 0
        for item in items:
            if count >= scan_limit:
                break
            count += 1
            try:
                name = (item.SenderName or "").strip().lower()
                if not name or name in index:
                    continue
                smtp = None
                try:
                    sender = item.Sender
                    smtp = smtp_from_address_entry(sender)
                except Exception:
                    smtp = None
                if not smtp:
                    addr = (item.SenderEmailAddress or "")
                    if "@" in addr:
                        smtp = addr
                if smtp:
                    index[name] = smtp
            except Exception:
                continue
    except Exception:
        pass

    _inbox_sender_cache = index
    return index


def resolve_via_received(namespace, display_name):
    """Resolve a person from senders of received e-mail. Returns SMTP or None."""
    index = build_inbox_sender_index(namespace)
    key = display_name.strip().lower()
    if key in index:
        return index[key]
    # loose contains-match as a fallback
    for name, smtp in index.items():
        if key in name or name in key:
            return smtp
    return None


def resolve_person_email(namespace, tag):
    """
    Resolve a '#First-Last' style tag to an SMTP address, GAL first then Inbox.
    Returns SMTP string or None.
    """
    display = tag_to_display_name(tag)
    return (resolve_via_gal(namespace, display)
            or resolve_via_received(namespace, display))


def find_matching_category(namespace, project_id):
    """
    Return the Outlook category name whose first word == project_id
    (e.g. category "P0230321 - Cobb ..." matches project_id "P0230321"),
    or None if no category matches.
    """
    if not project_id:
        return None
    try:
        for cat in namespace.Categories:
            first_word = (cat.Name or "").split()
            if first_word and first_word[0] == project_id:
                return cat.Name
    except Exception:
        pass
    return None


# ---------------------------------------------------------------------------
# Windows notification (for #Nick)
# ---------------------------------------------------------------------------

def windows_notify(title, message):
    """Show a Windows notification with a chain of fallbacks."""
    # 1) win11toast
    try:
        from win11toast import toast
        toast(title, message)
        return
    except Exception:
        pass
    # 2) win10toast
    try:
        from win10toast import ToastNotifier
        ToastNotifier().show_toast(title, message, duration=8, threaded=True)
        return
    except Exception:
        pass
    # 3) plyer
    try:
        from plyer import notification
        notification.notify(title=title, message=message, timeout=8)
        return
    except Exception:
        pass
    # 4) PowerShell balloon / 5) MessageBox
    try:
        import ctypes
        ctypes.windll.user32.MessageBoxW(0, message, title, 0x40)  # info icon
        return
    except Exception:
        pass
    # 6) last resort: console
    print(f"[NOTIFY] {title} :: {message}")


# ---------------------------------------------------------------------------
# Body builders
# ---------------------------------------------------------------------------

def greeting_name(person_tags):
    """
    Build the greeting name from the non-self responsible tags.
    Multiple people -> "First and Second"; falls back to "there".
    """
    first_names = [tag_to_first_name(t) for t in person_tags
                   if t.lower() != SELF_TAG.lower()]
    first_names = [n for n in first_names if n]
    if not first_names:
        return "there"
    if len(first_names) == 1:
        return first_names[0]
    return " and ".join([", ".join(first_names[:-1]), first_names[-1]]) \
        if len(first_names) > 2 else " and ".join(first_names)


def build_new_email_body(name, task_clean):
    """Body for Option A (brand-new e-mail)."""
    return (
        f"Hi {name},\n\n"
        f'I wanted to check on the status of "{task_clean}". '
        f"Please let me know if there is anything I can do to help.\n\n"
        f"Thank you,\n{SIGNATURE_NAME}"
    )


def build_reply_prefix(name):
    """Text prepended to the top of a Reply for Option B."""
    return (
        f"Hi {name},\n\n"
        f"I wanted to follow up on this task. "
        f"Please let me know if there is anything I can do to help.\n\n"
        f"Thank you,\n{SIGNATURE_NAME}\n\n"
    )


# ---------------------------------------------------------------------------
# Per-task processing
# ---------------------------------------------------------------------------

def process_option_a(app, namespace, task, report):
    """Build a brand-new e-mail (no .msg reference)."""
    person_tags = parse_responsible_tags(task["responsible"])

    # Handle #Nick -> notification, and collect e-mails for the rest.
    to_addresses = []
    email_person_tags = []
    for tag in person_tags:
        if tag.lower() == SELF_TAG.lower():
            title = "Follow-up reminder (self)"
            msg = f"[{task['project_id']}] {task['deliverable']}: {task['task_clean']}"
            report.append(f"    notify {SELF_TAG}: {msg}")
            if not DRY_RUN:
                windows_notify(title, msg)
            continue
        smtp = None if DRY_RUN else resolve_person_email(namespace, tag)
        if DRY_RUN:
            report.append(f"    would resolve {tag} via GAL/Inbox")
            email_person_tags.append(tag)
        elif smtp:
            to_addresses.append(smtp)
            email_person_tags.append(tag)
            report.append(f"    resolved {tag} -> {smtp}")
        else:
            report.append(f"    SKIP {tag}: not found in GAL or received e-mail")

    if not email_person_tags:
        # Only #Nick (or nobody resolvable): nothing to e-mail.
        return

    if DRY_RUN:
        report.append(f"    would create draft to: {[tag_to_display_name(t) for t in email_person_tags]}")
        return

    mail = app.CreateItem(OL_MAIL_ITEM)
    mail.To = "; ".join(to_addresses)
    mail.Subject = f"[{task['project_id']}] - Update request for {task['deliverable']}"
    mail.Body = build_new_email_body(greeting_name(email_person_tags),
                                     task["task_clean"])

    cat = find_matching_category(namespace, task["project_id"])
    if cat:
        mail.Categories = cat
        report.append(f"    category set: {cat}")
    else:
        report.append(f"    no category matched {task['project_id']}")

    if SEND_EMAILS:
        mail.Send()
        report.append("    SENT")
    else:
        mail.Display()
        report.append("    draft displayed")


def process_option_b(app, namespace, task, msg_path, report):
    """Reply to an existing .msg file."""
    if not os.path.isfile(msg_path):
        report.append(f"    .msg not found: {msg_path} -> skipped")
        return

    person_tags = parse_responsible_tags(task["responsible"])
    name = greeting_name(person_tags)

    if DRY_RUN:
        report.append(f"    would open & reply to: {msg_path}")
        return

    original = namespace.OpenSharedItem(msg_path)
    reply = original.Reply()

    # Prepend the follow-up text to the top of the body.
    prefix = build_reply_prefix(name)
    try:
        reply.Body = prefix + reply.Body
    except Exception:
        reply.HTMLBody = prefix.replace("\n", "<br>") + reply.HTMLBody

    # Category rules for Option B.
    current = (reply.Categories or "").strip()
    cats = [c.strip() for c in current.split(",") if c.strip()] if current else []
    if len(cats) == 0:
        cat = find_matching_category(namespace, task["project_id"])
        if cat:
            reply.Categories = cat
            report.append(f"    category set: {cat}")
    elif len(cats) > 1:
        cat = find_matching_category(namespace, task["project_id"])
        reply.Categories = cat or ""
        report.append(f"    multiple categories cleared; set: {cat}")
    else:
        report.append(f"    one category present; left untouched: {cats[0]}")

    if SEND_EMAILS:
        reply.Send()
        report.append("    REPLY SENT")
    else:
        reply.Display()
        report.append("    reply displayed")


def process_task(app, namespace, task, report):
    msg_path = None
    if task["reference"]:
        msg_path = resolve_reference_msg(task["reference"])

    if msg_path and msg_path.lower().endswith(".msg"):
        report.append("    mode: B (reply to .msg)")
        process_option_b(app, namespace, task, msg_path, report)
    else:
        report.append("    mode: A (new e-mail)")
        process_option_a(app, namespace, task, report)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    global SEND_EMAILS, DRY_RUN, MD_FILE_PATH, VAULT_PATH, SELF_TAG, \
        SIGNATURE_NAME, FOLLOWUP_TAG, DAYS_BACK, DAYS_FORWARD, INBOX_SCAN_LIMIT

    parser = argparse.ArgumentParser(
        description="Send follow-up e-mail reminders from an Obsidian task inbox.")
    parser.add_argument("--file", default=MD_FILE_PATH,
                        help="Path to the task-inbox markdown file.")
    parser.add_argument("--vault-path", default=VAULT_PATH,
                        help="Obsidian vault root, to resolve relative .msg refs.")
    parser.add_argument("--days-back", type=int, default=DAYS_BACK,
                        help="Include tasks due up to this many days in the past.")
    parser.add_argument("--days-forward", type=int, default=DAYS_FORWARD,
                        help="Include tasks due up to this many days ahead.")
    parser.add_argument("--self-tag", default=SELF_TAG,
                        help="Responsible tag that triggers a Windows notification.")
    parser.add_argument("--signature-name", default=SIGNATURE_NAME,
                        help="Name used in the sign-off.")
    parser.add_argument("--followup-tag", default=FOLLOWUP_TAG,
                        help="Tag in task:: that marks a task for follow-up.")
    parser.add_argument("--inbox-scan-limit", type=int, default=INBOX_SCAN_LIMIT,
                        help="Recent Inbox items to scan for sender lookup.")
    parser.add_argument("--send", action="store_true",
                        help="Actually send e-mails (default: create drafts).")
    parser.add_argument("--dry-run", action="store_true",
                        help="Parse and report only; do not touch Outlook.")
    args = parser.parse_args()

    MD_FILE_PATH = args.file
    VAULT_PATH = args.vault_path
    DAYS_BACK = args.days_back
    DAYS_FORWARD = args.days_forward
    SELF_TAG = args.self_tag
    SIGNATURE_NAME = args.signature_name
    FOLLOWUP_TAG = args.followup_tag
    INBOX_SCAN_LIMIT = args.inbox_scan_limit
    if args.send:
        SEND_EMAILS = True
    if args.dry_run:
        DRY_RUN = True

    today = date.today()

    print(f"Task file      : {MD_FILE_PATH}")
    print(f"Today          : {today.isoformat()}")
    print(f"Due window     : {(today - timedelta(days=args.days_back)).isoformat()} "
          f".. {(today + timedelta(days=args.days_forward)).isoformat()}")
    print(f"Mode           : {'DRY-RUN' if DRY_RUN else ('SEND' if SEND_EMAILS else 'DRAFT')}")
    print("-" * 70)

    all_tasks = parse_tasks(MD_FILE_PATH)
    due_tasks = [t for t in all_tasks
                 if within_window(t["due_date"], today,
                                  args.days_back, args.days_forward)]

    print(f"#Follow-up tasks found : {len(all_tasks)}")
    print(f"Within due window      : {len(due_tasks)}")
    print("-" * 70)

    if not due_tasks:
        print("Nothing due in the window. Done.")
        return

    app = namespace = None
    if not DRY_RUN:
        try:
            app, namespace = get_outlook()
        except RuntimeError as e:
            print(f"ERROR: {e}")
            sys.exit(1)

    for i, task in enumerate(due_tasks, 1):
        report = []
        due = task["due_date"].isoformat() if task["due_date"] else "?"
        report.append(f"[{i}] {task['project_id']}  due {due}")
        report.append(f"    responsible: {task['responsible'].strip() or '(none)'}")
        report.append(f"    task: {task['task_clean']}")
        try:
            process_task(app, namespace, task, report)
        except Exception as e:
            report.append(f"    ERROR while processing: {e}")
        print("\n".join(report))
        print()

    print("Done.")


if __name__ == "__main__":
    main()
