// QuickAdd user script: copy the active note, remove any bookmark(s) pointing
// at the original, and bookmark the new copy instead.
//
// Naming rules for the copy (checked in this order):
//   1. Timesheet:  "P0000000 - Timesheet - MM.DD - MM.DD"
//        -> same format, both dates moved forward one week (Sat-Fri weeks).
//   2. Status:     "<project id> - STATUS - YYYY-MM-DD"
//        -> same format, date set to today.
//   3. Anything else -> "<name> copy", "<name> copy 2", ...
//
// Requires: the core "Bookmarks" plugin to be enabled.
// Note: uses Obsidian's internal Bookmarks API (not part of the public API),
// so it could break if a future Obsidian update changes it.

const OPEN_COPY = true; // open the new note after creating it

// ---------------------------------------------------------------------------
// Naming helpers
// ---------------------------------------------------------------------------
// Anything after the date(s) is ignored, so titles that already carry a
// suffix such as " copy", " copy 2", " 1" or " (2)" still match. The suffix is
// dropped from the new title.
const STATUS_RE = /^(.+?)\s+-\s+STATUS\s+-\s+(\d{4}-\d{2}-\d{2})(?!\d)/i;
const TIMESHEET_RE = /^(P\d+)\s+-\s+Timesheet\s+-\s+(\d{1,2})\.(\d{1,2})\s+-\s+(\d{1,2})\.(\d{1,2})(?!\d)/i;

const pad = (n) => String(n).padStart(2, "0");
const fmtYMD = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
const fmtMD = (d) => `${pad(d.getMonth() + 1)}.${pad(d.getDate())}`;

const validMD = (m, d) => m >= 1 && m <= 12 && d >= 1 && d <= 31;

// Timesheet titles have no year. Weeks start on Saturday, so pick the year
// (nearest the current one) in which the start date actually is a Saturday.
function inferStartYear(month, day, now) {
  const cur = now.getFullYear();
  for (const y of [cur, cur - 1, cur + 1]) {
    const d = new Date(y, month - 1, day);
    if (d.getMonth() === month - 1 && d.getDay() === 6) return y;
  }
  return cur; // title isn't a Saturday start; fall back to the current year
}

function buildTimesheetName(m, now) {
  const [, id, sm, sd, em, ed] = m;
  const sMonth = +sm, sDay = +sd, eMonth = +em, eDay = +ed;
  if (!validMD(sMonth, sDay) || !validMD(eMonth, eDay)) return null;

  const startYear = inferStartYear(sMonth, sDay, now);
  const wraps = eMonth < sMonth || (eMonth === sMonth && eDay < sDay); // e.g. 12.26 - 01.01
  const endYear = wraps ? startYear + 1 : startYear;

  const start = new Date(startYear, sMonth - 1, sDay);
  const end = new Date(endYear, eMonth - 1, eDay);
  start.setDate(start.getDate() + 7);
  end.setDate(end.getDate() + 7);

  return `${id} - Timesheet - ${fmtMD(start)} - ${fmtMD(end)}`;
}

// Returns { base, fmt, kind } where fmt(n) is the suffix used if the name is taken.
function buildNewName(basename, now = new Date()) {
  const ts = basename.match(TIMESHEET_RE);
  if (ts) {
    const name = buildTimesheetName(ts, now);
    if (name) return { base: name, fmt: (n) => ` (${n})`, kind: "timesheet" };
  }

  const st = basename.match(STATUS_RE);
  if (st) {
    return { base: `${st[1]} - STATUS - ${fmtYMD(now)}`, fmt: (n) => ` (${n})`, kind: "status" };
  }

  return { base: `${basename} copy`, fmt: (n) => ` ${n}`, kind: "copy" };
}

function uniquePath(app, prefix, base, ext, fmt) {
  let n = 1;
  let path;
  do {
    path = `${prefix}${n === 1 ? base : base + fmt(n)}.${ext}`;
    n++;
  } while (app.vault.getAbstractFileByPath(path));
  return path;
}

// ---------------------------------------------------------------------------
// Macro entry point
// ---------------------------------------------------------------------------
module.exports = async (params) => {
  const { app, obsidian } = params;
  const { Notice } = obsidian;

  // --- Active note -------------------------------------------------------
  const file = app.workspace.getActiveFile();
  if (!file) {
    new Notice("No active note to copy.");
    return;
  }

  // --- Bookmarks plugin --------------------------------------------------
  const plugin = app.internalPlugins.getPluginById("bookmarks");
  if (!plugin || !plugin.enabled || !plugin.instance) {
    new Notice("The core Bookmarks plugin is not enabled.");
    return;
  }
  const bookmarks = plugin.instance;

  // --- Create the copy ---------------------------------------------------
  const folder = file.parent?.path ?? "";
  const prefix = folder && folder !== "/" ? `${folder}/` : "";
  const { base, fmt, kind } = buildNewName(file.basename, new Date());
  const newPath = uniquePath(app, prefix, base, file.extension, fmt);

  let copy;
  try {
    copy = await app.vault.copy(file, newPath);
  } catch (err) {
    console.error(err);
    new Notice(`Could not copy note: ${err.message}`);
    return;
  }

  // --- Find existing bookmarks to the original (searching nested groups) --
  const matches = [];
  const walk = (items, parentGroup) => {
    for (const item of items ?? []) {
      if (item.type === "group") {
        walk(item.items, item);
      } else if (item.type === "file" && item.path === file.path) {
        matches.push({ item, parentGroup });
      }
    }
  };
  walk(bookmarks.items, null);

  // Put the new bookmark in the same group as the first old one (if any)
  const targetGroup = matches.length ? matches[0].parentGroup : null;

  // --- Remove old bookmarks, add the new one -----------------------------
  try {
    for (const { item } of matches) {
      bookmarks.removeItem(item);
    }
    bookmarks.addItem({ type: "file", path: copy.path, title: "" }, targetGroup ?? undefined);
  } catch (err) {
    console.error(err);
    new Notice(`Copied note, but updating bookmarks failed: ${err.message}`);
    return;
  }

  // --- Optionally open the copy ------------------------------------------
  if (OPEN_COPY) {
    await app.workspace.getLeaf(false).openFile(copy);
  }

  const label = { timesheet: "next week's timesheet", status: "today's status note", copy: "copy" }[kind];
  new Notice(
    `Created ${label}: "${copy.basename}"` +
      (matches.length ? " and moved the bookmark to it." : " and bookmarked it.")
  );
};
