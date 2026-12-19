// ═══════════════════════════════════════════════════════════════════════════
//  edge_bookmarks.js  –  adds  <City> ▸ <Project ID> ▸ links  to Edge's bookmarks
//
//  Edge MUST be closed (new_project.js takes care of that). Edits the profile's
//  "Bookmarks" JSON file directly, after saving a timestamped backup next to it.
//
//    node edge_bookmarks.js --payload <base64 of {file, city, pid, items:[{name,url}]}>
//
//  • City folder  : searched everywhere (bookmark bar, Other, Synced), case-insensitive;
//                   created on the bookmark bar if missing.
//  • Project ID   : folder inside the city folder (created if missing).
//  • Items        : added to that folder (skipped if the same URL is already there).
// ═══════════════════════════════════════════════════════════════════════════

const fs = require('fs');
const crypto = require('crypto');

const webkitNow = () => String((Date.now() + 11644473600000) * 1000);   // µs since 1601

function walk(node, fn) {
    fn(node);
    for (const c of node.children || []) walk(c, fn);
}

function findFolder(roots, name, within) {
    const want = name.trim().toLowerCase();
    const order = within ? [within] : ['bookmark_bar', 'other', 'synced'].map(k => roots[k]).filter(Boolean);
    let hit = null;
    const visit = n => { if (!hit && n.type === 'folder' && (n.name || '').trim().toLowerCase() === want && !(within && n === within)) hit = n; };
    for (const r of order) {
        // for "within" searches only look at direct children
        if (within) { for (const c of within.children || []) visit(c); }
        else walk(r, visit);
        if (hit) break;
    }
    return hit;
}

// Mutates `data`; returns a short message.
function addBookmarks(data, city, pid, items) {
    const roots = data.roots;
    if (!roots || !roots.bookmark_bar) throw new Error('Unexpected Bookmarks file layout');
    let maxId = 0;
    for (const r of Object.values(roots)) if (r && typeof r === 'object') walk(r, n => { const i = parseInt(n.id, 10); if (i > maxId) maxId = i; });
    const now = webkitNow();
    const mkFolder = name => ({ children: [], date_added: now, date_last_used: '0', date_modified: now, guid: crypto.randomUUID(), id: String(++maxId), name, type: 'folder' });
    const mkUrl = (name, url) => ({ date_added: now, date_last_used: '0', guid: crypto.randomUUID(), id: String(++maxId), name, type: 'url', url });

    const msgs = [];
    let cityF = findFolder(roots, city);
    if (!cityF) { cityF = mkFolder(city); roots.bookmark_bar.children.push(cityF); msgs.push(`city folder "${city}" created`); }
    else msgs.push(`city folder "${cityF.name}" found`);

    let projF = findFolder(roots, pid, cityF);
    if (!projF) { projF = mkFolder(pid); cityF.children.push(projF); msgs.push(`folder ${pid} created`); }
    else msgs.push(`folder ${pid} existed`);

    let added = 0;
    for (const it of items) {
        if ((projF.children || []).some(c => c.type === 'url' && c.url === it.url)) continue;
        projF.children.push(mkUrl(it.name, it.url));
        added++;
    }
    msgs.push(`${added} bookmark(s) added`);
    projF.date_modified = cityF.date_modified = now;
    return msgs.join(', ');
}

function processFile(file, city, pid, items) {
    if (!fs.existsSync(file)) throw new Error(`Bookmarks file not found: ${file}`);
    const raw = fs.readFileSync(file, 'utf8').replace(/^﻿/, '');
    const data = JSON.parse(raw);
    fs.copyFileSync(file, `${file}.bak-${new Date().toISOString().replace(/[:.]/g, '-')}`);
    const message = addBookmarks(data, city, pid, items);
    delete data.checksum;                                   // Edge recomputes it on next start
    fs.writeFileSync(file, JSON.stringify(data, null, 3), 'utf8');
    return message;
}

if (require.main === module) {
    try {
        const i = process.argv.indexOf('--payload');
        const p = JSON.parse(Buffer.from(process.argv[i + 1], 'base64').toString('utf8'));
        const message = processFile(p.file, p.city, p.pid, p.items);
        console.log('RESULT:' + JSON.stringify({ ok: true, message }));
    } catch (e) {
        console.log('RESULT:' + JSON.stringify({ ok: false, error: e.message }));
        process.exit(1);
    }
}
module.exports = { addBookmarks, processFile, findFolder };
