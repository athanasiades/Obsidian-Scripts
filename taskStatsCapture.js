// =============================================================================
// taskStatsCapture.js
// Obsidian Inline / Meta Bind Script (no module.exports — runs in inline context)
// -----------------------------------------------------------------------------
// PURPOSE:
//   Daily automation that captures task statistics from the previous day's note
//   and the current day's note, then appends a structured JSON log entry to the
//   current month's Monthly note. Runs once per day (idempotent via localStorage).
//
// BEHAVIOR:
//   - Skips execution if already run today (keyed on "dailyTaskLoggerLastRun")
//   - Reads yesterday's daily note and counts completed, cancelled, pending,
//     and in-progress tasks, optionally categorized by rules defined in frontmatter
//   - Extracts a Timekeep JSON time log from yesterday's note (if present)
//   - Appends or updates a JSON block in the current month's Monthly note
//     (e.g., "Monthly/06 - June.md") under a "## Task Log" section
//   - Backfills any missed days with { missed: true } entries
//   - Recomputes and writes a running "summary" aggregate object
//
// USAGE:
//   Run automatically on Obsidian startup or via a scheduled trigger.
//   Requires the current month's Monthly note to exist or be creatable.
//   Task categories are configured via a `taskCategories` frontmatter key
//   on the Monthly note using rule strings like:
//     'path includes "Family" AND tags include "#1Morning"'
//
// INPUTS:
//   - Yesterday's and today's daily notes (path: "Monthly/YYYY-MM-DD - dddd - W.md")
//   - Monthly note frontmatter: taskCategories object (optional)
//
// OUTPUTS:
//   - Updates the JSON block in the current month's Monthly note with a new
//     dated entry containing task counts by status and category
// =============================================================================

const { update, app, yaml } = this;
const moment = window.moment;

const today = moment().format("YYYY-MM-DD");
const yesterday = moment().subtract(1, "days");
const yesterdayStr = yesterday.format("YYYY-MM-DD");
const yesterdayFilename = `${yesterdayStr} - ${yesterday.format("dddd")} - ${yesterday.format("W")}.md`;

const pluginStoreKey = "dailyTaskLoggerLastRun";
if (localStorage.getItem(pluginStoreKey) === today) return;
localStorage.setItem(pluginStoreKey, today);

// === SETTINGS ===
const notesFolder = "Monthly";
const statusPrefixes = {
    completed: "- [x]",
    cancelled: "- [-]",
    pending: "- [ ]",
    inProgress: "- [>]"
};

// === HELPERS ===
async function getTasksFromNote(notePath) {
    const file = app.vault.getAbstractFileByPath(notePath);
    if (!file) return [];
    const content = await app.vault.read(file);
    const lines = content.split("\n");

    return lines
        .filter(line => line.trim().startsWith("- ["))
        .map(line => {
            const tags = [...line.matchAll(/#\w+/g)].map(m => m[0]);
            return {
                line: line.trim(),
                tags,
                path: notePath,
                filename: notePath.split("/").pop()
            };
        });
}

function evaluateRule(task, rule) {
    try {
        return Function("task", `
            return ${rule
                .replace(/path includes "(.*?)"/g, 'task.path.includes("$1")')
                .replace(/filename includes "(.*?)"/g, 'task.filename.includes("$1")')
                .replace(/tags include "(.*?)"/g, 'task.tags.includes("$1")')};
        `)(task);
    } catch {
        return false;
    }
}

function parseTasks(tasks, statusKey, categories) {
    const prefix = statusPrefixes[statusKey];
    const filtered = tasks.filter(t => t.line.startsWith(prefix));
    const categoryCounts = {};

    for (const [cat, rules] of Object.entries(categories)) {
        categoryCounts[cat] = filtered.filter(task =>
            rules.some(rule => evaluateRule(task, rule))
        ).length;
    }

    return {
        total: filtered.length,
        byCategory: categoryCounts
    };
}

async function extractTimeLogFromDailyNote(filename) {
    const filePath = `${notesFolder}/${filename}`;
    const file = app.vault.getAbstractFileByPath(filePath);
    if (!file) return null;

    const content = await app.vault.read(file);
    const jsonMatch = content.match(/```(?:json)?\s*\n?(\[\{[\s\S]*?\}\])\s*\n?```/);
    if (jsonMatch) {
        try {
            return JSON.parse(jsonMatch[1]);
        } catch {
            console.warn("Failed to parse timeLog JSON.");
        }
    }
    return null;
}

function computeSummary(logObj) {
    const summary = {
        totalDays: 0,
        totals: {
            completed: 0,
            cancelled: 0,
            pending: 0,
            inProgress: 0
        }
    };

    for (const [key, value] of Object.entries(logObj)) {
        if (key === "summary" || value.missed) continue;
        summary.totalDays++;
        for (const type of ["completed", "cancelled", "pending", "inProgress"]) {
            summary.totals[type] += value?.[type]?.total || 0;
        }
    }

    return summary;
}

function getLastLoggedDate(logObj) {
    const dates = Object.keys(logObj)
        .filter(d => /^\d{4}-\d{2}-\d{2}$/.test(d))
        .sort();
    return dates.length ? moment(dates[dates.length - 1]) : null;
}

// === DETERMINE TARGET MONTH ===
const isFirstOfMonth = moment().date() === 1;
const loggingMonth = isFirstOfMonth ? moment().subtract(1, "month") : moment();
const monthNoteTitle = `${loggingMonth.format("MM")} - ${loggingMonth.format("MMMM")}`;
const monthlyNotePath = `${notesFolder}/${monthNoteTitle}.md`;

// === LOAD MONTHLY NOTE ===
let file = app.vault.getAbstractFileByPath(monthlyNotePath);
let content;

if (!file) {
    const defaultFrontmatter = `---\ntaskCategories: {}\n---\n\n## Task Log\n\n\`\`\`json\n{}\n\`\`\`\n`;
    await app.vault.create(monthlyNotePath, defaultFrontmatter);
    file = app.vault.getAbstractFileByPath(monthlyNotePath);
    content = defaultFrontmatter;
} else {
    content = await app.vault.read(file);
}

// === PARSE FRONTMATTER ===
const fmMatch = content.match(/^---\n([\s\S]*?)\n---/);
let frontmatter = {};
if (fmMatch) {
    try {
        frontmatter = yaml.load(fmMatch[1]) || {};
    } catch {
        frontmatter = {};
    }
}
const categories = frontmatter.taskCategories || {};

// === LOAD TASKS AND TIME ===
const yesterdayTasks = await getTasksFromNote(`${notesFolder}/${yesterdayFilename}`);
const todayFilename = `${today} - ${moment().format("dddd")} - ${moment().format("W")}.md`;
const todayTasks = await getTasksFromNote(`${notesFolder}/${todayFilename}`);
const timeLog = await extractTimeLogFromDailyNote(yesterdayFilename);

// === BUILD TODAY'S ENTRY ===
const combinedEntry = {
    completed: parseTasks(yesterdayTasks, "completed", categories),
    cancelled: parseTasks(yesterdayTasks, "cancelled", categories),
    pending: parseTasks(todayTasks, "pending", categories),
    inProgress: parseTasks(todayTasks, "inProgress", categories),
    timeLog: timeLog || []
};

// === UPDATE JSON BLOCK ===
const jsonRegex = /```json\s*\n([\s\S]*?)\n```/m;
const match = content.match(jsonRegex);
let existingLog = {};

if (match) {
    try {
        existingLog = JSON.parse(match[1]);
    } catch (e) {
        console.warn("Could not parse existing JSON.");
    }
}

// === ADD MISSED DAYS ===
const lastLoggedDate = getLastLoggedDate(existingLog);
if (lastLoggedDate) {
    let cursor = lastLoggedDate.clone().add(1, "days");
    while (cursor.isBefore(yesterday)) {
        const missedDate = cursor.format("YYYY-MM-DD");
        if (!existingLog[missedDate]) {
            existingLog[missedDate] = { missed: true };
            console.log(`⚠️ Missed day logged: ${missedDate}`);
        }
        cursor.add(1, "day");
    }
}

// === LOG YESTERDAY IF NOT ALREADY LOGGED ===
if (!existingLog[yesterdayStr]) {
    existingLog[yesterdayStr] = combinedEntry;
    console.log(`✅ Logged data for ${yesterdayStr}`);
} else {
    console.log(`ℹ️ Skipping ${yesterdayStr} (already exists)`);
}

// === UPDATE SUMMARY ===
existingLog["summary"] = computeSummary(existingLog);

// === WRITE BACK TO NOTE ===
const updatedJson = "```json\n" + JSON.stringify(existingLog, null, 2) + "\n```";
const newContent = match
    ? content.replace(jsonRegex, updatedJson)
    : content.trim() + `\n\n## Task Log\n\n${updatedJson}`;

await app.vault.modify(file, newContent);
console.log(`📝 Final update complete in ${monthNoteTitle}`);
