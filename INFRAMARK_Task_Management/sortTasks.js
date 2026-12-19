/**
 * sortTasks.js
 * Sorts all tasks under the "New Incomplete Tasks" header in the CURRENT note by:
 *   1. Project ID   (#P2501909, or a case #C1234567 — also tolerates a missing '#',
 *                    e.g. "P0000000"). Plain alphabetical on the tag, so cases
 *                    (C…) group together ahead of projects (P…).
 *   2. deliverable  (deliverable:: ...) or [deliverable:: ...] inline field, case-insensitive
 *   3. Due date     (📅YYYY-MM-DD)
 * Tasks missing a field sort to the bottom of their group.
 *
 * Triggered from a Meta Bind inlineJS button (same pattern as processTasks.js / archiveTasks.js).
 * Expects `app` to be passed in by the button wrapper.
 */

const HEADER_TEXT = 'New Incomplete Tasks';
const LAST = '\uFFFF'; // sorts after everything → missing fields go last

const file = app.workspace.getActiveFile();
if (!file) {
    new Notice('❌ No active note', 5000);
    return;
}

const content = await app.vault.read(file);
const lines = content.split('\n');

// ── 1. Locate the section ────────────────────────────────────────────────
const headerRe = new RegExp('^(#{1,6})\\s+' + HEADER_TEXT + '\\s*$');
let headerIdx = -1;
let headerLevel = 0;

for (let i = 0; i < lines.length; i++) {
    const m = lines[i].match(headerRe);
    if (m) {
        headerIdx = i;
        headerLevel = m[1].length;
        break;
    }
}

if (headerIdx === -1) {
    new Notice(`❌ Header "${HEADER_TEXT}" not found in this note`, 7000);
    return;
}

// Section ends at the next header of the same or higher level, or EOF
let sectionEnd = lines.length;
for (let i = headerIdx + 1; i < lines.length; i++) {
    const m = lines[i].match(/^(#{1,6})\s/);
    if (m && m[1].length <= headerLevel) {
        sectionEnd = i;
        break;
    }
}

// ── 2. Split section into task lines and everything else ────────────────
const section = lines.slice(headerIdx + 1, sectionEnd);
const taskRe = /^\s*- \[ \]\s/;       // open tasks only
const otherTaskRe = /^\s*- \[.\]\s/;  // completed / cancelled tasks — keep but don't sort

const openTasks = [];
const keptLines = [];   // non-task content + completed/cancelled tasks, kept in place at top

for (const line of section) {
    if (taskRe.test(line)) {
        openTasks.push(line);
    } else if (otherTaskRe.test(line) || line.trim() !== '') {
        keptLines.push(line);
    }
    // blank lines are dropped — the sorted block is written contiguously
}

if (openTasks.length === 0) {
    new Notice('ℹ️ No open tasks found under the header', 5000);
    return;
}

// ── 3. Sort keys ─────────────────────────────────────────────────────────
function sortKey(line) {
    // Project ID: "#P2501909" or bare "P0000000"; case: "#C1234567"
    const projM = line.match(/(?:^|\s)#?([PC]\d+)\b/);
    const project = projM ? projM[1] : LAST;

    // Deliverable inline field — accept both syntaxes:
    //   (deliverable:: value )   ← current (Dataview parens, key hidden in Reading view)
    //   [deliverable:: value ]   ← legacy bracket form
    // Try parens first, fall back to brackets.
    const delivM = line.match(/\(deliverable::\s*([^)]*)\)/i)
                || line.match(/\[deliverable::\s*([^\]]*)\]/i);
    const deliverable = delivM && delivM[1].trim()
        ? delivM[1].trim().toLowerCase()
        : LAST;

    // Due date (Tasks plugin emoji)
    const dueM = line.match(/📅\s*(\d{4}-\d{2}-\d{2})/);
    const due = dueM ? dueM[1] : LAST;

    return { project, deliverable, due };
}

openTasks.sort((a, b) => {
    const ka = sortKey(a);
    const kb = sortKey(b);
    return ka.project.localeCompare(kb.project)
        || ka.deliverable.localeCompare(kb.deliverable)
        || ka.due.localeCompare(kb.due); // ISO dates compare correctly as strings
});

// ── 4. Rebuild the file ──────────────────────────────────────────────────
const newSection = [...keptLines, ...openTasks];
const rebuilt = [
    ...lines.slice(0, headerIdx + 1),
    ...newSection,
    ...lines.slice(sectionEnd)
].join('\n');

await app.vault.modify(file, rebuilt);
new Notice(`✅ Sorted ${openTasks.length} tasks by Project → Deliverable → Due date`, 5000);
