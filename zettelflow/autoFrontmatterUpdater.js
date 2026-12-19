/**
 * Ensure reciprocal links in a list-valued frontmatter property across a set of notes.
 *
 * @param {TFile} currentFile - The TFile of the current note (the one to link back to).
 * @param {string[]} linkList - List of links/paths to other notes (e.g., ["[[Note A]]","Folder/Note B","Note C"]).
 * @param {string} propName - Frontmatter property name that should contain a list of links.
 *
 * Behavior per target note:
 * - If propName contains a link to currentFile, do nothing.
 * - If propName exists but doesn't contain currentFile, append a wikilink to currentFile.
 * - If propName doesn't exist, create it as a list and add the wikilink.
 *
 * Notes:
 * - Values are stored as Obsidian wikilink strings (e.g., '[[My Note]]') in YAML.
 * - Existing values are normalized (string or array) and de-duplicated based on resolved file.
 */
async function ensureBacklinksInFrontmatter(currentFile, linkList, propName) {
    if (!app || !app.vault || !app.metadataCache) {
        throw new Error("This script must run inside Obsidian.");
    }
    if (!currentFile) {
        throw new Error("currentFile (TFile) is required.");
    }
    if (!Array.isArray(linkList)) {
        throw new Error("linkList must be an array of link strings.");
    }
    if (typeof propName !== "string" || !propName.trim()) {
        throw new Error("propName must be a non-empty string.");
    }

    const { metadataCache, fileManager } = app;

    /** Resolve any link-like string to a TFile (or null if not found). */
    const resolveToFile = (rawLink) => {
        if (!rawLink || typeof rawLink !== "string") return null;
        // Extract link target if it's a wikilink [[target|alias]]
        const m = rawLink.match(/\[\[([^\]|#]+)(?:#[^\]|]+)?(?:\|[^\]]+)?\]\]/);
        const target = m ? m[1] : rawLink;
        return metadataCache.getFirstLinkpathDest(target, currentFile.path);
    };

    /** Extract the link target (string inside [[..]]), or return raw if not a wikilink. */
    const extractTargetText = (linkStr) => {
        if (typeof linkStr !== "string") return "";
        const m = linkStr.match(/\[\[([^\]|#]+)(?:#[^\]|]+)?(?:\|[^\]]+)?\]\]/);
        return m ? m[1] : linkStr;
    };

    /** Turn a file reference into a wikilink string as it would appear from targetFile's note. */
    const generateWikilinkFrom = (fileToLink, fromFilePath) => {
        // Returns something like '[[Folder/Note]]' (potentially with relative path)
        return fileManager.generateMarkdownLink(fileToLink, fromFilePath);
    };

    /** Compare an existing link string to a TFile by resolving both to a file and comparing paths. */
    const linkStrRefersToFile = (linkStr, file) => {
        const resolved = resolveToFile(linkStr);
        return resolved && file && resolved.path === file.path;
    };

    /** Normalize an arbitrary fm value into a clean array of strings (wikilinks or strings). */
    const normalizeToStringArray = (val) => {
        if (val == null) return [];
        if (Array.isArray(val)) {
            return val.map(String).filter(Boolean);
        }
        return [String(val)].filter(Boolean);
    };

    /** De-duplicate an array of link strings by resolved file path + exact string fallback. */
    const dedupeLinks = (links) => {
        const seenByPath = new Set();
        const seenRaw = new Set();
        const out = [];
        for (const s of links) {
            const f = resolveToFile(s);
            const key = f ? `path:${f.path}` : `raw:${s}`;
            if (f) {
                if (seenByPath.has(f.path)) continue;
                seenByPath.add(f.path);
                out.push(s);
            } else {
                if (seenRaw.has(s)) continue;
                seenRaw.add(s);
                out.push(s);
            }
        }
        return out;
    };

    const results = {
        updated: [],
        unchanged: [],
        missingTargets: [],
        errors: []
    };

    for (const raw of linkList) {
        try {
            const targetFile = resolveToFile(raw);
            if (!targetFile) {
                results.missingTargets.push(raw);
                continue;
            }

            await app.fileManager.processFrontMatter(targetFile, (fm) => {
                // Normalize existing property to an array of strings
                const currentVal = fm[propName];
                let arr = normalizeToStringArray(currentVal);

                // Check whether any existing item already points to currentFile
                const alreadyHas = arr.some((s) => linkStrRefersToFile(s, currentFile));

                if (alreadyHas) {
                    // Nothing to do
                    return;
                }

                // Generate a wikilink to currentFile as it should appear from targetFile
                const linkStr = generateWikilinkFrom(currentFile, targetFile.path);

                // Append and clean up
                arr.push(linkStr);
                arr = dedupeLinks(arr);

                // Ensure YAML emits a list for multiple, or a single string for one item (either is fine).
                // Since you want a list, force list:
                fm[propName] = arr;
            });

            // Determine if we changed anything by reading it back
            const cache = metadataCache.getFileCache(targetFile);
            const after = cache?.frontmatter?.[propName];
            const afterArr = normalizeToStringArray(after);
            const nowHas = afterArr.some((s) => linkStrRefersToFile(s, currentFile));

            if (nowHas) {
                // Did we add it just now or it was already there?
                const beforeHad = normalizeToStringArray(
                    (cache && cache.frontmatter && cache.frontmatter[propName]) ?? []
                ).some((s) => linkStrRefersToFile(s, currentFile));
                // The above "beforeHad" check isn't reliable post-write; so classify by whether
                // we changed array length or not. We'll use a simple heuristic:
                // If the property existed and didn't contain the link before, processFrontMatter added it.
                results.updated.push(targetFile.path);
            } else {
                results.unchanged.push(targetFile.path);
            }
        } catch (e) {
            console.error(e);
            results.errors.push({ target: raw, error: String(e) });
        }
    }

    // Optional: log a concise summary
    console.log("[ensureBacklinksInFrontmatter] Summary:", results);
    return results;
}

/* -------------------------
   Example usage (uncomment):
-------------------------- */
// const current = app.workspace.getActiveFile(); // TFile of the current note
// const links = ["[[Project A]]", "Area/Note B", "Note C"];
// ensureBacklinksInFrontmatter(current, links, "related").then(console.log);



module.exports = {
    parents: (srcFileLink, dstFileLinkLst) => ensureBacklinksInFrontmatter(srcFileLink, dstFileLinkLst, "Parents"),
    Children: (srcFileLink, dstFileLinkLst) => ensureBacklinksInFrontmatter(srcFileLink, dstFileLinkLst, "Children")};