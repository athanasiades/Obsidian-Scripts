// ═══════════════════════════════════════════════════════════════════════════
//  processTasks.js  —  Meta Bind inlineJS Script
//
//  USAGE:
//    3. Update PLATFORM_MAP below with your real SharePoint / Wrike URLs
//       to a root-relative path (e.g. "INFRAMARK/Task Inbox.md")
//
//  INPUT FORMAT (one row per line, 6 to 9 tokens separated by //):
//    ProjectIDs // Requester // Responsible // Deliverable // Task // DateOffset [// Priority] [// Outcome [// Reference]]
//    Before processing, the original capture text is copied to the clipboard.
//    Rows that cannot be processed are returned to the capture field; missing
//    tokens are marked MISSING and ambiguous people are marked AMBIGUOUS.
//
//    Priority is OPTIONAL — a single digit 0–5 right after DateOffset. See
//    PRIORITY below.
//
//    Outcome is OPTIONAL. If omitted, the (outcome:: ) field is written
//    empty. If present, the (outcome:: <value> ) field carries its value.
//
//    Reference is OPTIONAL — a link to supporting material for the task. If
//    you want a Reference but no Outcome, leave the Outcome token blank (two
//    consecutive "//"). See REFERENCE LINK below.
//
//  PROJECTS & CASES:
//    Each comma-separated ProjectID resolves to a tag:
//        • Numeric shorthand ("1909")  → PLATFORM_MAP TAG, or "#P" + digits
//          if the shorthand isn't in the map.
//        • A case — "C" + EXACTLY 7 digits ("C1234567", "c1234567" or
//          "#C1234567")  → "#C1234567". Cases are handled exactly like
//          projects everywhere else (Activity Log folder lookup, clones,
//          sorting, archiving); only the tag format differs. A "C" ID that
//          isn't 7 digits is rejected and the whole line goes back to the
//          capture field for fixing.
//
//  PRIORITY:
//    The 7th token is read as Priority ONLY when it is a single digit;
//    anything else in that position is treated as the Outcome, so existing
//    6/7/8-token lines keep working unchanged. Mapping (Tasks plugin icons):
//        0 = Normal   → no icon
//        1 = Highest  → 🔺
//        2 = High     → ⏫
//        3 = Medium   → 🔼
//        4 = Low      → 🔽
//        5 = Lowest   → ⏬
//    The icon is appended at the very end of the task line (after 📅date).
//    A single digit 6–9 in that position is rejected as an invalid Priority
//    (line returned to the capture field) rather than silently becoming the
//    Outcome. Consequence: an Outcome that is literally one bare digit can't
//    be entered in the 7th position — write it in words, or add a 0
//    Priority in front of it.
//    Follow-up and Assign auto-clones inherit it. In the Activity Log it is
//    written as a word ("with High priority") — see ACTIVITY LOG FORMAT.
//
//  ACTIVITY LOG FORMAT (readable sentences + a short date tail):
//    Created:    At HH:mm, <Requester> asked <Responsible> to <Task> by <due>
//                — or, when Requester and Responsible are the same people:
//                At HH:mm, <Responsible> planned to <Task> by <due>
//    Completed:  At HH:mm, <Responsible> completed <Task> for <Requester>
//                — " for <Requester>" is dropped when they're the same people
//    Then, in order:
//      • Priority  → " with <Highest|High|Medium|Low|Lowest> priority" (none if Normal)
//      • Outcome   → ". The outcome was: <outcome>"
//                    or ". No outcome was documented" — completed entries only;
//                    created entries mention an outcome only when one exists.
//                    Special cases:
//                      #Assign that spawned a clone → ". The task was delegated to <names>"
//                      #Assign that did nothing     → ignored; outcome = remaining text
//                                                     (empty if none)
//                      completed + #Follow-up [N]   → ". Follow up is needed by <clone due>",
//                                                     preceded by ". The outcome was: <other
//                                                     text>" if any
//                      open + #Follow-up            → tag ignored, rest as it stands
//                      delegated person's copy      → ". Follow up is needed"
//      • Reference → " (see <reference>)." or just "."
//    Names are written plain: "#Craig-Patton #Carter-Farley" → "Craig Patton
//    and Carter Farley". Trailing periods typed at the end of the Task or
//    Outcome are trimmed so sentences never end in "..".
//    Date tail (kept for activityLogDaily.js / searches):
//      created → " ➕<created>"      completed → " ➕<created> ✅<done>"
//    Example:
//      - At 14:05, Nick asked Craig Patton to Review drawings by 2026-11-05 with High priority (see [[Schedule]]). ➕2026-11-03
//
//  TOKENIZING & URLS:
//    Tokens are split on "//" — but that's also the scheme separator in any
//    URL ("https://…", "obsidian://…"). Before splitting, every "://" is
//    protected and restored afterward, so a URL in the Reference token
//    never gets sliced into extra tokens or miscounted.
//
//  INLINE FIELD SYNTAX:
//    Fields use Dataview parenthesis syntax — (key:: value) — so Obsidian
//    hides the key in Reading view and shows only the value. The Activity Log
//    entries use the same syntax for consistency.
//
//  AUTO-TAGS IN TASK DESCRIPTION:
//    Any bare "PO" + 7 digits (e.g. PO1234567) or "SO" + 5 digits (e.g. SO12345)
//    is automatically converted to a hashtag (#PO1234567 / #SO12345) so it
//    becomes searchable as an Obsidian tag. Already-prefixed occurrences are
//    left untouched.
//
//  MULTIPLE PEOPLE IN REQUESTER / RESPONSIBLE:
//    Either field can hold more than one person, space-separated, e.g.
//    "bhorton cfar" → "#Brianna-Horton #Carter-Farley". Each space-separated
//    token is resolved independently using the normal shorthand rules —
//    tokens that already start with "#" pass through unchanged, everything
//    else is resolved against vault tags. If ANY token fails to resolve, the
//    whole line is skipped (same failure behavior as a single bad name).
//
//  REFERENCE LINK:
//    The optional 8th token is a link to supporting material — a meeting
//    note, a schedule, an emailed .msg file, an external web page, etc.
//    It's normalized so it renders as a clickable link, not raw/encoded
//    text, both on the task line and wherever it's carried into the
//    Activity Log:
//        • An "obsidian://open?...&file=<encoded path>" deep link (e.g. the
//          one you get from Obsidian's "Copy Obsidian URL") → the file's
//          basename is extracted, the ".md" extension is stripped for notes
//          (kept for attachments like ".msg" or ".pdf" since Obsidian needs
//          it to resolve those), and it's wrapped as an Obsidian wikilink:
//          "[[Note Name]]".
//        • An ordinary web URL ("https://…" or "http://…") is left as a
//          bare link — NOT wikilink-wrapped. "[[…]]" means "a note in
//          THIS vault titled exactly this"; wrapping an external URL that
//          way would make Obsidian try (and fail) to resolve it internally,
//          showing a broken/red link. Obsidian auto-linkifies bare URLs, so
//          it still renders clickable.
//        • Already-bracketed text ("[[Note Name]]") or an already-built
//          markdown link ("[Label](url)") passes through unchanged.
//        • Any other plain text is wrapped as a wikilink: "Note Name" →
//          "[[Note Name]]".
//    Follow-up and Assign auto-clones (below) carry the same reference
//    forward, since they're continuations of the same underlying task.
//
//  FOLLOW-UP AUTO-CLONE:
//    When Outcome contains the tag "#Follow-up" AND DateOffset is "x", the
//    task is processed as completed (as normal) AND a second task is created
//    with:
//        • Outcome  → empty
//        • DateOffset → 1 (due tomorrow), UNLESS a number immediately
//          follows the tag (e.g. "#Follow-up 3"), in which case that number
//          of days is used instead.
//        • Task Description → "#Follow-up " prepended
//    This gives you a next-day (or N-day) reminder to follow up.
//
//  ASSIGN AUTO-CLONE:
//    When a task is OPEN (DateOffset ≠ "x"), #Nick appears in the Requester
//    and/or Responsible (blank fields default to #Nick), AND Outcome contains
//    "#Assign <shorthand> [<shorthand> ...] [<number>]", the task is
//    processed as normal AND a second task is created — a copy reassigning
//    the work to whoever the shorthand(s) resolve to:
//        • Requester   → #Nick
//        • Responsible → all the shorthand/tag tokens right after "#Assign",
//                         resolved the same way as Requester/Responsible
//                         (space-separated, multiple people supported)
//        • DateOffset  → same due date as the original task, UNLESS a
//                         trailing number follows the name(s)
//                         (e.g. "#Assign cp dk 3"), in which case that
//                         number of days from today is used instead.
//        • Outcome     → replaced with "#Follow-up"
//    This lets you jot "delegate this to X (and Y)" inline while capturing
//    your own task, and get a companion task on their plate automatically.
//
//  EXAMPLES:
//    1909 // // // CP Submittal // Review drawings for compliance // 0
//    1721, 1909 // // jw // RFI Response // Draft written response // 3
//    2216 // // // Training // EHS Biological Hazards 2026 // x // Completed online
//    1909 // // // Procurement // Called vendor re PO1234567 // x // #Follow-up left voicemail
//    1909 // // // Procurement // Called vendor re PO1234567 // x // #Follow-up 3 left voicemail
//    1909 // // // CP Submittal // Review drawings for compliance // 0 // #Assign cp
//    1909 // // // CP Submittal // Review drawings for compliance // 0 // #Assign cp dk 3
//    1909 // bhorton cfar // // Procurement // Confirm panel lead time // 2
//    321 // // // Schedule // Review project transfer notes // 2 // // obsidian://open?vault=Life&file=Athanasiades%2FINFRAMARK%2F3%20-%20WORKSPACE%2FTasks%2FP0230321%20-%20Cobb%20-%20Quarles%20WTP%20Plant%202%20SCADA%2FMeetings%2FP0230321%20-%20Project%20Transfer
//    321 // // // Schedule // Review project transfer notes // 2 // Waiting on Craig // P0230321 - 01 - Schedule
//    1909 // // // Training // Review CAP exam requirements // 5 // // https://www.isa.org/products/certified-automation-professional-cap-exam-rev-3
//    C1234567 // // // Warranty // Review customer complaint // 2
//    C1234567, 1909 // // // Warranty // Confirm replacement part // 3 // 2
//    1909 // // // CP Submittal // Review drawings for compliance // 0 // 1 // #Assign cp
//    321 // // // Schedule // Review project transfer notes // 2 // 4 // // P0230321 - 01 - Schedule
// ═══════════════════════════════════════════════════════════════════════════

// ─────────────────────────────────────────────────────────────────────────────
//  DEBUG HELPER
//  _debugOn is set from the DEBUG constant at the start of each run.
//  All helper functions (resolveLogFile, insertUnderDeliverable) share it.
//  To see output: Obsidian → Ctrl+Shift+I (Win/Linux) or Cmd+Opt+I (Mac) → Console
// ─────────────────────────────────────────────────────────────────────────────
let _debugOn  = false;
let _debugLog = [];   // accumulates messages; written to file at end of each run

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
_debugOn  = DEBUG;   // sync module-level flag so helper functions can use dbg()
_debugLog = [];      // reset log for this run
const INBOX_FILENAME    = 'P0000000 - 1002 - Task Inbox.md';
const INCOMPLETE_HEADER = '## New Incomplete Tasks';
const COMPLETED_HEADER  = '## Completed Tasks';

// Per-project, per-platform direct URL lookup.
// Key   = the numeric shorthand the user types (e.g. "1909" for project P2501909).
// TAG   = the exact Obsidian tag for that project — each project carries its own, no global prefix.
// Platform token keys (SP, WR, NS, PR …) are retained for reference but no longer
// used during task capture — only the TAG field is used.
//
// To add a new project: copy any block, set TAG to #P<fullID>, and fill in the platform links.
// Unknown projects (not in this map) fall back to  #P + numID  for the tag.
const PLATFORM_MAP = {

    // ── P2401352  Newton Co. WSA (GA) – ASE WRF Ph IIA PS 1 ─────────────────
    '1352': {
        TAG     : '#P2401352',
    },

    // ── P2401493  Newton Co. WSA (GA) – ASE WRF Ph IIA PS 2 ─────────────────
    '1493': {
        TAG     : '#P2401493',
    },

    // ── P2401639  Newton Co. WSA (GA) – Stanton Springs Elevated Storage Tank ──
    '1639': {
        TAG     : '#P2401639',
    },

    // ── P2401721  Georgetown WSD (SC) – Waccamaw WTP 10 MGD Upgrade ──────────
    '1721': {
        TAG     : '#P2401721',
    },

    // ── P2501909  Cobb Co-Marietta WA (GA) – Quarles WTP Chemical Bldg Repl ──
    '1909': {
        TAG     : '#P2501909',
    },

    // ── P2501923  Newton Co. WSA (GA) – ASE WRF Ph IIA Ind WRF ──────────────
    '1923': {
        TAG     : '#P2501923',
    },

    // ── P2501978  Seneca LW (SC) – Hwy 130 Elevated Water Tank ──────────────
    '1978': {
        TAG     : '#P2501978',
    },

    // ── P2502007  Camden (SC) WWTP – Influent PS Addition ───────────────────
    '2007': {
        TAG     : '#P2502007',
    },

    // ── P2502045  Seneca LW (SC) – Hwy 130 BPS ──────────────────────────────
    '2045': {
        TAG     : '#P2502045',
    },

    // ── P2502123  Spalding Co. WA (GA) – PDB Sewer Implementation GMP ────────
    '2123': {
        TAG     : '#P2502123',
    },

    // ── P2502216  Guntersville WB (AL) – Eastlake WWTP UV and Clarifier 3 ───
    '2216': {
        TAG     : '#P2502216',
    },

        // ── P2502281  Boaz WSB (AL) – Slab Creek WWTP Chem Panels ───────────────
        '2281': {
            TAG     : '#P0222281',
    },

        // ── P2502400  Camden (SC) – WWTP SCADA Upgrade ──────────────────────────
        '2400': {
            TAG     : '#P2502400',
    },
        '0321': {
            TAG     : '#P0230321',
    },
        '1224': {
            TAG     : '#P2401224',
    },
        '3407': {
            TAG     : '#P2603407',
    },
        '2796': {
            TAG     : '#P0222796',
    },
        '0': {
            TAG     : '#P0000000',
    },
        '1224': {
            TAG     : '#P2401224',
    },
    // 230430-Dekalb-Chamblee Townhomes PS
        '0430': {
            TAG     : '#P0230430',
    },
    // 230727-Forsyth-Antioch WTP Phase 3A Expn
        '0727': {
            TAG     : '#P0230727',
    },
    // P2502399 Caneybrooke PS
        '2399': {
            TAG     : '#P2502399',
    },
    // P2502416 Fowler WRF Return Flow to Lake Lanier Phase 2 PS
        '2416': {
            TAG     : '#P2502416',
    },
    // P2503263 Shakerag WRF Phase II Exp
        '3263': {
            TAG     : '#P2503263',
    },
    // P2603440 Fowler WRF SCADA HW SW Upgr
        '3440': {
            TAG     : '#P2603440',
    },
    // P2603455-Gains-Lakeside WTP Filter Exp
        '3455': {
            TAG     : '#P2603455',
    },
    // P2603518 Burns Drive PS
        '3518': {
            TAG     : '#P2603518',
    },
    // P2603552- Allsouth - Lake Lanier PH1 LS3
        '3552': {
            TAG     : '#P2603552',
    },
    // Case 5896 Forsyth Antioch
        '5896': {
            TAG     : 'C0005896',
    },
};

// Priority digit → Tasks plugin priority icon ('' = Normal, no icon)
const PRIORITY_ICONS = {
    '0': '',     // Normal
    '1': '🔺',   // Highest
    '2': '⏫',   // High
    '3': '🔼',   // Medium
    '4': '🔽',   // Low
    '5': '⏬',   // Lowest
};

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

// ── ③ READ RAW INPUT & BACK IT UP ────────────────────────────────────────
// processFrontMatter reads directly from disk, bypassing the metadata cache.
// Keep the capture field untouched until parsing finishes so a processing
// error cannot discard the user's input.
let rawInput = '';
await app.fileManager.processFrontMatter(inboxFile, fm => {
    rawInput = String(fm.taskCaptureInput ?? '');
});
if (!rawInput.trim()) {
    new Notice('⚠️  Capture field is empty — nothing to process.');
    return;
}
await navigator.clipboard.writeText(rawInput);
new Notice('📋 Original task input copied to clipboard.');
const lineCount = rawInput.split('\n').filter(l => l.trim()).length;
dbg('Input read', `${rawInput.length} chars, ${lineCount} line(s)`);
dbg('Input preview', rawInput.slice(0, 300));
new Notice(`📥 Processing ${lineCount} input line(s)…`);

// ── ④ PARSE & TRANSFORM ───────────────────────────────────────────────────
const lines     = rawInput.split('\n').map(l => l.trim()).filter(Boolean);
const vaultTags = app.metadataCache.getTags() ?? {};   // live tag dictionary from vault
const taskLines      = [];   // incomplete tasks → ## New Incomplete Tasks
const completedLines = [];   // "x" offset tasks → ## Completed Tasks directly
const failedLines    = [];   // unparseable lines → returned to input field
let   skipped        = 0;

for (const line of lines) {
    // The field delimiter is literally "//" — but so is the scheme separator
    // in any URL ("https://…", "obsidian://…"). Protect "://" with a
    // placeholder before splitting so a reference URL doesn't get sliced
    // into an extra token, then restore it in each resulting token.
    const URL_SCHEME_PLACEHOLDER = '\u0000COLON_SLASH_SLASH\u0000';
    const protectedLine = line.replace(/:\/\//g, URL_SCHEME_PLACEHOLDER);
    const tokens = protectedLine.split('//')
        .map(t => t.trim().split(URL_SCHEME_PLACEHOLDER).join('://'));
    const originalTokens = tokens.slice();
    dbg(`Line "${line.slice(0,50)}"`, `${tokens.length} token(s): [${tokens.map(t=>'"'+t+'"').join(', ')}]`);

    // — Optional Priority (7th token, single digit) ─────────────────────
    // Detected and spliced out BEFORE the count check, so the remaining
    // tokens line up exactly as they did before Priority existed.
    const tokenCount = tokens.length;   // as typed, for error messages
    let priorityIcon = '';
    if (tokens.length >= 7 && /^\d$/.test(tokens[6])) {
        const p = tokens[6];
        if (!(p in PRIORITY_ICONS)) {
            const reason = `invalid Priority "${p}" — must be 0–5`;
            new Notice(`⚠️  Skipped — ${reason}:\n"${line.slice(0, 60)}"`, 7000);
            console.warn(`[processTasks] SKIPPED — ${reason}\n  Line: "${line}"`);
            failedLines.push(markFailedLine(originalTokens));
            skipped++;
            continue;
        }
        priorityIcon = PRIORITY_ICONS[p];
        tokens.splice(6, 1);
        dbg('  Priority', `${p} → "${priorityIcon || '(none)'}"`);
    }
    // Appended at the very end of every inbox task line built from this row
    const prioritySuffix = priorityIcon ? ` ${priorityIcon}` : '';

    if (tokens.length < 6 || tokens.length > 8) {
        const reason = `expected 6 to 9 tokens (Priority optional), got ${tokenCount}`;
        new Notice(`⚠️  Skipped — ${reason}:\n"${line.slice(0, 60)}"`, 7000);
        console.warn(`[processTasks] SKIPPED — ${reason}\n  Line: "${line}"\n  Tokens: [${tokens.map(t => '"' + t + '"').join(', ')}]`);
        failedLines.push(markFailedLine(originalTokens));
        skipped++;
        continue;
    }

    // Outcome and Reference are both optional. If absent → empty string.
    let [rawIDs, rawReq, rawResp, deliverable, taskDesc, rawOffset, rawOutcome = '', rawReference = ''] = tokens;
    const outcome   = rawOutcome.trim();
    const reference = resolveReference(rawReference.trim());

    // — Auto-tag PO/SO reference numbers in Task Description ──────────────
    // "PO" + 7 digits  → "#PO1234567"    (purchase order)
    // "SO" + 5 digits  → "#SO12345"      (sales / shop order)
    // Word boundaries prevent partial matches (e.g. PO12345678 is not "PO"+7digits).
    // Negative lookbehind leaves any already-tagged occurrences alone.
    taskDesc = taskDesc.replace(/(?<!#)\b(PO\d{7}|SO\d{5})\b/g, '#$1');
    dbg('  Task after PO/SO tagging', taskDesc);

    // — Identity assignment & shorthand resolution ────────────────────────
    // Requester / Responsible can each hold MULTIPLE people, space-separated
    // (e.g. "bhorton cfar" → "#Brianna-Horton #Carter-Farley"). Each token is
    // resolved independently — already-tagged tokens pass through unchanged.
    let req  = rawReq.trim();
    let resp = rawResp.trim();

    // Blank fields default to #Nick before any resolution attempt
    if (!req  && !resp) { req = '#Nick'; resp = '#Nick'; }
    else if (!req)       req  = '#Nick';
    else if (!resp)      resp = '#Nick';

    {
        const r = resolvePersonList(req, vaultTags);
        if (r.error) {
            console.warn(`[processTasks] requester "${r.token}": ${r.error}\n  Line: "${line}"`);
            new Notice(`⚠️ Requester "${r.token}": ${r.error}`, 8000);
            failedLines.push(markFailedLine(originalTokens, r.ambiguous ? 1 : -1));
            skipped++;
            continue;
        }
        req = r.tag;
    }
    {
        const r = resolvePersonList(resp, vaultTags);
        if (r.error) {
            console.warn(`[processTasks] responsible "${r.token}": ${r.error}\n  Line: "${line}"`);
            new Notice(`⚠️ Responsible "${r.token}": ${r.error}`, 8000);
            failedLines.push(markFailedLine(originalTokens, r.ambiguous ? 2 : -1));
            skipped++;
            continue;
        }
        resp = r.tag;
    }

    // — Date offset → YYYY-MM-DD ——————————————————————————————————————————
    // Special value "x": task is captured as already completed, due today.
    const isCompleted = rawOffset.trim().toLowerCase() === 'x';
    const offset  = isCompleted ? 0 : parseInt(rawOffset, 10);
    const dueDate = isNaN(offset) ? TODAY : moment().add(offset, 'days').format('YYYY-MM-DD');

    // — Project array scaling (clone per project ID) ———————————————————————
    // Special keyword "all" expands to every project registered in PLATFORM_MAP.
    const projectIDs = rawIDs.trim().toLowerCase() === 'all'
        ? Object.keys(PLATFORM_MAP)
        : rawIDs.split(',').map(s => s.trim()).filter(Boolean);

    dbg('Project IDs expanded', projectIDs);
    if (!projectIDs.length) {
        const reason = 'no valid project IDs found';
        new Notice(`⚠️  No valid project IDs on line: "${line.slice(0, 50)}"`);
        console.warn(`[processTasks] SKIPPED — ${reason}\n  Line: "${line}"\n  rawIDs token: "${rawIDs}"`);
        failedLines.push(markFailedLine(originalTokens));
        skipped++;
        continue;
    }

    // Resolve EVERY ID to its tag up front (projects and cases). If any one
    // fails, the whole line is skipped before anything is written — so a
    // bad case number can't leave the line half-processed across projects.
    const projectTags = [];
    let   idError     = null;
    for (const rawID of projectIDs) {
        const r = resolveProjectTag(rawID, PLATFORM_MAP);
        if (r.error) { idError = r.error; break; }
        projectTags.push(r.tag);
    }
    if (idError) {
        new Notice(`⚠️  Skipped — ${idError}:\n"${line.slice(0, 60)}"`, 8000);
        console.warn(`[processTasks] SKIPPED — ${idError}\n  Line: "${line}"`);
        failedLines.push(markFailedLine(originalTokens));
        skipped++;
        continue;
    }

    for (const projectTag of projectTags) {
        dbg(`  → Project`, projectTag);

        // — Compose final task line ────────────────────────────────────
        // Fields use Dataview parenthesis syntax — (key:: value) — so Obsidian
        // hides the key in Reading view and shows only the value. Trailing
        // space before the closing ) keeps the paren out of any value tag.
        const taskLine =
            `- [${isCompleted ? 'x' : ' '}] ${projectTag} ` +
            `(requester:: ${req} ) ` +
            `(responsible:: ${resp} ) ` +
            `(deliverable:: ${deliverable} ) ` +
            `(task:: ${taskDesc} ) ` +
            `(outcome:: ${outcome} ) ` +
            `(reference:: ${reference} ) ` +
            `➕${TODAY} 📅${dueDate}` +
            prioritySuffix;   // optional Tasks-plugin priority icon, always last

        dbg(`  → Task line`, taskLine.slice(0, 120));

        if (isCompleted) {
            // Route to Completed section; write a completion log entry (✅)
            completedLines.push(taskLine);

            // #Follow-up [N] → a follow-up task is spawned below; work out its
            // due date now so the completion entry can say
            // "Follow up is needed by <date>".
            const followUpMatch = outcome.match(/#Follow-up(?:\s+(\d+))?/i);
            const followUpDue   = followUpMatch
                ? moment().add(followUpMatch[1] ? parseInt(followUpMatch[1], 10) : 1, 'days').format('YYYY-MM-DD')
                : '';

            const completionEntry =
                `        - ` +
                buildLogSentence({
                    kind: 'completed', time: NOW, req, resp, task: taskDesc,
                    priorityIcon, outcome, reference, followUpDue,
                }) +
                ` ➕${TODAY} ✅${TODAY}`;
            try {
                const logFile = await resolveLogFile(app, projectTag);
                if (logFile) await insertUnderDeliverable(app, logFile, TODAY, deliverable, completionEntry);
            } catch(logErr) {
                new Notice(`⚠️ Completion log failed for ${projectTag}: ${logErr.message}`, 8000);
            }

            // ── Follow-up auto-clone ─────────────────────────────────────
            // If the completed task's outcome carries #Follow-up, spawn a
            // fresh incomplete task so the follow-up isn't lost. A number
            // right after the tag (e.g. "#Follow-up 3") sets how many days
            // out it's due; with no number it defaults to 1 (due tomorrow).
            // (followUpMatch / followUpDue computed above.)
            if (followUpMatch) {
                const followUpTaskDesc = `#Follow-up ${taskDesc}`;
                const followUpLine =
                    `- [ ] ${projectTag} ` +
                    `(requester:: ${req} ) ` +
                    `(responsible:: ${resp} ) ` +
                    `(deliverable:: ${deliverable} ) ` +
                    `(task:: ${followUpTaskDesc} ) ` +
                    `(outcome::  ) ` +
                    `(reference:: ${reference} ) ` +
                    `➕${TODAY} 📅${followUpDue}` +
                    prioritySuffix;   // follow-up inherits the original's priority
                taskLines.push(followUpLine);
                dbg('  Follow-up spawned', followUpLine.slice(0, 120));
                try {
                    await logCreationEntry(app, {
                        projectTag, deliverable, req, resp,
                        taskDesc: followUpTaskDesc, outcome: '', reference,
                        TODAY, dueDate: followUpDue, NOW, priorityIcon,
                    });
                } catch(logErr) {
                    new Notice(`⚠️ Activity Log write failed for follow-up ${projectTag}: ${logErr.message}`, 8000);
                }
            }
        } else {
            // Route to Incomplete section; write a creation log entry
            taskLines.push(taskLine);

            // ── Assign auto-clone: resolve FIRST ─────────────────────────
            // If Nick is involved in this open task (#Nick appears in the
            // Requester and/or Responsible) and the Outcome carries
            // "#Assign <shorthand> [<shorthand> ...] [<number>]", a companion
            // task is spawned handing the same work to the named people, with
            // Nick as requester and the outcome reset to #Follow-up so it
            // re-enters the pipeline as a normal open task on their list.
            // A trailing number after the name(s) sets the DateOffset for
            // the clone (days from today); without one, it keeps the same
            // due date as the original task.
            // Resolved BEFORE the original's log entry is written, because
            // that entry says "The task was delegated to <names>" instead of
            // echoing the raw "#Assign …" outcome.
            let assignResp = null, assignDueDate = null;
            const nickInvolved = `${req} ${resp}`.split(/\s+/).some(t => t.toLowerCase() === '#nick');
            if (nickInvolved) {
                // Group 1: one or more name tokens (shorthand letters or
                // #tags). Group 2: an optional trailing number.
                const assignMatch = outcome.match(/#Assign((?:\s+(?:#\S+|[A-Za-z][A-Za-z'-]*))+)(?:\s+(\d+))?/i);
                if (assignMatch) {
                    const namesR = resolvePersonList(assignMatch[1].trim(), vaultTags);
                    if (namesR.error) {
                        console.warn(`[processTasks] #Assign target "${namesR.token}": ${namesR.error}\n  Line: "${line}"`);
                        new Notice(`⚠️ #Assign target "${namesR.token}": ${namesR.error}`, 8000);
                    } else {
                        assignResp = namesR.tag;
                        const assignOffset = assignMatch[2] !== undefined ? parseInt(assignMatch[2], 10) : null;
                        assignDueDate = assignOffset !== null
                            ? moment().add(assignOffset, 'days').format('YYYY-MM-DD')
                            : dueDate;
                    }
                }
            }

            try {
                await logCreationEntry(app, {
                    projectTag, deliverable, req, resp,
                    taskDesc, outcome, reference, TODAY, dueDate, NOW, priorityIcon,
                    delegatedTo: assignResp,   // null unless a clone is spawned below
                });
            } catch(logErr) {
                new Notice(`⚠️ Activity Log write failed for ${projectTag}: ${logErr.message}`, 8000);
            }

            if (assignResp) {
                const assignTaskLine =
                    `- [ ] ${projectTag} ` +
                    `(requester:: #Nick ) ` +
                    `(responsible:: ${assignResp} ) ` +
                    `(deliverable:: ${deliverable} ) ` +
                    `(task:: ${taskDesc} ) ` +
                    `(outcome:: #Follow-up ) ` +
                    `(reference:: ${reference} ) ` +
                    `➕${TODAY} 📅${assignDueDate}` +
                    prioritySuffix;   // delegated copy keeps the priority
                taskLines.push(assignTaskLine);
                dbg('  Assign clone spawned', assignTaskLine.slice(0, 120));
                try {
                    await logCreationEntry(app, {
                        projectTag, deliverable, req: '#Nick', resp: assignResp,
                        taskDesc, outcome: '#Follow-up', reference, TODAY, dueDate: assignDueDate, NOW, priorityIcon,
                        followUpNote: true,   // logs "Follow up is needed"
                    });
                } catch(logErr) {
                    new Notice(`⚠️ Activity Log write failed for #Assign clone ${projectTag}: ${logErr.message}`, 8000);
                }
            }
        }
    }
}

// Log a console summary of all failures for easy inspection
if (failedLines.length > 0) {
    console.warn(
        `[processTasks] ${failedLines.length} line(s) could not be processed:\n` +
        failedLines.map((l, i) => `  ${i + 1}. "${l}"`).join('\n')
    );
}

// Replace the original capture text only after all rows have been evaluated,
// retaining every row that could not be processed for correction.
await app.fileManager.processFrontMatter(inboxFile, fm => {
    fm.taskCaptureInput = failedLines.join('\n');
});

if (!taskLines.length && !completedLines.length) {
    new Notice(`❌ No tasks were processed${skipped ? ` (${skipped} line(s) skipped)` : ''}.`, 7000);
    return;
}

// ── ⑤ INJECT TASKS INTO INBOX ─────────────────────────────────────────────
dbg('Inject', `${taskLines.length} incomplete, ${completedLines.length} completed, ${skipped} skipped`);
let content = await app.vault.read(inboxFile);

// Inject incomplete tasks under ## New Incomplete Tasks
if (taskLines.length > 0) {
    const hIdx = content.indexOf(INCOMPLETE_HEADER);
    dbg('Incomplete header index', hIdx);
    if (hIdx === -1) {
        new Notice(`❌ "${INCOMPLETE_HEADER}" header missing from ${INBOX_FILENAME}.`, 7000);
        return;
    }
    content = content.slice(0, hIdx + INCOMPLETE_HEADER.length)
            + '\n' + taskLines.join('\n')
            + content.slice(hIdx + INCOMPLETE_HEADER.length);
}

// Inject already-completed tasks under ## Completed Tasks
if (completedLines.length > 0) {
    const cIdx = content.indexOf(COMPLETED_HEADER);
    dbg('Completed header index', cIdx);
    if (cIdx !== -1) {
        content = content.slice(0, cIdx + COMPLETED_HEADER.length)
                + '\n' + completedLines.join('\n')
                + content.slice(cIdx + COMPLETED_HEADER.length);
    }
}

await app.vault.modify(inboxFile, content);
dbg('Inbox write complete', `new length ${content.length} chars`);

const summary = [
    taskLines.length     ? `✅ ${taskLines.length} task(s) added`               : '',
    completedLines.length ? `☑️ ${completedLines.length} logged as completed`   : '',
    skipped               ? `⚠️ ${skipped} skipped`                             : '',
].filter(Boolean).join('  ·  ');
new Notice(summary, 6000);

// ── DEBUG FILE WRITE ──────────────────────────────────────────────────────
if (DEBUG && _debugLog.length) {
    const debugPath = inboxFile.parent.path + '/Task Inbox Debug.md';
    const header    = `# processTasks — Debug Log\nRun: ${TODAY} ${NOW}\n\n`;
    const body      = _debugLog.map((l, i) => `${String(i+1).padStart(3,'0')}  ${l}`).join('\n');
    const debugFile = app.vault.getAbstractFileByPath(debugPath);
    if (debugFile) { await app.vault.modify(debugFile, header + body + '\n'); }
    else           { await app.vault.create(debugPath, header + body + '\n'); }
    new Notice(`🐛 Debug log → "${debugPath}"`, 8000);
}

} catch(e) {
    new Notice(`❌ processTasks error: ${e.message}`, 10000);
    console.error('processTasks.js uncaught error:', e);
}



// ═══════════════════════════════════════════════════════════════════════════
//  HELPER FUNCTIONS
// ═══════════════════════════════════════════════════════════════════════════

function sleep(ms) { return new Promise(r => setTimeout(r, ms)); }

function markFailedLine(tokens, ambiguousFieldIndex = -1) {
    const markedTokens = tokens.map(token => token.trim());
    while (markedTokens.length < 6) markedTokens.push('MISSING');

    if (ambiguousFieldIndex >= 0 && ambiguousFieldIndex < markedTokens.length &&
        !/\bAMBIGUOUS\b/i.test(markedTokens[ambiguousFieldIndex])) {
        markedTokens[ambiguousFieldIndex] =
            `${markedTokens[ambiguousFieldIndex]} AMBIGUOUS`.trim();
    }

    return markedTokens.join(' // ');
}

// ── Insert a creation entry into <projectTag> Activity Log.md ────────────
async function logCreationEntry(app, { projectTag, deliverable, req, resp, taskDesc, outcome, reference = '', TODAY, dueDate, NOW, priorityIcon = '', delegatedTo = null, followUpNote = false }) {

    const logFile = await resolveLogFile(app, projectTag);
    if (!logFile) return;

    // Indented: date → deliverable → entry (8-space bullet).
    // Readable sentence + "➕<created>" tail — see ACTIVITY LOG FORMAT.
    const entry =
        `        - ` +
        buildLogSentence({
            kind: 'created', time: NOW, req, resp, task: taskDesc, due: dueDate,
            priorityIcon, outcome, reference, delegatedTo, followUpNote,
        }) +
        ` ➕${TODAY}`;

    await insertUnderDeliverable(app, logFile, TODAY, deliverable, entry);
}

// ═══ Activity Log sentence builder ════════════════════════════════════════
//  Mirrored in archiveTasks.js — keep the two copies identical.
// ───────────────────────────────────────────────────────────────────────────
// (Lookup tables live inside functions: this section sits AFTER the main
//  try-block, so a top-level const here would still be uninitialized when
//  the main code calls these helpers. Function declarations are hoisted.)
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

// ── Resolve one ProjectID token to its tag (project OR case) ─────────────
//
//    "C1234567" / "c1234567" / "#C1234567"  → "#C1234567"   (case)
//    "C123"     (not exactly 7 digits)      → error         (case, bad format)
//    "1909"                                 → PLATFORM_MAP["1909"].TAG
//    "1234" not in map                      → "#P1234"      (unchanged fallback)
//    "P2501909" / "#P2501909"               → digits looked up, else "#P2501909"
//    no digits at all                       → error
//
function resolveProjectTag(rawID, platformMap) {
    const id = String(rawID || '').trim().replace(/^#/, '');

    const caseM = id.match(/^c(\d+)$/i);
    if (caseM) {
        if (caseM[1].length !== 7) {
            return { error: `case "${rawID}" must be C + exactly 7 digits (e.g. C1234567)` };
        }
        return { tag: `#C${caseM[1]}` };
    }

    const numID = id.replace(/\D/g, '');   // strip non-digits  e.g. "1909"
    if (!numID) return { error: `project ID "${rawID}" has no digits` };
    // TAG is defined per-project in PLATFORM_MAP; falls back to #P + numID for unknowns.
    return { tag: platformMap[numID]?.TAG ?? `#P${numID}` };
}

// ── Resolve a person shorthand to a full vault tag ───────────────────────
//
//  Rules (input has no leading #):
//    1. Direct match   — "#" + input is a known vault tag  → use it
//    2. Initials+last  — input[0] = first-name initial,
//                        input[1..] = leading chars of last name
//                        e.g. "sp" → #Sterling-Patterson
//                             "jwa" → #James-Wahrenberger
//    3. Ambiguous      — multiple tags match → return error with hints
//    4. No match       — return error
//
function resolvePerson(input, vaultTags) {
    if (!input || input.startsWith('#')) return { tag: input };

    const lower = input.toLowerCase().trim();

    // ── 1. Direct vault tag match (case-insensitive) ──────────────────────
    const directMatch = Object.keys(vaultTags)
        .find(t => t.toLowerCase() === '#' + lower);
    if (directMatch) return { tag: directMatch };

    if (lower.length < 2) {
        return { error: `"${input}" is too short — minimum 2 characters (first-name initial + start of last name)` };
    }

    // ── 2. Initials + leading last-name chars ─────────────────────────────
    // Only consider #Firstname-Lastname style tags (exactly one hyphen segment)
    const peopleTags = Object.keys(vaultTags)
        .filter(t => /^#[A-Za-z]+-[A-Za-z]/.test(t));

    // Build the match key for a tag: first[0] + last[0 .. input.length-2]
    const matchKey = tag => {
        const body  = tag.replace(/^#/, '');
        const hyphen = body.indexOf('-');
        const first = body.slice(0, hyphen);
        const last  = body.slice(hyphen + 1);
        return (first[0] + last).toLowerCase().slice(0, lower.length);
    };

    const matches = peopleTags.filter(t => matchKey(t) === lower);

    if (matches.length === 1) return { tag: matches[0] };

    if (matches.length === 0) {
        return { error: `no person found matching "${input}" — type more characters or use the full #Tag` };
    }

    // ── 3. Ambiguous — tell the user exactly what to type next ───────────
    const hint = matches.map(t => {
        const body   = t.replace(/^#/, '');
        const hyphen = body.indexOf('-');
        const first  = body.slice(0, hyphen);
        const last   = body.slice(hyphen + 1);
        const longer = (first[0] + last).toLowerCase().slice(0, lower.length + 1);
        return `${t}  (type "${longer}")`;
    }).join('\n  ');

    return { ambiguous: matches, error: `"${input}" is ambiguous:\n  ${hint}` };
}

// ── Resolve a space-separated list of person shorthand/tags ──────────────
//
//  Splits input on whitespace and resolves each token independently:
//    • A token already starting with "#" passes through unchanged.
//    • Anything else goes through resolvePerson() (same rules as a single
//      Requester/Responsible entry).
//  Resolved tags are rejoined with a single space, e.g. "bhorton cfar" →
//  "#Brianna-Horton #Carter-Farley". If ANY token fails to resolve, the
//  whole list fails — returns { error, token } where `token` is the
//  specific piece that couldn't be resolved (for error messages).
//
function resolvePersonList(input, vaultTags) {
    const inputWithoutMarker = input.replace(/\s+AMBIGUOUS$/i, '').trim();
    const tokens = inputWithoutMarker.split(/\s+/).map(t => t.trim()).filter(Boolean);
    if (!tokens.length) return { tag: '' };

    const resolved = [];
    for (const token of tokens) {
        if (token.startsWith('#')) {
            resolved.push(token);
            continue;
        }
        const r = resolvePerson(token, vaultTags);
        if (r.error) return { error: r.error, token, ambiguous: r.ambiguous !== undefined };
        resolved.push(r.tag);
    }
    return { tag: resolved.join(' ') };
}

// ── Resolve a Reference token into an Obsidian wikilink ───────────────────
//
//  Accepts three input shapes:
//    1. Already a wikilink  — "[[Note Name]]"                → passed through unchanged
//    2. An Obsidian deep link — "obsidian://open?vault=...&file=<encoded path>"
//                              → the "file" query param is decoded, its
//                                basename (last path segment) extracted, a
//                                trailing ".md" stripped (kept for non-note
//                                attachments like ".msg"/".pdf" since Obsidian
//                                needs the extension to resolve those links),
//                                then wrapped as "[[Basename]]"
//    3. Anything else (plain text) — wrapped as-is: "Note Name" → "[[Note Name]]"
//    4. Blank input → returns '' (no reference)
//
function resolveReference(input) {
    const raw = (input || '').trim();
    if (!raw) return '';

    // Already a wikilink — leave untouched
    if (raw.startsWith('[[') && raw.endsWith(']]')) return raw;

    // Already a standard markdown link — leave untouched
    if (/^\[[^\]]*\]\([^)]+\)$/.test(raw)) return raw;

    // Obsidian deep link — pull the "file" param and convert to a wikilink
    if (/^obsidian:\/\//i.test(raw)) {
        const qIdx = raw.indexOf('?');
        if (qIdx === -1) return raw;   // malformed — fall back to raw text
        const params   = new URLSearchParams(raw.slice(qIdx + 1));
        const filePath = params.get('file');
        if (!filePath) return raw;     // no file param — fall back to raw text
        const basename = filePath.split('/').pop();
        const noteName = basename.replace(/\.md$/i, '');
        return `[[${noteName}]]`;
    }

    // Ordinary web URL (http/https) — leave as a bare link rather than
    // wikilink-wrapping it. "[[...]]" means "link to a note in THIS vault
    // titled exactly this" — wrapping an external URL that way would make
    // Obsidian try to resolve it as an internal note and show a broken/red
    // link. Obsidian auto-linkifies bare http(s) URLs, so this still
    // renders clickable without that problem.
    if (/^https?:\/\//i.test(raw)) return raw;

    // Plain text — treat as the target note/file name
    return `[[${raw}]]`;
}

// ── Find or create the Activity Log file for a given projectTag ──────────
async function resolveLogFile(app, projectTag) {
    const tagNoHash = projectTag.replace(/^#/, '');   // #P2501909  →  P2501909

    // Directories searched in order — first match wins
    const SEARCH_ROOTS = [
        'Athanasiades/INFRAMARK/3 - WORKSPACE',
        'Athanasiades/INFRAMARK/5 - OUTPOUT',
    ];

    dbg('resolveLogFile: searching for folder', tagNoHash);
    let folder = null;
    for (const rootPath of SEARCH_ROOTS) {
        const root = app.vault.getAbstractFileByPath(rootPath);
        if (!root || !root.children) {
            dbg('resolveLogFile: root not found or not a folder', rootPath);
            continue;
        }
        folder = root.children.find(f => f.children !== undefined && f.name.startsWith(tagNoHash));
        if (folder) {
            dbg('resolveLogFile: folder found', `${folder.path} (root: ${rootPath})`);
            break;
        }
    }

    if (!folder) {
        dbg('resolveLogFile: folder NOT FOUND in any search root', tagNoHash);
        new Notice(`⚠️  No folder found for ${tagNoHash} — Activity Log skipped.`);
        return null;
    }

    const logName = `${tagNoHash} Activity Log.md`;
    let   logFile = folder.children.find(f => f.children === undefined && f.name === logName);

    dbg('resolveLogFile: looking for log', logName);
    if (!logFile) {
        dbg('resolveLogFile: creating new log file', `${folder.path}/${logName}`);
        const newPath = `${folder.path}/${logName}`;
        await app.vault.create(newPath, `# ${tagNoHash} Activity Log\n\n`);
        await sleep(80);
        logFile = app.vault.getAbstractFileByPath(newPath);
    } else {
        dbg('resolveLogFile: existing log file', logFile.path);
    }

    return logFile;
}

// ── Core algorithm: find/create date block → deliverable → append entry ──
// Structure produced / navigated:
//
//   - YYYY-MM-DD
//       - Deliverable Name
//               - At HH:mm, <readable sentence> ➕date [✅date]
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
    // Block ends at the next top-level "- YYYY-MM-DD" entry (or EOF)
    const nextDate = rest.search(/\n- \d{4}-\d{2}-\d{2}/);
    const blockEnd = nextDate === -1 ? log.length : after + nextDate;

    dbg('  date block found', {datePos, blockEnd});
    // ── Case B: deliverable does not yet exist in this date block ─────────────
    if (!log.slice(datePos, blockEnd).includes(delivMarker)) {
        dbg('  Case B: new deliverable under existing date block');
        log = log.slice(0, blockEnd) + `\n${delivMarker}\n${entry}` + log.slice(blockEnd);
        await app.vault.modify(logFile, log);
        return;
    }

    // ── Case C: deliverable exists — append after its last task entry ─────────
    dbg('  Case C: appending to existing deliverable', delivMarker);
    const delivPos  = log.indexOf(delivMarker, datePos);
    const afterDeliv = delivPos + delivMarker.length;
    const delivBlock = log.slice(afterDeliv, blockEnd);

    // Find the last "        - " task entry within this deliverable block
    const taskMatches = [...delivBlock.matchAll(/\n        - [^\n]*/g)];
    const insertPos   = taskMatches.length
        ? afterDeliv + taskMatches[taskMatches.length - 1].index + taskMatches[taskMatches.length - 1][0].length
        : afterDeliv;

    log = log.slice(0, insertPos) + '\n' + entry + log.slice(insertPos);
    await app.vault.modify(logFile, log);
}
