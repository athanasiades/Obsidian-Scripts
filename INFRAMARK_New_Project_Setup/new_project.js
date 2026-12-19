// ═══════════════════════════════════════════════════════════════════════════
//  INFRAMARK – New Project Setup          (QuickAdd user script)
//
//  Creates a new project everywhere in one go:
//    1. Obsidian  – project folder (+Completed/Meetings/Reference), Status note and
//                   Activity Log from the Templater templates, PLATFORM_MAP entry
//                   in processTasks.js
//    2. OneDrive  – project folder
//    3. Outlook   – Inbox sub-folder, colour category, 2 rules   (outlook_setup.ps1)
//    4. Wrike     – project launched from the blueprint in your folder (REST API)
//    5. Edge      – NetSuite link + SharePoint folder (browser_setup.js, Playwright),
//                   then bookmarks City ▸ Project ID (edge_bookmarks.js)
//
//  Every step is independent: if one fails the rest still run, and a summary
//  at the end lists what worked and what needs a manual look.
//
//  Settings: config.json (same folder).  Setup instructions: README.md
// ═══════════════════════════════════════════════════════════════════════════

const fs = require('fs');
const path = require('path');
const cp = require('child_process');

// ───────────────────────────── pure helpers (unit-tested) ─────────────────────────────

const NAME_RE = /^P\d{7} - \S.*$/;
const BAD_CHARS_RE = /[\\\/:*?"<>|]/;

function validateProjectName(name) {
    const n = String(name || '').trim();
    if (!NAME_RE.test(n)) return { error: 'Name must look like "P1234567 - Description".' };
    if (BAD_CHARS_RE.test(n)) return { error: 'Name contains characters that are not allowed in folder names (\\ / : * ? " < > |).' };
    if (/[. ]$/.test(n)) return { error: 'Name must not end with a space or a period.' };
    const pid = n.slice(0, 8);
    return { name: n, pid, key: pid.slice(-4), tag: '#' + pid };
}

function expandEnv(s) {
    return String(s).replace(/%([^%]+)%/g, (_, v) => process.env[v] ?? `%${v}%`);
}

// Index range of the body of `const PLATFORM_MAP = { ... }` (skips comments / strings).
function platformMapBounds(src) {
    const m = /const\s+PLATFORM_MAP\s*=\s*\{/.exec(src);
    if (!m) throw new Error('PLATFORM_MAP not found in processTasks.js');
    const open = m.index + m[0].length;
    let i = open, depth = 1;
    while (i < src.length && depth > 0) {
        const c = src[i], n = src[i + 1];
        if (c === '/' && n === '/') { while (i < src.length && src[i] !== '\n') i++; continue; }
        if (c === '/' && n === '*') { i = src.indexOf('*/', i + 2); if (i < 0) break; i += 2; continue; }
        if (c === "'" || c === '"' || c === '`') {
            const q = c; i++;
            while (i < src.length && src[i] !== q) { if (src[i] === '\\') i++; i++; }
            i++; continue;
        }
        if (c === '{') depth++;
        else if (c === '}') depth--;
        i++;
    }
    if (depth !== 0) throw new Error('Could not find the end of PLATFORM_MAP');
    return { open, close: i - 1 };
}

// Returns { src, status: 'added' | 'exists' } or throws on a conflicting key.
function addPlatformMapEntry(src, name, pid) {
    const key = pid.slice(-4);
    const tag = '#' + pid;
    const eol = src.includes('\r\n') ? '\r\n' : '\n';
    const { open, close } = platformMapBounds(src);
    const body = src.slice(open, close);

    const keyRe = new RegExp(`^[ \\t]*['"]${key}['"]\\s*:\\s*\\{([^}]*)\\}`, 'gm');
    let m, lastTag = null;
    while ((m = keyRe.exec(body))) {
        const t = /TAG\s*:\s*['"]([^'"]+)['"]/.exec(m[1]);
        if (t) lastTag = t[1];
    }
    if (lastTag !== null) {
        if (lastTag === tag) return { src, status: 'exists' };
        throw new Error(`PLATFORM_MAP key '${key}' already maps to ${lastTag} – not changed. Resolve manually.`);
    }

    const lineStart = src.lastIndexOf('\n', close) + 1;
    const beforeBrace = src.slice(lineStart, close);
    if (beforeBrace.trim() !== '') throw new Error('Unexpected PLATFORM_MAP layout (closing brace is not on its own line).');
    const block = [
        `    // ${name}`,
        `    '${key}': {`,
        `        TAG     : '${tag}',`,
        `    },`,
    ].join(eol) + eol;
    return { src: src.slice(0, lineStart) + block + src.slice(lineStart), status: 'added' };
}

// Manual fallback when Templater is unavailable: drop <% %> blocks.
function stripTemplater(raw) {
    return raw.replace(/<%[\s\S]*?%>\s*\r?\n?/g, '');
}

// ───────────────────────────── process helper ─────────────────────────────

function run(cmd, args, opts = {}) {
    return new Promise((resolve, reject) => {
        let out = '', err = '';
        const child = cp.spawn(cmd, args, { windowsHide: true, ...opts });
        child.stdout.on('data', d => { out += d.toString(); });
        child.stderr.on('data', d => { err += d.toString(); });
        child.on('error', reject);
        child.on('close', code => resolve({ code, stdout: out, stderr: err }));
    });
}

function parseResult(stdout) {
    const lines = stdout.split(/\r?\n/).filter(l => l.startsWith('RESULT:'));
    if (!lines.length) return null;
    try { return JSON.parse(lines[lines.length - 1].slice(7)); } catch (e) { return null; }
}

// ───────────────────────────── main ─────────────────────────────

async function entry(params) {
    const { app, quickAddApi, obsidian } = params;
    const Notice = obsidian.Notice;
    const moment = window.moment;

    // ── config ──
    const adapter = app.vault.adapter;
    const basePath = adapter.getBasePath ? adapter.getBasePath() : '';
    const CONFIG_REL = 'Athanasiades/3.1 Supporting/Scripts/INFRAMARK_New_Project_Setup/config.json';
    const cfg = JSON.parse(await adapter.read(CONFIG_REL));
    const scriptDirRel = cfg.vault.scriptDir;
    const scriptDirAbs = path.join(basePath, ...scriptDirRel.split('/'));

    // ── 1) prompts ──
    let v;
    let header = 'Project name  (P1234567 - Description)';
    while (true) {
        const raw = await quickAddApi.inputPrompt(header, 'P2603552 - Allsouth - Lake Lanier PH1 LS3');
        if (raw === null || raw === undefined) return;
        v = validateProjectName(raw);
        if (!v.error) break;
        header = `${v.error}  Try again:`;
    }
    const { name, pid, key, tag } = v;

    let state;
    header = 'State – 2-letter code (e.g. GA)';
    while (true) {
        const raw = await quickAddApi.inputPrompt(header, 'GA');
        if (raw === null || raw === undefined) return;
        state = String(raw).trim().toUpperCase();
        if (/^[A-Z]{2}$/.test(state)) break;
        header = 'Enter exactly 2 letters (e.g. GA):';
    }

    let city;
    header = 'City';
    while (true) {
        const raw = await quickAddApi.inputPrompt(header, 'Gainesville');
        if (raw === null || raw === undefined) return;
        city = String(raw).trim();
        if (city && !BAD_CHARS_RE.test(city)) break;
        header = 'City is required (no \\ / : * ? " < > |):';
    }

    new Notice(`Setting up ${name} …`, 5000);
    const results = [];
    const ctx = { statusFile: null };
    async function step(label, fn) {
        try {
            const detail = await fn();
            results.push({ label, ok: true, detail: detail || '' });
        } catch (e) {
            console.error(`[New Project] ${label} failed`, e);
            results.push({ label, ok: false, detail: String(e && e.message || e) });
        }
        new Notice(`${results[results.length - 1].ok ? '✅' : '❌'} ${label}`, 3000);
    }

    // sanity: right vault?
    if (cfg.vault.expectedBasePath && basePath && path.resolve(basePath).toLowerCase() !== path.resolve(cfg.vault.expectedBasePath).toLowerCase()) {
        new Notice(`⚠️ Vault is at ${basePath}, expected ${cfg.vault.expectedBasePath}`, 8000);
    }

    // ═════════ 2) OBSIDIAN ═════════
    const projFolder = `${cfg.vault.projectsRoot}/${name}`;

    await step('Obsidian: project folders', async () => {
        const parts = projFolder.split('/');
        let cur = '';
        for (const p of parts) {
            cur = cur ? `${cur}/${p}` : p;
            if (!app.vault.getAbstractFileByPath(cur)) await app.vault.createFolder(cur);
        }
        for (const sub of cfg.vault.subfolders) {
            const sp = `${projFolder}/${sub}`;
            if (!app.vault.getAbstractFileByPath(sp)) await app.vault.createFolder(sp);
        }
        return projFolder;
    });

    async function createFromTemplate(templateBasename, finalName) {
        const tpl = app.vault.getAbstractFileByPath(`${cfg.vault.templatesDir}/${templateBasename}.md`)
            || app.vault.getFiles().find(f => f.extension === 'md' && f.basename === templateBasename);
        if (!tpl) throw new Error(`Template "${templateBasename}" not found in the vault`);
        const finalPath = `${projFolder}/${finalName}.md`;
        if (app.vault.getAbstractFileByPath(finalPath)) return `${finalName}.md already exists – left untouched`;

        const raw = await app.vault.read(tpl);
        const templater = app.plugins?.plugins?.['templater-obsidian']?.templater;

        if (/<%/.test(raw) && templater && typeof templater.overwrite_file_commands === 'function') {
            // Feed the project id into the template's prompt so it does not ask again.
            const injected = raw.replace(/await\s+tp\.system\.prompt\([^)]*\)/g, JSON.stringify(pid));
            const tmp = await app.vault.create(`${projFolder}/__new_${Date.now()}.md`, injected);
            try {
                await templater.overwrite_file_commands(tmp);   // may rename the note (Status template does)
                if (tmp.path.includes('/__new_')) await app.fileManager.renameFile(tmp, finalPath);
                return tmp;
            } catch (e) {
                console.warn('[New Project] Templater failed, using manual fallback', e);
                try { await app.vault.delete(tmp); } catch (_) { /* ignore */ }
            }
        }
        return await app.vault.create(finalPath, stripTemplater(raw));
    }

    const today = moment().format('YYYY-MM-DD');
    await step('Obsidian: Status note', async () => {
        const f = await createFromTemplate(cfg.vault.statusTemplate, `${pid} -  STATUS - ${today}`);
        if (typeof f === 'string') return f;
        ctx.statusFile = f;
        return f.path;
    });
    await step('Obsidian: Activity Log', async () => {
        const f = await createFromTemplate(cfg.vault.activityLogTemplate, `${pid} Activity Log`);
        return typeof f === 'string' ? f : f.path;
    });

    await step('Obsidian: processTasks.js PLATFORM_MAP', async () => {
        let tfile = app.vault.getFiles().find(f => f.name === cfg.vault.processTasksName);
        let src;
        const read = async () => tfile ? app.vault.read(tfile) : adapter.read(cfg.vault.processTasksFallbackPath);
        const write = async (s) => tfile ? app.vault.modify(tfile, s) : adapter.write(cfg.vault.processTasksFallbackPath, s);
        if (!tfile && !(await adapter.exists(cfg.vault.processTasksFallbackPath))) {
            throw new Error(`${cfg.vault.processTasksName} not found – set vault.processTasksFallbackPath in config.json`);
        }
        src = await read();
        const r = addPlatformMapEntry(src, name, pid);
        if (r.status === 'exists') return `'${key}' already present`;
        const bakDir = `${scriptDirRel}/backups`;
        if (!(await adapter.exists(bakDir))) await adapter.mkdir(bakDir);
        await adapter.write(`${bakDir}/processTasks.js.bak`, src);
        await write(r.src);
        return `added '${key}' → ${tag}`;
    });

    // ═════════ 3) ONEDRIVE ═════════
    await step('OneDrive: project folder', async () => {
        const root = expandEnv(cfg.oneDriveProjectsRoot);
        if (!fs.existsSync(root)) throw new Error(`Folder not found: ${root}`);
        const target = path.join(root, name);
        if (fs.existsSync(target)) return `already exists: ${target}`;
        fs.mkdirSync(target);
        return target;
    });

    // ═════════ 4) OUTLOOK ═════════
    await step('Outlook: folder, category, rules', async () => {
        const args = ['-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', path.join(scriptDirAbs, 'outlook_setup.ps1'),
            '-ProjectName', name, '-ProjectId', pid, '-MyEmail', cfg.myEmail, '-StoreMatch', cfg.outlook.storeMatch || ''];
        if (cfg.outlook.alsoCreateSendRule) args.push('-AlsoSendRule');
        const r = await run('powershell.exe', args);
        const res = parseResult(r.stdout);
        if (!res) throw new Error(`No result from outlook_setup.ps1. ${r.stderr || r.stdout}`.slice(0, 600));
        if (!res.ok) throw new Error(res.error);
        return res.messages.join('; ');
    });

    // ═════════ 5) WRIKE ═════════
    await step('Wrike: project from blueprint', async () => {
        return await createWrikeProject(app, obsidian, cfg, name);
    });

    // ═════════ 6) BROWSER (NetSuite + SharePoint) ═════════
    let web = null;
    await step('Browser: NetSuite + SharePoint', async () => {
        const nodeCmd = cfg.browser.nodePath || 'node';
        const args = [path.join(scriptDirAbs, 'browser_setup.js'),
            '--config', path.join(scriptDirAbs, 'config.json'),
            '--pid', pid, '--name', name, '--state', state, '--city', city];
        new Notice('Edge will open for NetSuite / SharePoint – sign in if asked.', 8000);
        const r = await run(nodeCmd, args, { cwd: scriptDirAbs });
        web = parseResult(r.stdout);
        if (!web) throw new Error(`No result from browser_setup.js. ${r.stderr || r.stdout}`.slice(0, 800));
        const bits = [];
        if (web.netsuite?.ok) bits.push('NetSuite link captured'); else throw new Error(`NetSuite: ${web.netsuite?.error || 'failed'}${web.sharepoint?.ok ? '' : ` | SharePoint: ${web.sharepoint?.error || 'failed'}`}`);
        if (web.sharepoint?.ok) bits.push('SharePoint folder created'); else throw new Error(`SharePoint: ${web.sharepoint?.error || 'failed'}`);
        return bits.join(', ');
    });

    // ═════════ 7) EDGE BOOKMARKS ═════════
    await step('Edge: bookmarks', async () => {
        const items = [];
        if (web?.netsuite?.ok) items.push({ name: `NetSuite - ${pid}`, url: web.netsuite.url });
        if (web?.sharepoint?.ok) items.push({ name: `SharePoint - ${name}`, url: web.sharepoint.url });
        if (!items.length) throw new Error('No links to bookmark (NetSuite / SharePoint steps failed).');

        let closedEdge = false;
        const running = async () => (await run('tasklist', ['/FI', 'IMAGENAME eq msedge.exe', '/NH'])).stdout.toLowerCase().includes('msedge.exe');
        if (await running()) {
            const mode = String(cfg.edge.forceCloseEdge);
            let close = mode === 'true';
            if (mode === 'ask') {
                close = await quickAddApi.yesNoPrompt('Close Edge to save bookmarks?',
                    'Edge must be closed so the bookmarks file can be edited safely. Close Edge now? (Tabs are restored when you reopen it; unsaved form data is lost.)');
            }
            if (!close) throw new Error(`Edge is running – bookmarks NOT saved. Links: ${items.map(i => i.url).join('  |  ')}`);
            await run('taskkill', ['/F', '/T', '/IM', 'msedge.exe']);
            await new Promise(r => setTimeout(r, 2500));
            closedEdge = true;
        }
        const payload = Buffer.from(JSON.stringify({
            file: expandEnv(cfg.edge.bookmarksFile), city, pid, items,
        })).toString('base64');
        const r = await run(cfg.browser.nodePath || 'node', [path.join(scriptDirAbs, 'edge_bookmarks.js'), '--payload', payload], { cwd: scriptDirAbs });
        const res = parseResult(r.stdout);
        if (closedEdge) cp.spawn('cmd', ['/c', 'start', '', 'msedge'], { detached: true, stdio: 'ignore', windowsHide: true }).unref();
        if (!res) throw new Error(`No result from edge_bookmarks.js. ${r.stderr || r.stdout}`.slice(0, 600));
        if (!res.ok) throw new Error(res.error);
        return res.message;
    });

    // ═════════ summary ═════════
    const lines = results.map(r => `${r.ok ? '✅' : '❌'} ${r.label}${r.detail ? ' — ' + r.detail : ''}`);
    try {
        const logDir = `${scriptDirRel}/logs`;
        if (!(await adapter.exists(logDir))) await adapter.mkdir(logDir);
        await adapter.write(`${logDir}/${pid}_${moment().format('YYYYMMDD-HHmmss')}.log`, `${name}\n${state} / ${city}\n\n${lines.join('\n')}\n`);
    } catch (e) { console.warn('could not write log', e); }

    if (ctx.statusFile) { try { await app.workspace.getLeaf(false).openFile(ctx.statusFile); } catch (_) { /* ignore */ } }
    const failed = results.filter(r => !r.ok).length;
    new Notice(failed ? `${name}: finished with ${failed} problem(s)` : `${name}: all done ✅`, 8000);
    await quickAddApi.infoDialog(failed ? 'Project setup finished with problems' : 'Project setup complete', lines);
}

// ───────────────────────────── Wrike ─────────────────────────────

async function createWrikeProject(app, obsidian, cfg, name) {
    const settingsFile = app.vault.getFiles().find(f => f.extension === 'md' && f.basename === cfg.wrike.settingsNote);
    if (!settingsFile) throw new Error(`Note "${cfg.wrike.settingsNote}" not found (it holds wrike_token)`);
    const fm = app.metadataCache.getFileCache(settingsFile)?.frontmatter || {};
    const TOKEN = fm.wrike_token;
    const HOST = fm.wrike_host || 'www.wrike.com';
    if (!TOKEN) throw new Error('wrike_token missing in the note properties');

    async function call(method, p, params = {}) {
        const url = new URL(`https://${HOST}/api/v4${p}`);
        const enc = v => (typeof v === 'string' ? v : JSON.stringify(v));
        const headers = { Authorization: `Bearer ${TOKEN}` };
        let body;
        if (method === 'GET') for (const [k, val] of Object.entries(params)) url.searchParams.set(k, enc(val));
        else {
            body = new URLSearchParams(Object.entries(params).map(([k, val]) => [k, enc(val)])).toString();
            headers['Content-Type'] = 'application/x-www-form-urlencoded';
        }
        const r = await obsidian.requestUrl({ url: url.toString(), method, headers, body, throw: false });
        let json = null; try { json = r.json; } catch (_) { /* ignore */ }
        if (r.status !== 200) throw new Error(`Wrike ${r.status}: ${json?.errorDescription || json?.error || 'request failed'} (${method} ${p})`);
        return json;
    }

    // parent folder (same folder the Resource Hours note uses)
    let parentId = fm.wrike_folder_id || '';
    if (!parentId) {
        const permalink = fm.wrike_folder_permalink;
        if (!permalink) throw new Error('wrike_folder_id / wrike_folder_permalink missing in the note properties');
        const f = await call('GET', '/folders', { permalink });
        parentId = f.data?.[0]?.id;
        if (!parentId) throw new Error('Could not resolve the Wrike folder permalink');
    }
    const parent = (await call('GET', `/folders/${parentId}`)).data?.[0];
    const parentTitle = parent?.title || parentId;

    // already there?
    const kids = (await call('GET', `/folders/${parentId}/folders`, { descendants: false })).data || [];
    const existing = kids.find(k => (k.title || '').trim().toLowerCase() === name.toLowerCase());
    if (existing) return `already exists in "${parentTitle}": ${existing.permalink || existing.id}`;

    // blueprint
    const bps = (await call('GET', '/folder_blueprints')).data || [];
    const want = cfg.wrike.blueprintTitle.trim().toLowerCase();
    const bp = bps.find(b => (b.title || '').trim().toLowerCase() === want);
    if (!bp) throw new Error(`Blueprint "${cfg.wrike.blueprintTitle}" not found. Available: ${bps.map(b => b.title).slice(0, 15).join(' | ')}`);

    const launched = await call('POST', `/folder_blueprints/${bp.id}/launch_async`, { parent: parentId, title: name });
    const jobId = launched.data?.[0]?.id;
    if (!jobId) throw new Error('Wrike did not return an async job id');

    let status = '';
    for (let i = 0; i < 60; i++) {
        await new Promise(r => setTimeout(r, 2000));
        const j = (await call('GET', `/async_job/${jobId}`)).data?.[0];
        status = j?.status || '';
        if (status === 'COMPLETED') break;
        if (status === 'FAILED') throw new Error('Wrike blueprint launch failed');
    }
    if (status !== 'COMPLETED') throw new Error('Wrike blueprint launch timed out (still running – check Wrike)');

    const after = (await call('GET', `/folders/${parentId}/folders`, { descendants: false })).data || [];
    const created = after.find(k => (k.title || '').trim().toLowerCase() === name.toLowerCase());
    return `created in "${parentTitle}"${created?.permalink ? ': ' + created.permalink : ''}`;
}

module.exports = {
    entry,
    helpers: { validateProjectName, platformMapBounds, addPlatformMapEntry, stripTemplater, expandEnv, parseResult },
};
