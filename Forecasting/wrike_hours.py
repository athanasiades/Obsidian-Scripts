"""
wrike_hours.py
==============
READ-ONLY Wrike client: total planned hours per cost code per month for a
project. A Python port of the allocation logic in the Obsidian note
"Wrike Resource Hours", so the numbers match what the note shows.

It never writes to Wrike (no "Fix effort" here - only GET requests).

How hours are worked out (same as the note)
-------------------------------------------
* Every task under the project's Wrike folder (sub-folders and sub-tasks
  included) that has a start or due date.
* Working days = weekdays between start and due (all days when the task works
  on weekends), minus configured holidays.
* Per assignee per working day:
    - daily allocation from Wrike's flexible effort, when present
    - hours_per_day for "Full time" effort
    - otherwise totalEffort / assignees / duration-days
  (effort_split_across_assignees = false gives each assignee the full effort)
* Cost code = the task's "Cost Code" custom field (or any custom field value
  that looks like a cost code); only its first 3 characters are used, so
  "C04 - PLC Programming" counts as C04.
* Cancelled tasks are skipped (exclude_cancelled in wrike_config.json).

Project folder
--------------
Taken from the WRIKE_URL column of the Configuration tab (e.g.
https://www.wrike.com/workspace.htm?acc=6730009#/folder/1735739772/tab).
If a project has no WRIKE_URL, its folder is looked up under the root folder
(root_folder_permalink in wrike_config.json) by a title that starts with the
project ID.

Settings: wrike_config.json beside the scripts. WRIKE_TOKEN in the environment
overrides the token in the file.
"""

import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import defaultdict
from datetime import date, datetime, timedelta

import forecast_common as fc

MIN_PER_DAY = 480            # Wrike task duration unit: minutes, 480 per day

DEFAULTS = {
    "token": "",
    "host": "www.wrike.com",
    "root_folder_permalink": "",
    "hours_per_day": 8,
    "effort_split_across_assignees": True,
    "holidays": [],
    "cost_code_field": "Cost Code",
    "cost_code_regex": r"^[A-Z]\d{2}\b",
    "exclude_cancelled": True,
}


class WrikeError(Exception):
    pass


def load_settings(path=None):
    path = path or fc.WRIKE_CONFIG_PATH
    cfg = dict(DEFAULTS)
    if os.path.exists(path):
        with open(path, encoding="utf-8") as fh:
            cfg.update(json.load(fh))
    if os.environ.get("WRIKE_TOKEN"):
        cfg["token"] = os.environ["WRIKE_TOKEN"]
    return cfg


def _day(s):
    return (s or "")[:10]


def _date(s):
    return datetime.strptime(s, "%Y-%m-%d").date()


class WrikeClient:
    def __init__(self, settings=None):
        self.cfg = settings or load_settings()
        self.token = (self.cfg.get("token") or "").strip()
        if not self.token or self.token.upper().startswith("PASTE"):
            raise WrikeError(f"No Wrike token. Put it in {fc.WRIKE_CONFIG_PATH} "
                             "or set WRIKE_TOKEN.")
        self.host = self.cfg.get("host") or "www.wrike.com"
        self.hpd = float(self.cfg.get("hours_per_day") or 8)
        self.split = self.cfg.get("effort_split_across_assignees", True) is not False
        self.holidays = {str(h)[:10] for h in (self.cfg.get("holidays") or [])}
        self.cost_field = str(self.cfg.get("cost_code_field") or "Cost Code").strip().lower()
        self.cost_rx = re.compile(self.cfg.get("cost_code_regex") or r"^[A-Z]\d{2}\b")
        self._statuses = None
        self._cost_ids = None
        self._root_tree = None

    # ── HTTP (GET only) ──────────────────────────────────────────────────────
    def get(self, path, params=None):
        query = {}
        for k, v in (params or {}).items():
            query[k] = v if isinstance(v, str) else json.dumps(v)
        url = f"https://{self.host}/api/v4{path}"
        if query:
            url += "?" + urllib.parse.urlencode(query)
        req = urllib.request.Request(url, headers={"Authorization": f"Bearer {self.token}"})

        for attempt in range(4):
            try:
                with urllib.request.urlopen(req, timeout=90) as resp:
                    return json.loads(resp.read().decode("utf-8"))
            except urllib.error.HTTPError as exc:
                body = exc.read().decode("utf-8", "replace")[:300]
                if exc.code in (429, 500, 502, 503, 504) and attempt < 3:
                    time.sleep(2 * (attempt + 1))
                    continue
                raise WrikeError(f"Wrike {exc.code} on GET {path}: {body}") from None
            except urllib.error.URLError as exc:
                if attempt < 3:
                    time.sleep(2 * (attempt + 1))
                    continue
                raise WrikeError(f"Could not reach Wrike ({exc.reason})") from None

    def get_all(self, path, params=None):
        out, p = [], dict(params or {})
        while True:
            j = self.get(path, p)
            out.extend(j.get("data") or [])
            token = j.get("nextPageToken")
            if not token:
                return out
            p["nextPageToken"] = token

    # ── Folder resolution ────────────────────────────────────────────────────
    def folder_id(self, url_or_id):
        """v4 folder ID from a WRIKE_URL, a permalink, a numeric ID or a v4 ID."""
        s = str(url_or_id or "").strip()
        if not s:
            return None
        m = (re.search(r"/folder/(\d+)", s) or re.search(r"[?&]id=(\d+)", s)
             or re.fullmatch(r"(\d+)", s))
        if not m:
            if re.fullmatch(r"[A-Z0-9]{8,}", s):
                return s                                        # already v4
            raise WrikeError(f"Cannot read a Wrike folder ID from: {s}")
        num = m.group(1)
        try:
            j = self.get("/ids", {"ids": [int(num)], "type": "ApiV2Folder"})
            if j.get("data"):
                return j["data"][0]["id"]
        except WrikeError:
            pass
        j = self.get("/folders", {"permalink": f"https://{self.host}/open.htm?id={num}"})
        if j.get("data"):
            return j["data"][0]["id"]
        raise WrikeError(f"Wrike folder {num} not found (or no access).")

    def folders_for_project(self, project):
        """List of v4 folder IDs holding this project's tasks."""
        if project.get("wrike_url"):
            return [self.folder_id(project["wrike_url"])]

        root = self.cfg.get("root_folder_permalink")
        if not root:
            return []
        if self._root_tree is None:
            rid = self.folder_id(root)
            self._root_tree = self.get_all(f"/folders/{rid}/folders", {"descendants": True})
        rx = re.compile(r"^\s*" + re.escape(str(project["id"])) + r"(?!\d)", re.IGNORECASE)
        return [f["id"] for f in self._root_tree if rx.match(f.get("title") or "")]

    # ── Reference data ───────────────────────────────────────────────────────
    def statuses(self):
        if self._statuses is None:
            self._statuses = {}
            for w in self.get("/workflows").get("data") or []:
                for cs in w.get("customStatuses") or []:
                    self._statuses[cs["id"]] = cs
        return self._statuses

    def cost_field_ids(self):
        if self._cost_ids is None:
            self._cost_ids = set()
            try:
                for c in self.get("/customfields").get("data") or []:
                    if str(c.get("title") or "").strip().lower() == self.cost_field:
                        self._cost_ids.add(c["id"])
            except WrikeError as exc:
                print(f"    Wrike custom fields unavailable: {exc}")
        return self._cost_ids

    def cost_code(self, task):
        vals = []
        for c in task.get("customFields") or []:
            v = c.get("value")
            if isinstance(v, str) and v.strip().startswith("["):
                try:
                    v = json.loads(v)[0]
                except Exception:                              # noqa: BLE001
                    pass
            v = str(v if v is not None else "").strip()
            if v:
                vals.append((c.get("id"), v))
        ids = self.cost_field_ids()
        hit = next((v for i, v in vals if i in ids), None) \
            or next((v for _, v in vals if self.cost_rx.match(v)), None)
        return hit[:3].upper() if hit else ""

    # ── Hours ────────────────────────────────────────────────────────────────
    def _work_days(self, s, e, weekends):
        out, d, end = [], _date(s), _date(e)
        while d <= end:
            iso = d.isoformat()
            if (weekends or d.weekday() < 5) and iso not in self.holidays:
                out.append(iso)
            d += timedelta(days=1)
        return out

    def _allocation(self, ea, uids, work_days, dur_days):
        """{uid: {iso_day: hours}} - mirrors allocation() in the Obsidian note."""
        ea = ea or {}
        mode = str(ea.get("mode") or "None")
        keys = uids or [""]
        n = len(uids) or 1
        flex = ea.get("responsibleAllocation") or []
        res = {}
        for uid in keys:
            m = defaultdict(float)
            ra = next((r for r in flex if r.get("userId") == uid), None)
            if ra and ra.get("dailyAllocation"):
                for d in ra["dailyAllocation"]:
                    k = _day(d.get("date"))
                    mins = d.get("effortMinutes", d.get("effort", d.get("minutes", 0))) or 0
                    if k:
                        m[k] += float(mins) / 60
            elif re.search(r"full\s*time", mode, re.IGNORECASE):
                for d in work_days:
                    m[d] = self.hpd
            elif float(ea.get("totalEffort") or 0) > 0 and dur_days > 0:
                h = float(ea["totalEffort"]) / 60 / (n if self.split else 1) / dur_days
                for d in work_days:
                    m[d] = h
            res[uid] = m
        return res

    def project_hours(self, project):
        """
        Return (hours, notes):
            hours  {(cost_code, first-of-month date): hours}
            notes  short strings worth printing (uncoded hours, skipped tasks)
        """
        folders = [f for f in self.folders_for_project(project) if f]
        if not folders:
            raise WrikeError("no WRIKE_URL on the Configuration tab and no folder "
                             "titled with this project ID under the root folder")

        tasks, seen = [], set()
        for fid in folders:
            for t in self.get_all(f"/folders/{fid}/tasks", {
                "descendants": True, "subTasks": True, "pageSize": 1000,
                "fields": ["responsibleIds", "customFields"],
            }):
                if t["id"] not in seen:
                    seen.add(t["id"])
                    tasks.append(t)

        statuses = self.statuses()
        kept = []
        cancelled = 0
        for t in tasks:
            s = _day((t.get("dates") or {}).get("start")) or _day((t.get("dates") or {}).get("due"))
            e = _day((t.get("dates") or {}).get("due")) or _day((t.get("dates") or {}).get("start"))
            if not s or not e:
                continue
            cs = statuses.get(t.get("customStatusId")) or {}
            name = cs.get("name") or t.get("status") or ""
            group = cs.get("group") or t.get("status") or ""
            if self.cfg.get("exclude_cancelled", True) and (
                    group == "Cancelled" or re.search(r"cancel", name, re.IGNORECASE)):
                cancelled += 1
                continue
            kept.append((t, s, e))

        # Effort allocation, 100 tasks per request
        ea_map = {}
        ids = [t["id"] for t, _, _ in kept]
        for i in range(0, len(ids), 100):
            path = "/tasks/" + ",".join(ids[i:i + 100])
            try:
                res = self.get(path, {"fields": ["effortAllocation"]})
            except WrikeError:
                res = self.get(path)
            for x in res.get("data") or []:
                if x.get("effortAllocation"):
                    ea_map[x["id"]] = x["effortAllocation"]

        hours = defaultdict(float)
        uncoded = 0.0
        for t, s, e in kept:
            dates = t.get("dates") or {}
            uids = t.get("responsibleIds") or []
            work_days = self._work_days(s, e, bool(dates.get("workOnWeekends")))
            dur_min = float(dates.get("duration") or 0)
            dur_days = dur_min / MIN_PER_DAY if dur_min > 0 else len(work_days)
            alloc = self._allocation(ea_map.get(t["id"]) or t.get("effortAllocation"),
                                     uids, work_days, dur_days)
            code = self.cost_code(t)
            for per_day in alloc.values():
                for iso, h in per_day.items():
                    if h <= 0:
                        continue
                    if not code:
                        uncoded += h
                        continue
                    d = _date(iso)
                    hours[(code, date(d.year, d.month, 1))] += h

        notes = [f"{len(kept)} dated task(s) read"]
        if cancelled:
            notes.append(f"{cancelled} cancelled task(s) skipped")
        if uncoded:
            notes.append(f"{uncoded:,.1f} h on tasks with no cost code (not shown)")
        return {k: round(v, 2) for k, v in hours.items()}, notes
