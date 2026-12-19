// ─── CONFIG ──────────────────────────────────────────────────────────────────
const MAX_WEEKS = 12;
const DECIMAL_PLACES = 2;
const NOTE_SEPARATOR = ", ";
// ─────────────────────────────────────────────────────────────────────────────

const DAY_LABELS = ["Sat","Sun","Mon","Tue","Wed","Thu","Fri"];

function weekSaturday(date) {
    const d = new Date(date);
    d.setHours(0, 0, 0, 0);
    const offset = (d.getDay() + 1) % 7;
    d.setDate(d.getDate() - offset);
    return d;
}

function localIsoDate(d) {
    return `${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}-${String(d.getDate()).padStart(2,'0')}`;
}

function colIndex(date) { return (date.getDay() + 1) % 7; }

// Tidy a note for a markdown table cell and for pasting into a timesheet
function cleanNote(s) {
    return (s || "")
        .replace(/\s+/g, " ")      // collapse newlines/extra spaces
        .trim()
        .replace(/[.;,]+$/, "")    // drop trailing punctuation
        .replace(/\|/g, "\\|");    // don't break the table
}

function collectLeaves(entries, out = []) {
    if (!entries) return out;
    for (const e of entries) {
        if (e.subEntries && e.subEntries.length > 0) {
            collectLeaves(e.subEntries, out);
        } else if (e.startTime && e.endTime) {
            const start = new Date(e.startTime);
            const end   = new Date(e.endTime);
            if (!isNaN(start) && !isNaN(end) && end > start) {
                out.push({
                    name:  (e.name || "Unknown").trim(),
                    date:  start,
                    hours: (end - start) / 3_600_000,
                    note:  cleanNote(e.notes)
                });
            }
        }
    }
    return out;
}

// Same block detection the Timekeep plugin uses: a line starting with
// ```timekeep, up to the next line that is just ```
function extractTimekeepBlocks(text) {
    const lines = text.replace(/\r/g, "").split("\n");
    const blocks = [];
    for (let i = 0; i < lines.length; i++) {
        if (!lines[i].trim().startsWith("```timekeep")) continue;
        let end = -1;
        for (let j = i + 1; j < lines.length; j++) {
            if (lines[j].trim() === "```") { end = j; break; }
        }
        if (end === -1) continue;
        try { blocks.push(JSON.parse(lines.slice(i + 1, end).join("\n"))); } catch { }
        i = end;
    }
    return blocks;
}

// ── Gather data ───────────────────────────────────────────────────────────────
// weekMap[weekKey][project] = { hours: [7 numbers], notes: [7 arrays of {t, text}] }
const weekMap = {};

const file = dv.current().file;
const raw  = await dv.io.load(file.path);

let blocks;
if (file.path.endsWith(".timekeep")) {
    try { blocks = [JSON.parse(raw)]; } catch { blocks = []; }
} else {
    blocks = extractTimekeepBlocks(raw);
}

for (const data of blocks) {
    for (const { name, date, hours, note } of collectLeaves(data.entries)) {
        const localDate = new Date(date.getFullYear(), date.getMonth(), date.getDate());
        const weekKey   = localIsoDate(weekSaturday(localDate));
        const col       = colIndex(localDate);

        if (!weekMap[weekKey]) weekMap[weekKey] = {};
        if (!weekMap[weekKey][name]) {
            weekMap[weekKey][name] = {
                hours: new Array(7).fill(0),
                notes: Array.from({ length: 7 }, () => [])
            };
        }
        const cell = weekMap[weekKey][name];
        cell.hours[col] += hours;
        if (note) cell.notes[col].push({ t: date.getTime(), text: note });
    }
}

// ── Render ────────────────────────────────────────────────────────────────────
let sortedWeeks = Object.keys(weekMap).sort().reverse();
if (MAX_WEEKS > 0) sortedWeeks = sortedWeeks.slice(0, MAX_WEEKS);

if (!sortedWeeks.length) {
    dv.paragraph("No timekeep entries found.");
}

for (const weekKey of sortedWeeks) {
    const satDate = new Date(weekKey + "T00:00:00");
    const friDate = new Date(satDate);
    friDate.setDate(friDate.getDate() + 6);

    dv.header(3, `Week of ${satDate.toLocaleDateString("en-US",{month:"short",day:"numeric"})} – ${friDate.toLocaleDateString("en-US",{month:"short",day:"numeric",year:"numeric"})}`);

    const headers = ["Project"];
    for (let i = 0; i < 7; i++) {
        const d = new Date(satDate);
        d.setDate(d.getDate() + i);
        headers.push(`${DAY_LABELS[i]} ${d.getMonth()+1}/${d.getDate()}`);
    }
    headers.push("Total");

    const projects  = Object.keys(weekMap[weekKey]).sort();
    const colTotals = new Array(7).fill(0);
    const rows      = [];

    for (const proj of projects) {
        const hours    = weekMap[weekKey][proj].hours;
        const rowTotal = hours.reduce((a, b) => a + b, 0);
        for (let i = 0; i < 7; i++) colTotals[i] += hours[i];
        rows.push([
            proj,
            ...hours.map(h => h > 0 ? h.toFixed(DECIMAL_PLACES) : "—"),
            `**${rowTotal.toFixed(DECIMAL_PLACES)}**`
        ]);
    }

    const grandTotal = colTotals.reduce((a, b) => a + b, 0);
    rows.push([
        "**Total**",
        ...colTotals.map(h => h > 0 ? `**${h.toFixed(DECIMAL_PLACES)}**` : "—"),
        `**${grandTotal.toFixed(DECIMAL_PLACES)}**`
    ]);

    dv.table(headers, rows);

    // ── Notes table: one row per project per day, notes comma-joined ──
    const noteRows = [];
    for (let i = 0; i < 7; i++) {
        for (const proj of projects) {
            const cell = weekMap[weekKey][proj];
            if (cell.hours[i] <= 0) continue;

            const texts  = cell.notes[i].sort((a, b) => a.t - b.t).map(n => n.text);
            const unique = [...new Set(texts)];   // drop exact duplicates

            noteRows.push([
                headers[i + 1],
                proj,
                cell.hours[i].toFixed(DECIMAL_PLACES),
                unique.join(NOTE_SEPARATOR)
            ]);
        }
    }

    if (noteRows.length) {
        dv.table(["Day", "Project", "Hours", "Notes"], noteRows);
    }
}
