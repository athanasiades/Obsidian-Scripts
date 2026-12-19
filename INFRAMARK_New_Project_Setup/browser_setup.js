// ═══════════════════════════════════════════════════════════════════════════
//  browser_setup.js  –  Playwright, driven by new_project.js
//
//  Uses Microsoft Edge with a DEDICATED automation profile (config.browser.
//  automationProfileDir), so your normal Edge can stay open.
//
//    node browser_setup.js --login                       first-time sign-in (NetSuite + SharePoint)
//    node browser_setup.js --config <config.json> --pid P2603552 --name "<project name>"
//                          --state GA --city Gainesville [--dry-run]
//
//  1. NetSuite    : search  cl:<pid>  → URL of the project record
//  2. SharePoint  : copy "2 - Folder Template" to  Projects/<state>/<city>/<project name>
//                   (done through SharePoint's REST API from the signed-in page; same
//                    result as Copy to… + Rename in the UI, but not click-fragile)
//
//  Prints one line:  RESULT:{"netsuite":{ok,url|error},"sharepoint":{ok,url|error}}
// ═══════════════════════════════════════════════════════════════════════════

const fs = require('fs');
const path = require('path');

const log = (...a) => console.error('[browser]', ...a);

function arg(name, def = '') {
    const i = process.argv.indexOf(`--${name}`);
    return i >= 0 && i + 1 < process.argv.length && !process.argv[i + 1].startsWith('--') ? process.argv[i + 1] : def;
}
const flag = n => process.argv.includes(`--${n}`);
const expandEnv = s => String(s).replace(/%([^%]+)%/g, (_, v) => process.env[v] ?? `%${v}%`);

// ── pure helpers (unit-tested) ──
function pickByName(names, wanted, mode) {
    const w = wanted.trim().toLowerCase();
    const list = names.map(n => ({ n, l: n.trim().toLowerCase() }));
    let hit;
    if (mode === 'state') {
        hit = list.find(x => x.l === w)
            || list.find(x => new RegExp(`^${w}(?![a-z])`).test(x.l))
            || list.find(x => new RegExp(`(^|[^a-z])${w}([^a-z]|$)`).test(x.l));
    } else {
        hit = list.find(x => x.l === w) || list.find(x => x.l.startsWith(w)) || list.find(x => x.l.includes(w));
    }
    return hit ? hit.n : null;
}
function folderViewUrl(origin, siteServerRelative, folderServerRelative) {
    return `${origin}${siteServerRelative}/Shared%20Documents/Forms/AllItems.aspx?id=${encodeURIComponent(folderServerRelative)}`;
}

async function main() {
    const cfg = JSON.parse(fs.readFileSync(arg('config', path.join(__dirname, 'config.json')), 'utf8'));
    const b = cfg.browser;
    const loginMs = (b.loginWaitMinutes || 5) * 60 * 1000;
    let chromium;
    try { ({ chromium } = require('playwright-core')); }
    catch (e) { throw new Error('playwright-core is not installed. Run:  npm install  (in the INFRAMARK_New_Project_Setup folder)'); }

    const profileDir = expandEnv(b.automationProfileDir);
    fs.mkdirSync(profileDir, { recursive: true });
    const ctx = await chromium.launchPersistentContext(profileDir, {
        channel: 'msedge', headless: false, viewport: null, args: ['--no-first-run', '--no-default-browser-check'],
    });

    // ── first-time login helper ──
    if (flag('login')) {
        const p1 = ctx.pages()[0] || await ctx.newPage();
        await p1.goto(b.netsuiteUrl);
        const p2 = await ctx.newPage();
        await p2.goto(b.sharepointSite);
        log('Sign in to NetSuite and SharePoint, then close the browser window.');
        await new Promise(res => ctx.on('close', res));
        console.log('RESULT:' + JSON.stringify({ login: 'done' }));
        return;
    }

    const pid = arg('pid'), name = arg('name'), state = arg('state'), city = arg('city');
    const dry = flag('dry-run');
    if (!pid || !name || !state || !city) throw new Error('Missing --pid/--name/--state/--city');
    const out = { netsuite: { ok: false }, sharepoint: { ok: false } };

    // ── 1) NetSuite ──
    try {
        const page = await ctx.newPage();
        await page.goto(b.netsuiteUrl, { waitUntil: 'domcontentloaded' });
        log('NetSuite: waiting for the search box (sign in if prompted) …');
        const box = page.locator('input[placeholder="Search"]')
            .or(page.locator('xpath=/html/body/div[1]/div[2]/div/div[1]/div[2]/input')).first();
        await box.waitFor({ state: 'visible', timeout: loginMs });
        await box.click();
        await box.fill(`cl:${pid}`);
        await box.press('Enter');

        const exact = new RegExp(`^\\s*${pid}\\s*$`);
        const link = page.locator('a.dottedlink', { hasText: exact })
            .or(page.locator('xpath=/html/body/div[1]/div[4]/form[2]/div[1]/table/tbody/tr[1]/td[4]/a')).first();
        await link.waitFor({ state: 'visible', timeout: 45000 });
        const href = await link.getAttribute('href');
        if (!href) throw new Error('Result link has no href');
        out.netsuite = { ok: true, url: new URL(href, page.url()).href };
        log('NetSuite link:', out.netsuite.url);
        await page.close();
    } catch (e) {
        out.netsuite = { ok: false, error: String(e.message || e).split('\n')[0] };
    }

    // ── 2) SharePoint ──
    try {
        const origin = new URL(b.sharepointSite).origin;
        const siteRel = new URL(b.sharepointSite).pathname.replace(/\/$/, '');        // /sites/IMK/AI_Projects
        const root = b.sharepointProjectsFolder;                                         // /sites/IMK/AI_Projects/Shared Documents/Projects
        const page = await ctx.newPage();
        await page.goto(b.sharepointSite, { waitUntil: 'domcontentloaded' });
        log('SharePoint: waiting for sign-in …');
        await page.waitForURL(u => u.origin === origin && !/login|oauth2|signin/i.test(u.pathname), { timeout: loginMs });
        await page.waitForLoadState('domcontentloaded');

        const res = await page.evaluate(async ({ siteUrl, root, templateName, state, city, projectName, dry, pickSrc }) => {
            const pickByName = new Function('return ' + pickSrc)();
            const H = { Accept: 'application/json;odata=nometadata' };
            const q = s => s.replace(/'/g, "''");
            async function getJson(url) {
                const r = await fetch(url, { headers: H, credentials: 'same-origin' });
                if (!r.ok) throw new Error(`${r.status} ${r.statusText} – GET ${url.slice(0, 160)}`);
                return r.json();
            }
            const subfolders = async rel => (await getJson(
                `${siteUrl}/_api/web/GetFolderByServerRelativePath(decodedurl='${q(rel)}')/Folders?$select=Name,ServerRelativeUrl&$top=5000`)).value;

            const msgs = [];
            const top = await subfolders(root);
            if (!top.some(f => f.Name === templateName)) throw new Error(`Template folder "${templateName}" not found in ${root}`);

            const stateName = pickByName(top.map(f => f.Name), state, 'state');
            if (!stateName) throw new Error(`No state folder matching "${state}" under ${root}`);
            const statePath = top.find(f => f.Name === stateName).ServerRelativeUrl;

            const cities = await subfolders(statePath);
            const cityName = pickByName(cities.map(f => f.Name), city, 'city');
            if (!cityName) throw new Error(`No city folder containing "${city}" under ${stateName}`);
            const cityPath = cities.find(f => f.Name === cityName).ServerRelativeUrl;
            if (cities.filter(f => f.Name.toLowerCase().includes(city.toLowerCase())).length > 1) msgs.push(`several city folders match "${city}", used "${cityName}"`);

            const existing = await subfolders(cityPath);
            const destPath = `${cityPath}/${projectName}`;
            if (existing.some(f => f.Name.toLowerCase() === projectName.toLowerCase())) {
                return { destPath, created: false, msgs: [...msgs, 'folder already existed'] };
            }
            if (dry) return { destPath, created: false, msgs: [...msgs, `dry run – would copy template to ${destPath}`] };

            const dig = await (await fetch(`${siteUrl}/_api/contextinfo`, {
                method: 'POST', headers: H, credentials: 'same-origin' })).json();
            const digest = dig.FormDigestValue;
            if (!digest) throw new Error('Could not obtain a request digest');

            const origin = new URL(siteUrl).origin;
            const rp = rel => ({ __metadata: { type: 'SP.ResourcePath' }, DecodedUrl: origin + rel });
            const r = await fetch(`${siteUrl}/_api/SP.MoveCopyUtil.CopyFolderByPath`, {
                method: 'POST', credentials: 'same-origin',
                headers: { Accept: 'application/json;odata=verbose', 'Content-Type': 'application/json;odata=verbose', 'X-RequestDigest': digest },
                body: JSON.stringify({
                    srcPath: rp(`${root}/${templateName}`),
                    destPath: rp(destPath),
                    options: { __metadata: { type: 'SP.MoveCopyOptions' }, KeepBoth: false, ResetAuthorAndCreatedOnCopy: false, ShouldBypassSharedLocks: true },
                }),
            });
            if (!r.ok) throw new Error(`Copy failed: ${r.status} ${(await r.text()).slice(0, 400)}`);

            // wait until the new folder is visible (large templates copy asynchronously)
            for (let i = 0; i < 60; i++) {
                const chk = await fetch(`${siteUrl}/_api/web/GetFolderByServerRelativePath(decodedurl='${q(destPath)}')?$select=Name`, { headers: H, credentials: 'same-origin' });
                if (chk.ok) return { destPath, created: true, msgs: [...msgs, 'template copied'] };
                await new Promise(s => setTimeout(s, 2000));
            }
            throw new Error('Copy was accepted but the folder did not appear within 2 minutes – check SharePoint');
        }, { siteUrl: b.sharepointSite, root, templateName: b.sharepointTemplateFolder, state, city, projectName: name, dry, pickSrc: pickByName.toString() });

        out.sharepoint = { ok: true, url: folderViewUrl(origin, siteRel, res.destPath), note: res.msgs.join('; '), created: res.created };
        log('SharePoint:', res.msgs.join('; '));
        await page.close();
    } catch (e) {
        out.sharepoint = { ok: false, error: String(e.message || e).split('\n')[0] };
    }

    await ctx.close();
    console.log('RESULT:' + JSON.stringify(out));
}

if (require.main === module) {
    main().catch(e => { console.log('RESULT:' + JSON.stringify({ netsuite: { ok: false, error: e.message }, sharepoint: { ok: false, error: e.message } })); process.exit(1); });
}
module.exports = { pickByName, folderViewUrl };
