// QuickAdd user script: clipboard email -> Obsidian [!EMAIL] callout
// Setup: save in your vault's scripts folder, then QuickAdd > Add Choice > Macro > add "User Script" step.
// Result is inserted at the cursor of the active note (or copied to the clipboard if no note is open).
// It also sets {{VALUE:emailCallout}} in case you want to chain a Capture/Template step instead.

module.exports = async (params) => {
  const { app, quickAddApi, variables, obsidian } = params;
  const Notice = obsidian && obsidian.Notice ? obsidian.Notice : function () {};

  const raw = await quickAddApi.utility.getClipboard();
  const out = convert(raw);
  if (!out) {
    new Notice("Email to callout: no email headers (From:/Sent:) found in clipboard.");
    return;
  }

  variables.emailCallout = out;

  const editor = app.workspace.activeEditor && app.workspace.activeEditor.editor;
  if (editor) {
    editor.replaceSelection(out + "\n");
  } else {
    await quickAddApi.utility.setClipboard(out);
    new Notice("No active note - callout copied to clipboard.");
  }
};

// ---------------------------------------------------------------------------

const CALLOUT_TYPE = "EMAIL";

const GREETING = /^(hi|hey|hello|dear|greetings|good (morning|afternoon|evening))\b[^.!?]{0,60}[,:]?$/i;

const CLOSING =
  /^(?:(?:many )?(?:thanks|thank you|thx)(?:\s+(?:and|&)\s+(?:(?:kind|best|warm|kindest)\s+)?regards)?|(?:(?:kind|best|warm|kindest)\s+)?regards|best|sincerely|cheers|respectfully|yours (?:truly|sincerely))[,.!\s]*$/i;

const SIGNATURE_START = /^(sent from my|get outlook for)|\s\|\s/i;
const QUOTED_THREAD = /^(-{2,}\s*original message|_{5,}|from:\s|on .{5,120} wrote:)/i;

function convert(raw) {
  const lines = String(raw || "")
    .replace(/\r\n?/g, "\n")
    .replace(/[ ​]/g, " ")
    .split("\n")
    .map((l) => l.trim());

  // --- header block -------------------------------------------------------
  const start = lines.findIndex((l) => /^from:/i.test(l));
  if (start < 0) return null;

  const hdr = {};
  let i = start;
  let last = null;
  for (; i < lines.length; i++) {
    const l = lines[i];
    const m = l.match(/^(from|sent|date|to|cc|bcc|subject):\s*(.*)$/i);
    if (m) {
      last = m[1].toLowerCase();
      hdr[last] = m[2];
    } else if (l === "") {
      break;
    } else if (last) {
      hdr[last] += " " + l; // wrapped header line
    } else {
      break;
    }
  }

  const from = names(hdr.from)[0] || "Unknown";
  const to = names(hdr.to).join(", ") || "Unknown";
  const date = ymd(hdr.sent || hdr.date);

  // --- body ---------------------------------------------------------------
  let body = lines.slice(i);
  const cut = body.findIndex((l, idx) => idx > 0 && QUOTED_THREAD.test(l));
  if (cut >= 0) body = body.slice(0, cut);

  body = body.map(stripLinks);
  while (body.length && body[0] === "") body.shift();
  if (body.length && GREETING.test(body[0])) body.shift();

  const end = body.findIndex((l) => CLOSING.test(l) || SIGNATURE_START.test(l));
  if (end >= 0) body = body.slice(0, end);

  while (body.length && body[0] === "") body.shift();
  while (body.length && body[body.length - 1] === "") body.pop();

  // --- paragraphs: line break -> <BR>, blank line -> new callout line ending in <BR>
  const paras = [];
  let cur = [];
  for (const l of body) {
    if (l === "") {
      if (cur.length) paras.push(cur), (cur = []);
    } else cur.push(l);
  }
  if (cur.length) paras.push(cur);

  const text = paras.map((p, n) => "> " + p.join("<BR>") + (n < paras.length - 1 ? "<BR>" : ""));

  return [`> [!${CALLOUT_TYPE}]+ ${from} to ${to} on ${date}`, ...text].join("\n");
}

function stripLinks(s) {
  // [text](url) -> text
  return s.replace(/\[([^\]]*)\]\([^)]*\)/g, "$1");
}

function names(field) {
  if (!field) return [];
  return stripLinks(field)
    .split(";")
    .map((p) => p.replace(/<[^>]*>/g, "").replace(/["']/g, "").trim())
    .filter(Boolean)
    .map((n) => {
      const m = n.match(/^([^,]+),\s*([^,]+)$/); // "Last, First" -> "First Last"
      return m ? `${m[2].trim()} ${m[1].trim()}` : n;
    });
}

function ymd(s) {
  const d = new Date(String(s || "").replace(/^[A-Za-z]+,\s*/, "")); // drop weekday
  const t = isNaN(d) ? new Date() : d;
  const p = (n) => String(n).padStart(2, "0");
  return `${t.getFullYear()}-${p(t.getMonth() + 1)}-${p(t.getDate())}`;
}
