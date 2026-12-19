/* runFollowupReminders.js
 * ---------------------------------------------------------------------------
 * Triggered by the "Send Follow-up Reminders" meta-bind button.
 *
 * Self-locates everything:
 *   - taskFilePath : the note the button was clicked from (the active file)
 *   - scriptPath   : followup_reminders.py, assumed to sit next to THIS .js file
 *   - vaultPath    : the vault's base folder on disk
 *   - python       : "python" from the Windows PATH
 *
 * The note's frontmatter only needs an optional `followup:` block holding the
 * tuning values (daysBack, selfTag, send, ...). Any value left out falls back
 * to the Python script's own default.  Desktop only (uses Node).
 * ---------------------------------------------------------------------------
 */

const JS_NAME = "runFollowupReminders.js";
const PY_NAME = "followup_reminders.py";
const PYTHON_CMD = "python"; // resolved from the Windows PATH

let path, fs, cp;
try {
  path = require("path");
  fs = require("fs");
  cp = require("child_process");
} catch (e) {
  new Notice("❌ Node modules unavailable (desktop only)", 8000);
  return;
}

// --- 1) the note this button lives in = the task file ----------------------
const file = app.workspace.getActiveFile();
if (!file) {
  new Notice("❌ No active note to read tasks from", 7000);
  return;
}

// --- 2) vault base folder on disk ------------------------------------------
const adapter = app.vault.adapter;
const vaultBase =
  (adapter.getBasePath && adapter.getBasePath()) || adapter.basePath;
if (!vaultBase) {
  new Notice("❌ Could not determine the vault path", 7000);
  return;
}

const taskFilePath = path.join(vaultBase, file.path);

// --- 3) locate the python script next to this .js file ---------------------
let scriptPath = null;
const jsFile = app.vault.getFiles().find((f) => f.name === JS_NAME);
if (jsFile) {
  const candidate = path.join(vaultBase, path.dirname(jsFile.path), PY_NAME);
  if (fs.existsSync(candidate)) scriptPath = candidate;
}
// fallback: find the .py anywhere in the vault by name
if (!scriptPath) {
  const pyFile = app.vault.getFiles().find((f) => f.name === PY_NAME);
  if (pyFile) scriptPath = path.join(vaultBase, pyFile.path);
}
if (!scriptPath) {
  new Notice("❌ " + PY_NAME + " not found next to " + JS_NAME, 9000);
  return;
}

// --- 4) optional tuning config from frontmatter ----------------------------
const cache = app.metadataCache.getFileCache(file);
const fm = cache && cache.frontmatter ? cache.frontmatter : {};
const cfg = fm && fm.followup ? fm.followup : {};

// --- 5) build CLI args ------------------------------------------------------
const has = (v) => v !== undefined && v !== null && v !== "";
const args = [scriptPath, "--file", taskFilePath, "--vault-path", vaultBase];

if (has(cfg.daysBack))       args.push("--days-back", String(cfg.daysBack));
if (has(cfg.daysForward))    args.push("--days-forward", String(cfg.daysForward));
if (has(cfg.selfTag))        args.push("--self-tag", String(cfg.selfTag));
if (has(cfg.signatureName))  args.push("--signature-name", String(cfg.signatureName));
if (has(cfg.followupTag))    args.push("--followup-tag", String(cfg.followupTag));
if (has(cfg.inboxScanLimit)) args.push("--inbox-scan-limit", String(cfg.inboxScanLimit));
if (cfg.send === true)       args.push("--send");
if (cfg.dryRun === true)     args.push("--dry-run");

// --- 6) run python ----------------------------------------------------------
new Notice("⚙️ Running follow-up reminders…", 4000);

let stdout = "";
let stderr = "";
const child = cp.spawn(PYTHON_CMD, args, { windowsHide: true });

child.stdout.on("data", (d) => (stdout += d.toString()));
child.stderr.on("data", (d) => (stderr += d.toString()));

child.on("error", (err) => {
  console.error("[followup] spawn error:", err);
  new Notice("❌ Failed to start Python: " + err.message, 10000);
});

child.on("close", (code) => {
  console.log(
    "[followup] exit code:", code,
    "\n--- STDOUT ---\n", stdout,
    "\n--- STDERR ---\n", stderr
  );
  if (code === 0) {
    const m = stdout.match(/Within due window\s*:\s*(\d+)/);
    const n = m ? m[1] : "?";
    new Notice("✅ Follow-up reminders done — " + n + " task(s) processed", 7000);
  } else {
    new Notice("⚠️ Python exited with code " + code + " (see console)", 10000);
  }
});
