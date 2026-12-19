// ═════════════════════════════════════════════════════════════════════════════
// Timekeep → A&I Timesheet (Power Apps)          v2
//
// PART 1 (runs in Obsidian, from a Meta Bind button):
//   reads the Timekeep blocks in the current note, totals hours + notes per
//   project per day for one Sat–Fri week, and copies a ready-to-paste browser
//   script (with the data embedded) to the clipboard.
// PART 2 (runs in the browser, on the Power Apps tab):
//   you paste it into the Timesheet loader panel inside the app frame. It fills the Project Hours grid
//   (project, case/task/event, hours, day notes) and clicks SAVE.
//   You review and submit.
// ═════════════════════════════════════════════════════════════════════════════

// ─── CONFIG ──────────────────────────────────────────────────────────────────
const WEEK_START    = null;  // normally null: the week comes from the note title "... - Timesheet - MM.DD - MM.DD".
                             // Set e.g. "2026-11-07" (a Saturday) to override the title.
const HOUR_DECIMALS = 2;     // 2 = 4.65, 0 = whole hours

const DEFAULT_CASE = "[C01] LABOR - PROJECT MANAGEMENT & SUPPORT : PMO: Project Management";
const ADMIN_CASE   = "Admin";
const TRAINING_CASE = "Training";
const FINANCE_CASE  = "Finance";
const NON_PROJECT   = "A&I NON-PROJECT";

// Optional per-entry overrides: timekeep name -> { search, caseTask }
//   search   = text typed into the Project Record search box
//   caseTask = exact Case/Task/Event text (null = leave empty)
const OVERRIDES = {
    // "A&I.Admin": { search: "A&I NON-PROJECT", caseTask: "Admin" },
};

const BROWSER_OPTS = {
    dryRun:   false,   // true = only log what would be done (recommended for the first run)
    fillNotes: false,
    autoSave:  true,   // click SAVE at the end if there were no warnings
};
// ─────────────────────────────────────────────────────────────────────────────

// Timekeep name -> what to search for in the app, and which case/task/event to pick
//   Cxxxxxxx, P0000000              -> "A&I NON-PROJECT", case "Admin"
//   P0000001 / P0000004             -> "A&I NON-PROJECT", case "Training" / "Finance"
//   P0xxxxxx                        -> search the last six digits
//   Pxxxxxxx                        -> search the full project ID
function resolveProject(name) {
    const id = name.trim().toUpperCase();
    if (/^C\d{7}$/.test(id) || id === "P0000000")
        return { search: NON_PROJECT, caseTask: ADMIN_CASE };
    if (id === "P0000001")
        return { search: NON_PROJECT, caseTask: TRAINING_CASE };
    if (id === "P0000004")
        return { search: NON_PROJECT, caseTask: FINANCE_CASE };

    const override = OVERRIDES[name] || OVERRIDES[id];
    if (override) return { caseTask: null, ...override };

    const nonProject = id.match(/^P0(\d{6})$/);
    if (nonProject) return { search: nonProject[1], caseTask: DEFAULT_CASE };
    return { search: id, caseTask: DEFAULT_CASE };
}

const notify = (msg) => { try { new Notice(msg, 10000); } catch { console.log(msg); } };

// ── helpers (same week logic as the Dataview report: weeks run Sat–Fri) ─────
function weekSaturday(date) {
    const d = new Date(date);
    d.setHours(0, 0, 0, 0);
    d.setDate(d.getDate() - ((d.getDay() + 1) % 7));
    return d;
}
const iso = d => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
const colIndex = d => (d.getDay() + 1) % 7;   // Sat=0 … Fri=6
const cleanNote = s => (s || "").replace(/\s+/g, " ").trim().replace(/[.;,]+$/, "");

function collectLeaves(entries, out = []) {
    for (const e of entries || []) {
        if (e.subEntries && e.subEntries.length) collectLeaves(e.subEntries, out);
        else if (e.startTime && e.endTime) {
            const s = new Date(e.startTime), t = new Date(e.endTime);
            if (!isNaN(s) && !isNaN(t) && t > s)
                out.push({ name: (e.name || "Unknown").trim(), start: s, hours: (t - s) / 3_600_000, note: cleanNote(e.notes) });
        }
    }
    return out;
}

function extractTimekeepBlocks(text) {          // same detection the plugin uses
    const lines = text.replace(/\r/g, "").split("\n"), blocks = [];
    for (let i = 0; i < lines.length; i++) {
        if (!lines[i].trim().startsWith("```timekeep")) continue;
        let end = -1;
        for (let j = i + 1; j < lines.length; j++) if (lines[j].trim() === "```") { end = j; break; }
        if (end === -1) continue;
        try { blocks.push(JSON.parse(lines.slice(i + 1, end).join("\n"))); } catch { }
        i = end;
    }
    return blocks;
}

// ═════════════════════════════════════════════════════════════════════════════
// PART 2 — runs in the browser. Must be fully self-contained (it is serialized).
// ═════════════════════════════════════════════════════════════════════════════
async function browserMain(P, O) {
    const sleep = ms => new Promise(r => setTimeout(r, ms));
    // The Power Apps canvas normally lives in an iframe, so look through the page and its same-origin frames.
    const GAL = '[data-control-name="galleryTimeCard_1"]';
    const frameInfo = [];
    function findDoc(win) {
        let d; try { d = win.document; } catch { return null; }
        if (d.querySelector(GAL)) return d;
        for (const f of d.querySelectorAll("iframe")) {
            const label = `${f.id || f.name || "(iframe)"} [${String(f.src || "").slice(0, 70)}]`;
            let w; try { w = f.contentWindow; void w.document; } catch { frameInfo.push(`${label}: BLOCKED (different origin)`); continue; }
            frameInfo.push(`${label}: readable`);
            if (w) { const r = findDoc(w); if (r) return r; }
        }
        return null;
    }
    // Search the whole frame tree from the top page (so it works whichever frame the Console is set to),
    // and keep trying for a few seconds in case the app is still loading.
    const locate = () => {
        frameInfo.length = 0;
        let d = null; try { d = findDoc(window.top); } catch { }
        if (!d) { frameInfo.length = 0; d = findDoc(window); }
        return d;
    };
    let doc = locate();
    for (let i = 0; !doc && i < 12; i++) { await sleep(500); doc = locate(); }
    if (!doc) {
        const msg = "Timesheet grid not found.\n\nThe script ran in: " + window.location.href.slice(0, 90) +
            "\n\nUse the Timesheet loader panel inside the Power Apps canvas frame. If it is missing, install/enable the Timesheet loader userscript and refresh the app. Make sure the Project Hours tab is open." +
            (frameInfo.length ? "\n\nFrames seen from here:\n- " + frameInfo.join("\n- ") : "\n\nNo frames are visible from this context.");
        console.warn("[Timesheet]", msg); alert(msg); return;
    }
    const W = doc.defaultView;
    if (doc !== window.document) console.log("[Timesheet] using the app frame");

    const norm = s => (s || "").replace(/\s+/g, " ").trim();
    const lc = s => norm(s).toLowerCase();
    const log = (...a) => console.log("[Timesheet]", ...a);
    const warns = [];   // problems: SAVE is skipped
    const infos = [];   // things to look at, but not blocking
    const warn = m => { warns.push(m); console.warn("[Timesheet]", m); };
    const info = m => { infos.push(m); console.info("[Timesheet]", m); };

    const isVisible = el => {
        for (let n = el; n && n !== doc.body; n = n.parentElement)
            if (W.getComputedStyle(n).display === "none") return false;
        return !!el && el.isConnected;
    };
    async function waitFor(fn, timeout = 4000, step = 100) {
        const t0 = Date.now();
        for (;;) {
            let v = null; try { v = fn(); } catch { }
            if (v) return v;
            if (Date.now() - t0 > timeout) return null;
            await sleep(step);
        }
    }
    function fire(el, type, Ctor, extra) {
        el.dispatchEvent(new Ctor(type, { bubbles: true, cancelable: true, composed: true, view: W, ...(extra || {}) }));
    }
    // Realistic pointer sequence (hover, press, release, click) with real coordinates
    function click(el) {
        try { el.scrollIntoView({ block: "nearest" }); } catch { }
        const r = el.getBoundingClientRect();
        const x = Math.round(r.left + r.width / 2), y = Math.round(r.top + r.height / 2);
        const PE = typeof W.PointerEvent === "function" ? W.PointerEvent : W.MouseEvent;
        const m = { clientX: x, clientY: y, screenX: x, screenY: y, button: 0, detail: 1 };
        const p = { ...m, pointerId: 1, pointerType: "mouse", isPrimary: true };
        for (const t of ["pointerover", "pointerenter"]) fire(el, t, PE, p);
        for (const t of ["mouseover", "mouseenter", "mousemove"]) fire(el, t, W.MouseEvent, m);
        fire(el, "pointerdown", PE, { ...p, buttons: 1 }); fire(el, "mousedown", W.MouseEvent, { ...m, buttons: 1 });
        fire(el, "pointerup", PE, p);                       fire(el, "mouseup", W.MouseEvent, m);
        fire(el, "click", W.MouseEvent, m);
    }
    function key(el, k, code, kc) {
        for (const t of ["keydown", "keypress", "keyup"])
            el.dispatchEvent(new W.KeyboardEvent(t, { key: k, code, keyCode: kc, which: kc, bubbles: true, cancelable: true }));
    }
    function setInput(el, v, commit = true) {       // works with React-controlled inputs / textareas
        el.focus();
        const proto = el.tagName === "TEXTAREA" ? W.HTMLTextAreaElement.prototype : W.HTMLInputElement.prototype;
        Object.getOwnPropertyDescriptor(proto, "value").set.call(el, String(v));
        el.dispatchEvent(new W.Event("input", { bubbles: true }));
        el.dispatchEvent(new W.Event("change", { bubbles: true }));
        if (commit) { el.blur(); el.dispatchEvent(new W.Event("focusout", { bubbles: true })); }
    }

    // ── locators (confirmed against the app's DOM / XPaths) ──
    // Row = gallery item. Inside it the controls are, in order:
    //   ComboBox2 (project), ComboBox4 (case/task/event), tbMon_1..tbSun_1 (7 day inputs, visually Sat..Fri),
    //   tbTotal_1, iconAdd_1, iconDelete_1, Text1 (warning), Icon2..Icon2_6 (note icons, Sat..Fri)
    // Rows are counted from the DOM (not aria-posinset/setsize, which are not always present) and ordered by
    // their on-screen position. A row's "pos" is its 1-based place in that order.
    const topOf = r => parseFloat(r.style.top) || 0;
    const rowEls = () => [...doc.querySelectorAll(`${GAL} [data-control-part="gallery-item"]`)].sort((a, b) => topOf(a) - topOf(b));
    const rowCount = () => rowEls().length;
    const posOf = r => rowEls().indexOf(r) + 1;
    const galWin = () => doc.querySelector(`${GAL} [data-control-part="gallery-window"]`);
    const projBtn = r => r.querySelector('[data-control-name="ComboBox2"] [role="button"][aria-haspopup]');
    const caseBtn = r => r.querySelector('[data-control-name="ComboBox4"] [role="button"][aria-haspopup]');
    const selText = b => norm(b && b.querySelector("li") ? b.querySelector("li").textContent : "");
    // NOTE: the control names are shifted (tbMon_1 is the Saturday column), so go by position, not name.
    const dayInputs = r => [...r.querySelectorAll('[data-control-name^="tb"]')]
        .filter(c => !/^tbTotal/.test(c.getAttribute("data-control-name")))
        .map(c => c.querySelector("input")).filter(Boolean);
    const totalInput = r => r.querySelector('[data-control-name^="tbTotal"] input');
    const addIcon = r => {
        const node = r.querySelector('[aria-label="Add Row"], [data-control-name^="iconAdd"]');
        if (!node) return null;
        const parent = node.closest('button,[role="button"],[tabindex="0"]');
        if (parent && r.contains(parent)) return parent;
        return node.querySelector('button,[role="button"],[tabindex="0"]') || node;
    };
    const noteIcons = r => [...r.querySelectorAll('[data-control-name^="Icon2"]')];
    const iconHasNote = c => /0,\s*0,\s*255/.test((c.querySelector("svg") || {}).getAttribute?.("fill") || "");

    async function getRow(pos) {
        let r = rowEls()[pos - 1];
        if (!r) {
            const w = galWin(); if (w) w.scrollTop = w.scrollHeight;
            r = await waitFor(() => rowEls()[pos - 1], 3000);
        }
        if (!r) throw new Error(`row ${pos} not rendered`);
        return r;
    }
    async function addRow() {
        const before = rowCount(), rows = rowEls(), last = rows[rows.length - 1];
        const win = galWin(), beforeHeight = win ? win.scrollHeight : 0;
        const icons = [...doc.querySelectorAll('[aria-label="Add Row"], [data-control-name^="iconAdd"]')]
            .map(node => {
                const parent = node.closest('button,[role="button"],[tabindex="0"]');
                return parent || node.querySelector('button,[role="button"],[tabindex="0"]') || node;
            })
            .filter((node, index, all) => all.indexOf(node) === index && isVisible(node));
        const icon = (last && addIcon(last)) || icons[icons.length - 1];
        if (!icon) throw new Error(`Add Row icon not found (grid rows seen: ${before}, Add Row icons on the page: ${icons.length})`);
        const addedRow = () => {
            const current = rowEls();
            return current.find(row => !rows.includes(row) && !selText(projBtn(row))) ||
                (current.length > before ? current[current.length - 1] : null);
        };
        const tries = [
            ["native click", () => icon.click()],
            ["pointer click", () => click(icon)],
            ["keyboard",     () => { icon.focus(); key(icon, "Enter", "Enter", 13); key(icon, " ", "Space", 32); }],
        ];
        for (const [name, go] of tries) {
            try { go(); } catch (e) { log(`Add Row ${name} failed: ${e.message}`); }
            if (await waitFor(addedRow, 5000)) {
                log(`row added via ${name}`);
                const w = galWin();
                if (w && w.scrollHeight > beforeHeight) w.scrollTop = w.scrollHeight;
                await sleep(500);
                const blank = rowEls().find(row => !selText(projBtn(row)));
                if (blank) return posOf(blank);
                if (rowCount() > before) return rowCount();
            }
        }
        throw new Error(`Add Row was clicked but no row appeared (grid rows: ${before}, Add Row icons: ${icons.length})`);
    }

    // ── dropdown handling (heuristic: popup markup was not available) ──
    const findSearch = () => [...doc.querySelectorAll("input")].find(i =>
        isVisible(i) && /find items|search/i.test((i.placeholder || "") + " " + (i.getAttribute("aria-label") || "")));
    async function openCombo(btn) {
        for (let i = 0; i < 3; i++) {
            if (btn.getAttribute("aria-expanded") === "true") return true;
            click(btn);
            if (await waitFor(() => btn.getAttribute("aria-expanded") === "true" || findSearch(), 1500)) return true;
        }
        return false;
    }
    function closeCombo() {
        const t = doc.activeElement || doc.body;
        t.dispatchEvent(new W.KeyboardEvent("keydown", { key: "Escape", code: "Escape", keyCode: 27, bubbles: true }));
    }
    function findOptions(text, exact, btn) {
        const t = lc(text);
        const ok = s => { s = lc(s); return exact ? s === t : s.startsWith(t) || s.includes(t); };
        // 1) The app's dropdown items: <ul><li><div><span class="itemTemplateLabel_...">P2501909 Name</span>
        let c = [...doc.querySelectorAll('li span[class*="itemTemplateLabel"]')].filter(el => ok(el.textContent) && isVisible(el));
        if (!c.length) {                       // 2) generic fallback: deepest visible element whose text matches
            c = [...doc.querySelectorAll("body *")].filter(el =>
                !["SCRIPT", "STYLE", "INPUT", "svg", "path"].includes(el.tagName) &&
                ok(el.textContent) &&
                !el.closest('[role="button"][aria-haspopup]') && !btn.contains(el) &&
                isVisible(el));
            c = c.filter(el => !c.some(o => o !== el && el.contains(o)));
        }
        if (!exact) c.sort((a, b) => (lc(b.textContent).startsWith(t) ? 1 : 0) - (lc(a.textContent).startsWith(t) ? 1 : 0));
        return c;
    }
    async function pick(btn, text, exact) {
        if (!(await openCombo(btn))) throw new Error("could not open the dropdown");
        const search = await waitFor(findSearch, 1200);
        if (search) { setInput(search, text, false); await sleep(1200); }
        const fresh = () => { const o = findOptions(text, exact, btn); return o.length ? o : null; };
        const target = () => (fresh() || [])[0];
        if (!(await waitFor(fresh, 5000))) { closeCombo(); throw new Error(`no dropdown item matching "${text}"`); }
        await sleep(500);                                   // let the filtered list settle, then re-read it
        const opts = fresh() || [];
        if (!opts.length) throw new Error(`dropdown item for "${text}" disappeared`);
        log(`dropdown item for "${text}": "${norm(opts[0].textContent)}" <${opts[0].tagName.toLowerCase()} class="${opts[0].className}">`);
        if (!exact && opts.filter(o => lc(o.textContent).startsWith(lc(text))).length > 1)
            info(`"${text}" matched several projects (${opts.slice(0, 3).map(o => norm(o.textContent)).join(" | ")}) - picked the first`);
        const selected = () => { const s = lc(selText(btn)); return exact ? s === lc(text) : s.includes(lc(text)); };
        const attempts = [
            ["click label",       () => { const o = target(); if (o) click(o); }],
            ["click list item",   () => { const o = target(); if (o) click(o.closest("li") || o); }],
            ["native li.click()", () => { const o = target(); if (o) (o.closest("li") || o).click(); }],
            ["keyboard Down+Enter", () => { const s = findSearch() || search; if (s) { s.focus(); key(s, "ArrowDown", "ArrowDown", 40); key(s, "Enter", "Enter", 13); } }],
        ];
        for (const [name, go] of attempts) {
            try { go(); } catch (e) { log(`${name} failed: ${e.message}`); }
            if (await waitFor(selected, 1500)) { log(`selected "${text}" via: ${name}`); return; }
            if (!fresh()) break;                            // popup closed without a selection
        }
        throw new Error(`clicked "${text}" but the selection did not change`);
    }
    async function pickAny(btn) {
        if (!(await openCombo(btn))) throw new Error("could not open the Case/Task/Event dropdown");
        const options = await waitFor(() => {
            const labels = [...doc.querySelectorAll('li span[class*="itemTemplateLabel"], [role="option"]')]
                .filter(isVisible)
                .map(el => norm(el.textContent))
                .filter(Boolean);
            return labels.length ? [...new Set(labels)] : null;
        }, 5000);
        if (!options) throw new Error("no available Case/Task/Event options were found");

        let lastError;
        for (const option of options) {
            try {
                await pick(btn, option, true);
                return option;
            } catch (e) {
                lastError = e;
            }
        }
        throw new Error(`could not select any Case/Task/Event option${lastError ? `: ${lastError.message}` : ""}`);
    }

    // ── day notes (popup markup unknown: type into whatever text box appears, then confirm) ──
    let notesBroken = false;
    const textBoxes = () => new Set([...doc.querySelectorAll("textarea, input[type='text'], input:not([type])")].filter(isVisible));
    async function setNote(row, dayIdx, text, label) {
        if (notesBroken) return;
        const icon = noteIcons(row)[dayIdx], target = icon && (icon.querySelector(".powerapps-icon") || icon);
        if (!target) { info(`${label}: note icon not found`); return; }
        const before = textBoxes();
        click(target);
        const box = await waitFor(() => [...textBoxes()].find(b => !before.has(b)), 3000);
        if (!box) { info(`${label}: no note box appeared after clicking the note icon - enter the note manually`); notesBroken = true; return; }
        setInput(box, text, false);
        await sleep(300);
        // The popup's Save is a Fluent button: <button class="fui-Button ..."><span>Save</span></button>
        // (the page header's SAVE is a different kind of button, so match on fui-Button).
        const isDisabled = b => b.disabled || b.getAttribute("aria-disabled") === "true";
        const findSave = () => [...doc.querySelectorAll("button.fui-Button")].find(b =>
            /^save$/i.test(norm(b.textContent)) && isVisible(b) && !b.closest(GAL));
        let confirmBtn = await waitFor(findSave, 3000);
        if (!confirmBtn) {                       // fallback: an OK/Done style button near the box, never climbing to the page header
            for (let n = box.parentElement; n && n !== doc.body && !n.querySelector(GAL) && !confirmBtn; n = n.parentElement) {
                confirmBtn = [...n.querySelectorAll('button,[role="button"]')].find(e =>
                    /^(ok|save|done|apply|submit|update|add|confirm)$/i.test(norm(e.textContent)) && isVisible(e));
            }
        }
        if (!confirmBtn) { info(`${label}: typed the note but found no Save button - confirm it manually, notes skipped from here on`); notesBroken = true; return; }
        if (isDisabled(confirmBtn)) {            // some apps only update on blur
            box.blur(); box.dispatchEvent(new W.Event("focusout", { bubbles: true }));
            await waitFor(() => !isDisabled(confirmBtn), 2000);
        }
        if (isDisabled(confirmBtn)) { info(`${label}: the popup's Save button stayed disabled - save the note manually, notes skipped from here on`); notesBroken = true; return; }
        const closed = () => !box.isConnected || !isVisible(box) || !confirmBtn.isConnected;
        const saveTries = [
            ["click", () => click(confirmBtn)],
            ["native click", () => confirmBtn.click()],
            ["click label", () => click(confirmBtn.querySelector("span") || confirmBtn)],
        ];
        let saved = false;
        for (const [name, go] of saveTries) {
            try { go(); } catch (e) { log(`note Save ${name} failed: ${e.message}`); }
            if (await waitFor(closed, 1500)) { saved = true; log(`${label}: note saved via ${name}`); break; }
        }
        if (!saved) { info(`${label}: clicked the popup's Save but the popup did not close - save it manually, notes skipped from here on`); notesBroken = true; return; }
        await sleep(300);
        if (!iconHasNote(noteIcons(row)[dayIdx])) info(`${label}: note icon did not turn blue - check that the note was stored`);
    }

    // ── fill one payload row ──
    const claimedRows = new Set();
    async function fillRow(r) {
        let row = rowEls().find(candidate => {
            const pos = posOf(candidate);
            if (claimedRows.has(pos)) return false;
            const p = lc(selText(projBtn(candidate))), c = lc(selText(caseBtn(candidate)));
            return p && p.startsWith(lc(r.project)) && c === lc(r.caseTask || "");
        });
        let pos = row ? posOf(row) : null;
        if (!row) {
            row = rowEls().find(candidate =>
                !claimedRows.has(posOf(candidate)) && !selText(projBtn(candidate)));
            if (row) pos = posOf(row);
        }
        if (row) claimedRows.add(pos);
        if (!row) {
            pos = await addRow();
            row = await getRow(pos);
            claimedRows.add(pos);
        }

        if (!selText(projBtn(row))) {
            await pick(projBtn(row), r.project, false);
            await sleep(1000);                   // case list loads after the project is chosen
            row = await getRow(pos);
            if (r.caseTask) {
                try { await pick(caseBtn(row), r.caseTask, true); }
                catch (e) {
                    try {
                        const selected = await pickAny(caseBtn(row));
                        info(`${r.id}: "${r.caseTask}" was unavailable; selected "${selected}" instead`);
                    } catch (fallbackError) {
                        warn(`${r.id}: "${r.caseTask}" was unavailable and no fallback could be selected (${fallbackError.message})`);
                    }
                }
            }
        }
        const inputsRow = await getRow(pos);
        const inputs = dayInputs(inputsRow);
        if (inputs.length !== 7) throw new Error(`expected 7 day inputs, found ${inputs.length}`);
        for (let i = 0; i < 7; i++) {
            const cur = parseFloat(inputs[i].value) || 0;
            if (Math.abs(cur - r.hours[i]) > 1e-9) { setInput(inputs[i], r.hours[i]); await sleep(150); }
        }
        await sleep(300);
        const tot = totalInput(inputsRow), want = r.hours.reduce((a, b) => a + b, 0);
        if (tot && Math.abs((parseFloat(tot.value) || 0) - want) > 0.005)
            warn(`${r.id}: row total shows ${tot.value}, expected ${want.toFixed(2)}`);
        const bill = inputsRow.querySelector('[data-control-name="Text1"]');
        if (bill && isVisible(bill) && norm(bill.textContent)) warn(`${r.id}: app says "${norm(bill.textContent)}"`);

        if (O.fillNotes) {
            for (let i = 0; i < 7; i++) {
                if (r.hours[i] > 0 && r.notes[i]) { await setNote(await getRow(pos), i, r.notes[i], `${r.id} ${P.days[i]}`); }
            }
        }
    }

    // ── run ──
    const m = doc.body.innerText.match(/Week:\s*(\d{1,2})\/(\d{1,2})\/(\d{4})/);
    if (m) {
        const shown = `${m[3]}-${m[1].padStart(2, "0")}-${m[2].padStart(2, "0")}`;
        if (shown !== P.weekStart) { alert(`Week mismatch: the app shows ${shown} but the data is for ${P.weekStart}. Nothing was changed.`); return; }
    } else info("Could not read the Week label - continuing");
    if (!doc.querySelector(GAL)) { alert("Timesheet grid not found (galleryTimeCard_1). Is the Project Hours tab open?"); return; }

    log(`${O.dryRun ? "DRY RUN - " : ""}week ${P.weekStart}, ${P.rows.length} row(s)`);
    for (const [i, r] of P.rows.entries()) {
        log(`${i + 1}/${P.rows.length} ${r.id} -> search "${r.project}" | ${r.caseTask || "(no case)"} | Sat..Fri = ${r.hours.join(", ")}`);
        r.notes.forEach((n, d) => { if (n) log(`      ${P.days[d]} note: ${n}`); });
        if (O.dryRun) continue;
        try { await fillRow(r); } catch (e) {
            warn(`${r.id}: ${e.message}`);
            warn(`Stopped after row ${i + 1}; remaining projects were not attempted.`);
            break;
        }
    }

    let saved = false;
    if (!O.dryRun && O.autoSave && !warns.length) {
        const saveBtn = () => [...doc.querySelectorAll('button,[role="button"]')].find(e => lc(e.textContent) === "save");
        const disabled = e => e.disabled || e.getAttribute("aria-disabled") === "true" || !!e.closest('[aria-disabled="true"]');
        const b = await waitFor(() => { const x = saveBtn(); return x && !disabled(x) ? x : null; }, 8000);
        if (b) { click(b); saved = true; log("SAVE clicked"); }
        else warn("SAVE is disabled or was not found - review the rows (empty case?) and press SAVE yourself");
    }
    const lines = [];
    if (O.dryRun) lines.push(`Dry run finished (${P.rows.length} rows planned). Set dryRun to false in the Obsidian script to apply.`);
    else lines.push(saved ? "Filled and SAVED. Please review the grid, then submit." : "Filled but NOT saved.");
    if (warns.length) lines.push("Problems:\n- " + warns.join("\n- "));
    if (infos.length) lines.push("Check:\n- " + infos.join("\n- "));
    const msg = lines.join("\n\n");
    log(msg); alert(msg);
}

// ═════════════════════════════════════════════════════════════════════════════
// PART 1 — Obsidian side
// ═════════════════════════════════════════════════════════════════════════════
const file = app.workspace.getActiveFile();
if (!file) { notify("No active note."); return; }
const raw = await app.vault.read(file);

// Week = taken from the note title "P0000000 - Timesheet - MM.DD - MM.DD" (first date = start of the week).
// The title has no year, so use the year that puts that date closest to today.
function weekFromTitle(title) {
    const m = title.match(/(\d{1,2})\.(\d{1,2})\s*-\s*(\d{1,2})\.(\d{1,2})/);
    if (!m) return null;
    const mm = +m[1], dd = +m[2], now = new Date();
    let best = null;
    for (let y = now.getFullYear() - 1; y <= now.getFullYear() + 1; y++) {
        const c = new Date(y, mm - 1, dd);
        if (c.getMonth() !== mm - 1) continue;            // invalid date (e.g. 02.30)
        if (!best || Math.abs(c - now) < Math.abs(best - now)) best = c;
    }
    return best;
}

let weekStartDate, weekSource;
if (WEEK_START) { weekStartDate = new Date(WEEK_START + "T00:00:00"); weekSource = "WEEK_START setting"; }
else if ((weekStartDate = weekFromTitle(file.basename))) { weekSource = "note title"; }
else {
    weekStartDate = weekSaturday(new Date()); weekStartDate.setDate(weekStartDate.getDate() - 7);
    weekSource = "last completed week (note title has no MM.DD - MM.DD)";
}
if (weekStartDate.getDay() !== 6) {                       // weeks run Sat–Fri
    const snapped = weekSaturday(weekStartDate);
    notify(`Week start ${iso(weekStartDate)} is not a Saturday - using ${iso(snapped)} instead.`);
    weekStartDate = snapped;
}
const weekStart = iso(weekStartDate);

const merged = {};   // "source project ID|case/task/event" -> row
for (const data of extractTimekeepBlocks(raw)) {
    for (const { name, start, hours, note } of collectLeaves(data.entries)) {
        const day = new Date(start.getFullYear(), start.getMonth(), start.getDate());
        if (iso(weekSaturday(day)) !== weekStart) continue;
        const id = name.trim().toUpperCase();
        const { search, caseTask } = resolveProject(name);
        const key = `${id}|${(caseTask || "").toLowerCase()}`;
        const row = merged[key] ||= { id, project: search, caseTask, hours: Array(7).fill(0), notes: Array.from({ length: 7 }, () => []) };
        const c = colIndex(day);
        row.hours[c] += hours;
        if (note) row.notes[c].push({ t: start.getTime(), text: note });
    }
}

const rows = Object.values(merged).map(r => ({
    id: r.id,
    project: r.project,
    caseTask: r.caseTask,
    hours: r.hours.map(h => Number(h.toFixed(HOUR_DECIMALS))),
    notes: r.notes.map(a => [...new Set(a.sort((x, y) => x.t - y.t).map(n => n.text))].join(", "))
})).filter(r => r.hours.some(h => h > 0)).sort((a, b) => a.id.localeCompare(b.id));

if (!rows.length) { notify(`No Timekeep entries found for the week starting ${weekStart} (from ${weekSource}).`); return; }

const payload = { weekStart, days: ["Sat", "Sun", "Mon", "Tue", "Wed", "Thu", "Fri"], rows };
const script = `(${browserMain.toString()})(${JSON.stringify(payload)}, ${JSON.stringify(BROWSER_OPTS)});`;
await navigator.clipboard.writeText(script);

const total = rows.reduce((s, r) => s + r.hours.reduce((a, b) => a + b, 0), 0);
const ignoredTxt = Object.entries(ignored).map(([n, h]) => `${n} ${h.toFixed(2)} h`).join(", ");
notify(`Copied ${rows.length} rows (${total.toFixed(2)} h) for week of ${weekStart} (${weekSource})${BROWSER_OPTS.dryRun ? " [DRY RUN]" : ""}.` +
       `\nIn Power Apps, paste into the Timesheet loader panel and click Run.`);