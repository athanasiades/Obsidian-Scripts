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


---
    taskCategories:
SelfCare:
- '(path includes "Family" AND tags include "#1Morning")'
    - '(filename includes "Tracker" AND tags include "#1Morning")'
Chores:
- '(path includes "Family")'
---

    ```tracker
searchType: json
json:
  path: Monthly/04 - April.md
  codeBlock: true
  fields:
    - key: completed.total
      name: Completed
    - key: cancelled.total
      name: Cancelled
    - key: pending.total
      name: Pending
    - key: inProgress.total
      name: In Progress
chart:
  type: line
  xAxisLabel: Date
  yAxisLabel: Task Count
  showLegend: true
  legendPosition: right
line:
  smooth: false
  width: 2
```
        ```tracker
searchType: json
json:
  paths:
    - Monthly/01 - January.md
    - Monthly/02 - February.md
    - Monthly/03 - March.md
    - Monthly/04 - April.md
  codeBlock: true
  fields:
    - key: completed.byCategory
      name: Completed - January
      filter: file.name = "01 - January"
    - key: pending.byCategory
      name: Pending - January
      filter: file.name = "01 - January"
    - key: completed.byCategory
      name: Completed - February
      filter: file.name = "02 - February"
    - key: pending.byCategory
      name: Pending - February
      filter: file.name = "02 - February"
    - key: completed.byCategory
      name: Completed - March
      filter: file.name = "03 - March"
    - key: pending.byCategory
      name: Pending - March
      filter: file.name = "03 - March"
    - key: completed.byCategory
      name: Completed - April
      filter: file.name = "04 - April"
    - key: pending.byCategory
      name: Pending - April
      filter: file.name = "04 - April"
chart:
  type: bar
  xAxisLabel: Task Category
  yAxisLabel: Task Count
  showLegend: true
  stacked: false
bar:
  barWidth: 20
```

