// ═══════════════════════════════════════════════════════════════════════════
//  archiveTasks.js  —  Meta Bind inlineJS Script
//
//  SETUP:
//
//  WHAT IT DOES:
//    • Scans "## New Incomplete Tasks" for  - [x]  (completed) and  - [-]  (cancelled) lines
//    • Parses each line back into its constituent properties
//    • Writes a ✅ or ❌ record into the project's Activity Log
//    • Removes the line from the inbox entirely
//
//  ROLLING FOLLOW-UP CHAIN:
//    A completed ("- [x]") task whose Outcome is EXACTLY "#Follow-up", or
//    "#Follow-up <number>" (no other extra text), is archived as usual, but
//    a fresh "- [ ]" copy is also spawned back into "## New Incomplete
//    Tasks" with:
//        • Outcome    → cleared
//        • Due date   → original due date + 1 day, or + <number> days if a
//                       number followed the tag (e.g. "#Follow-up 3" rolls
//                       the due date forward 3 days instead of 1)
//    The Activity Log entry for that archive gets a 🔁→📅<date> marker and is
//    the ONLY log record written for the roll — no separate creation entry,
//    to avoid duplicate noise for what is really the same recurring task.
//    The chain keeps rolling day after day until the Outcome is changed to
//    anything other than exactly "#Follow-up" / "#Follow-up <number>"
//    (including left blank), at which point that instance archives normally
//    and the chain ends. Cancelled ("- [-]") tasks never roll, regardless
//    of Outcome.
//
//  MULTIPLE PEOPLE IN REQUESTER / RESPONSIBLE:
//    processTasks.js may write these fields as several space-separated
//    tags (e.g. "#Brianna-Horton #Carter-Farley"). This script treats both
//    fields as opaque strings — it never re-parses or re-resolves them —
//    so multi-person values just carry straight through to the Activity
//    Log and any rolled-forward clone without any change needed here.
//
//  REFERENCE LINK:
//    processTasks.js may write a "(reference:: [[Note Name]] )" field — an
//    Obsidian wikilink to supporting material. This script carries it
//    through unchanged into the Activity Log entry and, for rolling
//    follow-ups, into the rolled-forward clone too. Note the value is
//    captured with a bracket-tolerant regex (stops only at ")", not "]"),
//    since a wikilink's own "]]" would otherwise truncate the field.
//
//  PRIORITY:
//    processTasks.js may append a Tasks-plugin priority icon
//    (🔺 ⏫ 🔼 🔽 ⏬) to the end of a task line. It is written into the
//    Activity Log as a word ("with High priority") and carried onto a
//    rolling follow-up's fresh "- [ ]" clone. The icon is located anywhere
//    in the line's tail (not just at the end), because the Tasks plugin
//    re-serializes a line when you tick it off and moves the priority icon
//    in front of ➕/📅.
//
//  ACTIVITY LOG FORMAT (readable sentences + a short date tail):
//    Completed:  At HH:mm, <Responsible> completed <Task> for <Requester>
//    Cancelled:  At HH:mm, <Responsible> cancelled <Task> for <Requester>
//                — " for <Requester>" is dropped when they're the same people
//    Then: " with <Highest…Lowest> priority" (if any)
//          ". The outcome was: <outcome>" or ". No outcome was documented"
//            — completed + #Follow-up [N] → ". Follow up is needed" (" by <date>"
//              when it rolls), preceded by ". The outcome was: <other text>" if any
//            — cancelled + #Follow-up → tag ignored, rest as it stands
//            — #Assign never delegates here → ignored; outcome = remaining
//              text (empty → "No outcome was documented")
//          " (see <reference>)." or "."
//    Rolled follow-up:  "… Follow up is needed by <new due date>."
//    Date tail:  " ➕<created> ✅<done>"  /  " ➕<created> ❌<done>"
//                plus " 🔁→📅<new due>" on a rolled follow-up
//    Names are written plain ("#Craig-Patton" → "Craig Patton"). The legacy
//    (platform:: …) field is no longer written to the log.
//    Example:
//      - At 16:20, Craig Patton completed Review drawings for Nick with High priority. The outcome was: approved (see [[Schedule]]). ➕2026-11-03 ✅2026-11-04
//
//  CANCELLED DUPLICATES:
//    A cancelled ("- [-]") task whose Outcome contains #Duplicate (set by the
//    ❌ Duplicate button in the Task Inbox query) is deleted from the inbox
//    with NO Activity Log entry, so duplicates leave no noise in the logs.
//    The check reads the Outcome bracket-aware, so "waiting on (vendor) It
//    was #Duplicate." still counts, and it runs before parsing, so the line
//    is deleted even if it wouldn't parse. Any #Follow-up in a duplicate's
//    Outcome is ignored: it is never logged and never rolls. A COMPLETED
//    ("- [x]") task tagged #Duplicate is archived normally.
//
//  CASES:
//    Case tags ("#C1234567") are archived exactly like project tags — the
//    Activity Log is looked up in a folder whose name starts with
//    "C1234567", and "C1234567 Activity Log.md" inside it.
// ═══════════════════════════════════════════════════════════════════════════

// ─────────────────────────────────────────────────────────────────────────────
//  DEBUG HELPER
//  Set DEBUG = true inside module.exports config to enable console tracing.
//  Open DevTools (Ctrl+Shift+I / Cmd+Opt+I) → Console tab to see output.
// ─────────────────────────────────────────────────────────────────────────────
let _debugOn  = false;
let _debugLog = [];

function dbg(label, value) {
    if (!_debugOn) return;
    const msg = value !== undefined
        ? `${label}: ${typeof value === 'object' ? JSON.stringify(value) : String(value)}`
        : String(label);
    _debugLog.push(msg);
}

// Executed via Meta Bind inlineJS button.
// The button loader passes 'app' as a parameter — no module.exports needed.

try {

// ── ① CONFIGURATION ───────────────────────────────────────────────────────
// Set DEBUG = true, then open DevTools Console to trace every step.
const DEBUG = false;
_debugOn  = DEBUG;
_debugLog = [];
const INBOX_FILENAME    = 'P0000000 - 1002 - Task Inbox.md';
const INCOMPLETE_HEADER = '## New Incomplete Tasks';
const DUPLICATE_TAG_RE  = /#Du[pb]licate\b/i;   // also tolerates the #Dublicate typo
// ─────────────────────────────────────────────────────────────────────────

const moment = window.moment;
const TODAY  = moment().format('YYYY-MM-DD');
const NOW    = moment().format('HH:mm');

// ── ② LOCATE INBOX ────────────────────────────────────────────────────────
const inboxFile = app.vault.getFiles().find(f => f.name === INBOX_FILENAME);
dbg('Inbox file', inboxFile ? inboxFile.path : 'NOT FOUND');
if (!inboxFile) {
    new Notice(`❌ "${INBOX_FILENAME}" not found in vault.`);
    return;
}

let content = await app.vault.read(inboxFile);

// ── ③ IDENTIFY SECTION BOUNDARIES ────────────────────────────────────────
const incIdx = content.indexOf(INCOMPLETE_HEADER);
dbg('Section boundaries', {incIdx, contentLen: content.length});

if (incIdx === -1) {
    new Notice('❌ Could not find task section header in inbox.');
    return;
}

const incStart   = incIdx + INCOMPLETE_HEADER.length;
const incSection = content.slice(incStart);   // everything after the header
dbg('Incomplete section', `${incSection.length} chars, preview: "${incSection.slice(0,120).replace(/\n/g,'⏎')}"`);

// ── ④ PARSE ALL COMPLETED / CANCELLED TASK LINES ─────────────────────────
//
//  Current format produced by processTasks.js (Dataview paren syntax):
//  - [x] #P2501909 (requester:: #Nick ) (responsible:: #Nick ) (deliverable:: CP Submittal )
//        (task:: Review drawings ) (outcome:: result text ) ➕2026-05-17 📅2026-05-18
//
//  The parser also accepts the legacy [key:: value] bracket form so that any
//  pre-existing tasks in the inbox can still be archived during the transition.
//  New log entries are always written in paren form for consistency.
//
//  Two-stage parse:
//   Stage 1 — one regex captures the fixed inline fields + checkbox/tag.
//   Stage 2 — simple .match() calls extract dates and optional fields from tail.
//
//  This tolerates: ⏳ scheduled dates, [platform:: ...] before or after ➕,
//  🆔 junk tokens, Tasks-plugin ✅/❌ completion stamps, extra whitespace, and
//  a [reference:: ...] / (reference:: ...) field whose value may itself
//  contain "[[wikilink]]" brackets (see note on the regex below).

function parseTaskLine(line) {
    // [\[(] and [\])] accept either opener/closer so both syntaxes parse:
    //   [requester:: #Nick ]   ← legacy bracket form
    //   (requester:: #Nick )   ← current paren form
    // The value class [^\])]+ excludes both closers so the capture can't
    // straddle a mismatched bracket.
    const re = /^- \[([x\-])\] (#[\w]+)\s*[\[(]requester:: ([^\])]+)[\])] [\[(]responsible:: ([^\])]+)[\])] [\[(]deliverable:: ([^\])]+)[\])] [\[(]task:: ([^\])]+)[\])](.*)$/s;
    const m = line.match(re);
    if (!m) return null;
    const [, checkChar, projectTag, req, resp, deliverable, taskDesc, tail] = m;

    const outcomeM   = tail.match(/[\[(]outcome:: ([^\])]*)[\])]/);
    const platformM  = tail.match(/[\[(]platform:: ([^\])]+)[\])]/);
    // Reference is always written in paren form (never legacy brackets) and
    // its value is a "[[Note Name]]" wikilink, which contains "]" characters
    // — so unlike the other fields above, this capture must stop only at the
    // closing ")" and NOT at "]", or it would truncate mid-wikilink.
    const referenceM = tail.match(/\(reference:: ([^)]*)\)/);
    const createdM   = tail.match(/➕\s*(\S+)/);
    const dueM       = tail.match(/📅\s*(\S+)/);
    // Priority icon — anywhere in the tail (Tasks plugin may have moved it).
    // Optional U+FE0F variation selector tolerated, normalized away.
    const priorityM  = tail.match(/(🔺|⏫|🔼|🔽|⏬)️?/u);

    if (!createdM || !dueM) return null;  // malformed line — skip

    return {
        checkChar,
        projectTag,
        req:         req.trim(),
        resp:        resp.trim(),
        deliverable: deliverable.trim(),
        taskDesc:    taskDesc.trim(),
        outcome:     outcomeM   ? outcomeM[1].trim()   : '',
        platform:    platformM  ? platformM[1].trim()  : null,
        reference:   referenceM ? referenceM[1].trim() : '',
        createdDate: createdM[1],
        dueDate:     dueM[1],
        priority:    priorityM  ? priorityM[1]         : '',   // rolled clones only — never logged
    };
}

// Split section into individual lines and parse each completed/cancelled one
const incLines   = incSection.split('\n');

// Cancelled duplicates are set aside first: deleted below, never logged or rolled.
const isCancelledDuplicate = l =>
    l.trim().startsWith('- [-]') && DUPLICATE_TAG_RE.test(fieldValue(l, 'outcome'));
const duplicateCount = incLines.filter(isCancelledDuplicate).length;
dbg('Cancelled duplicates to delete', duplicateCount);

const matches    = incLines
    .filter(l => !isCancelledDuplicate(l))
    .map(l => ({ line: l, parsed: parseTaskLine(l) }))
    .filter(({ line, parsed }) => {
        const t = line.trim();
        return (t.startsWith('- [x]') || t.startsWith('- [-]')) && parsed !== null;
    });

dbg('Parsed task matches found', matches.length);

if (!matches.length && !duplicateCount) {
    dbg('No matches — checking for any - [x] or - [-] lines in section');
    const rawChecked = (incSection.match(/^- \[[x\-]\]/gm) || []).length;
    dbg('Raw - [x] / - [-] count in section', rawChecked);
    new Notice('ℹ️  No completed or cancelled tasks found.');
    return;
}

// ── ⑤ LOG COMPLETION ENTRIES + COLLECT LINES ─────────────────────────────
let archivedCount = 0;
let rolledCount   = 0;
const rolledLines = [];   // freshly-rolled "- [ ]" lines → re-inserted under ## New Incomplete Tasks

for (const { line, parsed } of matches) {
    dbg(`Match ${archivedCount+1}`, line.slice(0, 100));
    const { checkChar, projectTag, req, resp, deliverable, taskDesc,
            outcome, platform, reference, createdDate, dueDate, priority } = parsed;

    const isCancelled = checkChar === '-';
    const statusMark  = isCancelled ? '❌' : '✅';
    dbg('  Parsed', {projectTag, req, resp, deliverable, taskDesc: taskDesc.slice(0,40), isCancelled});

    // ── Rolling follow-up chain ────────────────────────────────────────────
    // A completed (not cancelled) task whose Outcome is EXACTLY "#Follow-up"
    // — or "#Follow-up <number>", nothing else appended — rolls forward
    // instead of just terminating: it's still archived normally below, but a
    // fresh "- [ ]" copy is spawned with its due date pushed out (1 day by
    // default, or <number> days if given) and its Outcome cleared, ready for
    // the next day's outcome. The chain keeps rolling until someone changes
    // the Outcome to anything else (including leaving it blank), which lets
    // that instance archive normally with no further roll.
    // Deliberate exact-match (not .includes()) — this is a *continuation*
    // signal, not a one-time tag, so partial/annotated outcomes don't chain.
    const rollMatch = outcome.trim().match(/^#Follow-up(?:\s+(\d+))?$/i);
    const isRollingFollowUp = !isCancelled && rollMatch !== null;
    const rollOffsetDays = rollMatch && rollMatch[1] ? parseInt(rollMatch[1], 10) : 1;
    const newDueDate = isRollingFollowUp
        ? moment(dueDate, 'YYYY-MM-DD').add(rollOffsetDays, 'days').format('YYYY-MM-DD')
        : null;

    // Build the Activity Log entry — ✅ for completed, ❌ for cancelled.
    // Emit paren form only, matching processTasks.js convention (trailing space
    // before each ) keeps the paren out of any value tag). A rolled entry gets
    // a 🔁 marker pointing at the new due date so the chain is traceable from
    // the log alone — this is the ONLY record written for the roll; no
    // separate creation entry is added, to avoid a duplicate noise entry for
    // what is really the same recurring task continuing.
    // Readable sentence + date tail — see ACTIVITY LOG FORMAT in the header.
    const sentence = buildLogSentence({
        kind: isCancelled ? 'cancelled' : 'completed',
        time: NOW, req, resp, task: taskDesc,
        priorityIcon: priority, outcome, reference,
        followUpDue: isRollingFollowUp ? newDueDate : '',   // "Follow up is needed by <date>"
    });
    const rollTail     = isRollingFollowUp ? ` 🔁→📅${newDueDate}` : '';
    const logEntry =
        `        - ${sentence}` +
        ` ➕${createdDate} ${statusMark}${TODAY}` +
        rollTail;

    dbg('  Log entry', logEntry.slice(0, 120));
    await logCompletionEntry(app, projectTag, deliverable, logEntry, TODAY);
    archivedCount++;

    if (isRollingFollowUp) {
        const rolledLine =
            `- [ ] ${projectTag} ` +
            `(requester:: ${req} ) ` +
            `(responsible:: ${resp} ) ` +
            `(deliverable:: ${deliverable} ) ` +
            `(task:: ${taskDesc} ) ` +
            `(outcome::  ) ` +
            `(reference:: ${reference} ) ` +
            `➕${TODAY} 📅${newDueDate}` +
            (priority ? ` ${priority}` : '');   // keep the chain's priority, at the end
        rolledLines.push(rolledLine);
        rolledCount++;
        dbg('  Rolled forward', rolledLine.slice(0, 120));
    }
}

// ── ⑥ REBUILD INBOX CONTENT ───────────────────────────────────────────────
dbg('Rebuild', `removing ${archivedCount} task(s) from inbox, re-inserting ${rolledCount} rolled follow-up(s)`);
// Remove all checked/cancelled lines — they are now in the Activity Log
// (cancelled duplicates are removed here too, without a log entry)
const remaining = incLines.filter(l => {
    const t = l.trim();
    return !t.startsWith('- [x]') && !t.startsWith('- [-]');
}).join('\n');

// Rolled follow-ups are re-inserted immediately under the header — same
// injection point processTasks.js uses for newly captured incomplete tasks —
// followed by whatever incomplete tasks remained.
const newContent = content.slice(0, incStart)
    + (rolledLines.length ? '\n' + rolledLines.join('\n') : '')
    + remaining;

await app.vault.modify(inboxFile, newContent);
dbg('Inbox rebuild complete', `new length ${newContent.length} chars`);

// ── DEBUG FILE WRITE ──────────────────────────────────────────────────────
if (DEBUG && _debugLog.length) {
    const moment    = window.moment;
    const debugPath = inboxFile.parent.path + '/Task Inbox Debug.md';
    const header    = `# archiveTasks — Debug Log\nRun: ${TODAY} ${NOW}\n\n`;
    const body      = _debugLog.map((l, i) => `${String(i+1).padStart(3,'0')}  ${l}`).join('\n');
    const debugFile = app.vault.getAbstractFileByPath(debugPath);
    if (debugFile) { await app.vault.modify(debugFile, header + body + '\n'); }
    else           { await app.vault.create(debugPath, header + body + '\n'); }
    new Notice(`🐛 Debug log → "${debugPath}"`, 8000);
}

const completedCount = matches.filter(({ parsed }) => parsed.checkChar === 'x').length;
const cancelledCount = matches.filter(({ parsed }) => parsed.checkChar === '-').length;
const noticeParts = [];
if (completedCount) noticeParts.push(`✅ ${completedCount} completed`);
if (cancelledCount) noticeParts.push(`❌ ${cancelledCount} cancelled`);
if (rolledCount)    noticeParts.push(`🔁 ${rolledCount} rolled forward`);
const noticeLines = [];
if (noticeParts.length) noticeLines.push(`${noticeParts.join('  ·  ')} — logged to Activity Log.`);
if (duplicateCount)     noticeLines.push(`🗑️ ${duplicateCount} duplicate${duplicateCount === 1 ? '' : 's'} deleted, not logged.`);
new Notice(`📦 ${noticeLines.join('\n')}`, 6000);

} catch(e) {
    new Notice(`❌ archiveTasks error: ${e.message}`, 10000);
    console.error('archiveTasks.js error:', e);
}



// ═══════════════════════════════════════════════════════════════════════════
//  HELPER FUNCTIONS
// ═══════════════════════════════════════════════════════════════════════════

function sleep(ms) { return new Promise(r => setTimeout(r, ms)); }

// Value of one inline field on a task line, (key:: v) or [key:: v].
// Counts nested brackets, so "(outcome:: waiting on (vendor) It was #Duplicate. )"
// returns the whole value rather than stopping at the first ")".
function fieldValue(line, key) {
    const m = new RegExp(`[\\(\\[]\\s*${key}::`, 'i').exec(line);
    if (!m) return '';
    const open = line[m.index], close = open === '(' ? ')' : ']';
    let depth = 1, i = m.index + m[0].length;
    const start = i;
    for (; i < line.length; i++) {
        if (line[i] === open) depth++;
        else if (line[i] === close && --depth === 0) break;
    }
    return line.slice(start, i).trim();
}

// ═══ Activity Log sentence builder ════════════════════════════════════════
//  Mirrored from processTasks.js — keep the two copies identical.
//  (Lookup tables live inside functions: this section sits AFTER the main
//   try-block, so a top-level const here would still be uninitialized when
//   the main code calls these helpers. Function declarations are hoisted.)
// ───────────────────────────────────────────────────────────────────────────
function priorityName(icon) {
    return { '🔺': 'Highest', '⏫': 'High', '🔼': 'Medium', '🔽': 'Low', '⏬': 'Lowest' }[icon] || '';
}

// "#Craig-Patton #Carter-Farley #Nick" → "Craig Patton, Carter Farley and Nick"
function tagsToNames(tagStr) {
    const names = String(tagStr || '').split(/\s+/).filter(Boolean)
        .map(t => t.replace(/^#/, '').replace(/[-_]+/g, ' ').trim())
        .filter(Boolean);
    if (names.length === 0) return 'Someone';
    if (names.length === 1) return names[0];
    return names.slice(0, -1).join(', ') + ' and ' + names[names.length - 1];
}

// Same set of people, ignoring order/case ("#Nick" vs "#nick")
function samePeople(a, b) {
    const norm = s => String(s || '').toLowerCase().split(/\s+/).filter(Boolean).sort().join(' ');
    return norm(a) !== '' && norm(a) === norm(b);
}

// Trim whitespace and any trailing periods so we never emit ".."
function trimPeriods(s) {
    return String(s || '').trim().replace(/[.\s]+$/, '');
}

//  kind: 'created' | 'completed' | 'cancelled'
//  Returns the sentence only (no bullet indent, no date tail).
function buildLogSentence({ kind, time, req, resp, task, due = '', priorityIcon = '', outcome = '', reference = '', delegatedTo = null, followUpNote = false, followUpDue = '' }) {
    const requester   = tagsToNames(req);
    const responsible = tagsToNames(resp);
    const self        = samePeople(req, resp);
    const what        = trimPeriods(task);

    let core;
    if (kind === 'created') {
        core = self
            ? `At ${time}, ${responsible} planned to ${what} by ${due}`
            : `At ${time}, ${requester} asked ${responsible} to ${what} by ${due}`;
    } else {
        const verb = kind === 'cancelled' ? 'cancelled' : 'completed';
        core = `At ${time}, ${responsible} ${verb} ${what}` + (self ? '' : ` for ${requester}`);
    }

    const pName = priorityName(priorityIcon);
    const first = core + (pName ? ` with ${pName} priority` : '');

    // ── Outcome → zero or more follow-on sentences ─────────────────────
    //  • delegatedTo set (open task whose #Assign spawned a clone):
    //        "The task was delegated to <names>" — raw outcome not echoed.
    //  • #Assign that did NOT delegate (completed/cancelled task, Nick in
    //    neither Requester nor Responsible, or names unresolved): the
    //    "#Assign names [N]" command is ignored; whatever text remains is
    //    the outcome, and if nothing remains the outcome counts as EMPTY.
    //  • #Follow-up [N] is never echoed (tag and day count removed):
    //        completed  → "Follow up is needed" (+ " by <date>" when a
    //                     follow-up task was spawned / rolled), preceded by
    //                     "The outcome was: <rest>" if other text remains
    //        created / cancelled → tag ignored; the rest reads as it stands
    //  • followUpNote: forces "Follow up is needed" (the delegated person's
    //    copy of an #Assign task).
    //  • Empty outcome → "No outcome was documented" on completed /
    //    cancelled entries (unless a follow-up note is written); nothing on
    //    created entries.
    const ASSIGN_RE   = /#Assign(?:\s+(?:#\S+|[A-Za-z][A-Za-z'-]*))+(?:\s+\d+)?/gi;
    const FOLLOWUP_RE = /#Follow-up(?:\s+\d+)?/gi;
    const squash      = s => trimPeriods(s.replace(/\s+/g, ' '));

    const sentences = [];
    if (delegatedTo) {
        sentences.push(`The task was delegated to ${tagsToNames(delegatedTo)}`);
    } else {
        let out = trimPeriods(outcome);
        out = squash(out.replace(ASSIGN_RE, ' '));                // non-delegating #Assign → ignored
        let followUpNeeded = !!followUpNote;
        const hadFollowUp  = out.replace(FOLLOWUP_RE, '\u0000') !== out;
        if (hadFollowUp) {
            out = squash(out.replace(FOLLOWUP_RE, ' '));            // tag never echoed
            if (kind === 'completed') followUpNeeded = true;        // only completed tasks need follow-up
        }
        if (out)                                     sentences.push(`The outcome was: ${out}`);
        else if (kind !== 'created' && !followUpNeeded) sentences.push('No outcome was documented');
        if (followUpNeeded) sentences.push(followUpDue ? `Follow up is needed by ${followUpDue}` : 'Follow up is needed');
    }

    const refPart = String(reference || '').trim() ? ` (see ${String(reference).trim()}).` : '.';

    return sentences.length
        ? `${first}. ${sentences.join('. ')}${refPart}`
        : `${first}${refPart}`;
}

// ── Write a completion entry into <projectTag> Activity Log.md ───────────
async function logCompletionEntry(app, projectTag, deliverable, entry, today) {
    const tagNoHash = projectTag.replace(/^#/, '');   // #P2501909  →  P2501909
    dbg('logCompletionEntry', {tagNoHash, deliverable});
    const all       = app.vault.getAllLoadedFiles();
    const folder    = all.find(f => f.children !== undefined && f.name.startsWith(tagNoHash));

    dbg('logCompletionEntry: searching folder', tagNoHash);
    if (!folder) {
        dbg('logCompletionEntry: folder NOT FOUND', tagNoHash);
        new Notice(`⚠️  Folder for ${tagNoHash} not found — completion log skipped.`);
        return;
    }

    dbg('logCompletionEntry: folder found', folder.path);
    const logName = `${tagNoHash} Activity Log.md`;
    const logFile = all.find(f => f.children === undefined && f.name === logName);

    dbg('logCompletionEntry: looking for log', logName);
    if (!logFile) {
        dbg('logCompletionEntry: log file NOT FOUND', logName);
        new Notice(`⚠️  Activity Log for ${tagNoHash} not found — completion log skipped.`);
        return;
    }

    dbg('logCompletionEntry: log file found', logFile.path);
    await insertUnderDeliverable(app, logFile, today, deliverable, entry);
}

// ── Core algorithm: find/create date block → deliverable → append entry ──
//
//  Mirrors the same function in processTasks.js so both scripts share
//  the same insertion logic and Activity Log structure.
//
async function insertUnderDeliverable(app, logFile, dateStr, deliverable, entry) {
    let log = await app.vault.read(logFile);

    const dateMarker  = `- ${dateStr}`;
    const delivMarker = `    - ${deliverable}`;

    dbg('insertUnderDeliverable', {dateMarker, delivMarker, entryLen: entry.length});
    // ── Case A: date block does not yet exist ─────────────────────────────────
    if (!log.includes(dateMarker)) {
        dbg('  Case A: new date block');
        log += `\n${dateMarker}\n${delivMarker}\n${entry}\n`;
        await app.vault.modify(logFile, log);
        return;
    }

    // ── Locate the date block boundaries ─────────────────────────────────────
    const datePos  = log.indexOf(dateMarker);
    const after    = datePos + dateMarker.length;
    const rest     = log.slice(after);
    const nextDate = rest.search(/\n- \d{4}-\d{2}-\d{2}/);
    const blockEnd = nextDate === -1 ? log.length : after + nextDate;

    dbg('  date block found', {datePos, blockEnd});
    // ── Case B: deliverable does not yet exist in this date block ─────────────
    if (!log.slice(datePos, blockEnd).includes(delivMarker)) {
        dbg('  Case B: new deliverable');
        log = log.slice(0, blockEnd) + `\n${delivMarker}\n${entry}` + log.slice(blockEnd);
        await app.vault.modify(logFile, log);
        return;
    }

    // ── Case C: deliverable exists — append after its last task entry ─────────
    dbg('  Case C: appending to existing deliverable');
    const delivPos   = log.indexOf(delivMarker, datePos);
    const afterDeliv = delivPos + delivMarker.length;
    const delivBlock = log.slice(afterDeliv, blockEnd);

    const taskMatches = [...delivBlock.matchAll(/\n        - [^\n]*/g)];
    const insertPos   = taskMatches.length
        ? afterDeliv + taskMatches[taskMatches.length - 1].index + taskMatches[taskMatches.length - 1][0].length
        : afterDeliv;

    log = log.slice(0, insertPos) + '\n' + entry + log.slice(insertPos);
    await app.vault.modify(logFile, log);
}
