// ==UserScript==
// @name         Timesheet loader (Power Apps app frame)
// @namespace    nick.timesheet
// @version      1.1
// @description  Adds a paste box inside the A&I Timesheet canvas frame.
// @match        https://runtime-app.powerplatform.com/publishedapp/e/b5b430a8-0eb4-ed3d-abb9-f23fd67b7504/*
// @run-at       document-idle
// @grant        none
// ==/UserScript==
//
// Install with Tampermonkey or Violentmonkey and allow it to run in frames. The match is scoped to
// this app's runtime frame, which is cross-origin from the outer Power Apps page. The panel appears
// as soon as this frame loads; it does not depend on the timesheet grid being rendered first.

(function () {
    'use strict';

    function mount() {
        if (document.getElementById('ts-loader-panel')) return;
        const box = document.createElement('div');
        box.id = 'ts-loader-panel';
        box.style.cssText = 'position:fixed;right:12px;bottom:12px;z-index:2147483647;width:260px;padding:8px;' +
            'background:#fff;border:2px solid #106ebe;border-radius:6px;font:12px Segoe UI,sans-serif;color:#222;' +
            'box-shadow:0 2px 10px rgba(0,0,0,.3)';
        box.innerHTML =
            '<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:4px">' +
            '<b>Timesheet loader</b><span id="ts-x" style="cursor:pointer;padding:0 4px">✕</span></div>' +
            '<textarea id="ts-in" rows="3" style="width:100%;box-sizing:border-box;font:11px Consolas,monospace" ' +
            'placeholder="Click here, press Ctrl+V to paste the script copied from Obsidian, then Run"></textarea>' +
            '<div style="display:flex;gap:6px;align-items:center;margin-top:4px">' +
            '<button id="ts-run" style="padding:3px 10px;cursor:pointer">Run</button>' +
            '<span id="ts-msg" style="color:#555"></span></div>';
        document.body.appendChild(box);

        const $ = id => box.querySelector('#' + id);
        $('ts-x').onclick = () => box.remove();
        $('ts-run').onclick = async () => {
            const code = $('ts-in').value.trim();
            if (!code) { $('ts-msg').textContent = 'Paste the script first.'; return; }
            $('ts-msg').textContent = 'Running… (see Console / alerts)';
            try {
                await (0, eval)(code);                        // same script you would paste into the Console
                $('ts-msg').textContent = 'Finished.';
                $('ts-in').value = '';
            } catch (e) {
                console.error('[Timesheet loader]', e);
                $('ts-msg').textContent = 'Error: ' + e.message;
            }
        };
    }

    if (document.body) mount();
    else document.addEventListener('DOMContentLoaded', mount, { once: true });
})();
