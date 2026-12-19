// =============================================================================
// sync_parents_children.js
// Templater User Script
// -----------------------------------------------------------------------------
// PURPOSE:
//   Keeps "Parents" and "Children" frontmatter arrays in sync across notes
//   in a bidirectional relationship. When a note's Parents list changes,
//   this script automatically updates the Children array on each parent note
//   to reflect the addition or removal.
//
// BEHAVIOR:
//   - Compares oldParents vs newParents arrays to detect additions/removals
//   - For each newly added parent: appends the current note as a [[wikilink]]
//     to that parent's "Children" frontmatter array
//   - For each removed parent: removes the current note's link from that
//     parent's "Children" frontmatter array
//   - Resolves wikilinks (including aliases and folder paths) via metadataCache
//   - Uses app.fileManager.processFrontMatter for safe atomic frontmatter edits
//
// USAGE:
//   Called from a Zettelflow property hook on the "Parents" property:
//     await zf.external.tp.user.sync_parents_children(oldParents, newParents);
//   Must be registered as a Templater user script.
//
// INPUTS:
//   tp          - Templater object (provides file resolution context)
//   oldParents  - Array of [[wikilinks]] representing previous parent values
//   newParents  - Array of [[wikilinks]] representing new/current parent values
//
// OUTPUTS:
//   Modifies frontmatter on affected parent notes (Children field) in place.
//   No return value.
// =============================================================================

// sync_parents_children.js
//
// Keeps Parents <-> Children in sync.
//
// Called from Zettelflow property hook on "Parents" like:
//   await zf.external.tp.user.sync_parents_children(oldParents, newParents);
//
// - Parents: YAML array of Obsidian links ([[Note]], [[Note|Alias]], [[Folder/Note]])
// - Children: YAML array of Obsidian links

module.exports = async (tp, oldParents = [], newParents = []) => {
    // ---------- Helpers ---------------------------------------------------

    const normalizeList = (val) => {
        if (val == null) return [];
        if (Array.isArray(val)) return val.filter(Boolean);
        return [val].filter(Boolean);
    };

    const parseWikiLinkTarget = (link) => {
        // [[Note]], [[Note|Alias]], [[Folder/Note]]
        if (typeof link !== "string") return null;
        const m = link.match(/^\s*\[\[([^|\]]+)/);
        return m ? m[1].trim() : link.trim();
    };

    const getAdded = (oldArr, newArr) =>
        newArr.filter((x) => !oldArr.includes(x));

    const getRemoved = (oldArr, newArr) =>
        oldArr.filter((x) => !newArr.includes(x));

    const ensureArrayFrontmatter = (fm, key) => {
        let v = fm[key];
        if (v == null) {
            fm[key] = [];
        } else if (!Array.isArray(v)) {
            fm[key] = [v];
        }
        return fm[key];
    };

    // ---------- Normalize inputs ------------------------------------------

    const oldList = normalizeList(oldParents);
    const newList = normalizeList(newParents);

    if (oldList.length === 0 && newList.length === 0) {
        console.log("[sync_parents_children] No old/new parents – exiting.");
        return;
    }

    const addedParents = getAdded(oldList, newList);
    const removedParents = getRemoved(oldList, newList);

    console.log("[sync_parents_children] old:", oldList);
    console.log("[sync_parents_children] new:", newList);
    console.log("[sync_parents_children] added:", addedParents);
    console.log("[sync_parents_children] removed:", removedParents);

    // ---------- Current file ----------------------------------------------

    const curFile = tp.file.find_tfile(tp.file.path);
    if (!curFile) {
        console.warn("[sync_parents_children] Could not resolve current file.");
        return;
    }
    const curLink = `[[${curFile.basename}]]`;

    // ---------- Core helpers that touch other files -----------------------

    // Use global `app` from Obsidian – this is available in Templater scripts
    const resolveParentFile = (parentLink) => {
        const target = parseWikiLinkTarget(parentLink);
        if (!target) return null;

        const tfile = app.metadataCache.getFirstLinkpathDest(
            target,
            curFile.path
        );
        return tfile || null;
    };

    const addChildLinkToFile = async (parentLink) => {
        const parentFile = resolveParentFile(parentLink);
        if (!parentFile) {
            console.warn(
                "[sync_parents_children] Cannot resolve parent for link:",
                parentLink
            );
            return;
        }

        await app.fileManager.processFrontMatter(parentFile, (fm) => {
            const children = ensureArrayFrontmatter(fm, "Children");
            if (!children.includes(curLink)) {
                children.push(curLink);
                console.log(
                    `[sync_parents_children] Added child ${curLink} to Children of ${parentFile.path}`
                );
            } else {
                console.log(
                    `[sync_parents_children] Child ${curLink} already present in ${parentFile.path}`
                );
            }
        });
    };

    const removeChildLinkFromFile = async (parentLink) => {
        const parentFile = resolveParentFile(parentLink);
        if (!parentFile) {
            console.warn(
                "[sync_parents_children] Cannot resolve parent for removed link:",
                parentLink
            );
            return;
        }

        await app.fileManager.processFrontMatter(parentFile, (fm) => {
            let children = fm["Children"];

            if (children == null) {
                console.log(
                    `[sync_parents_children] No Children frontmatter on ${parentFile.path} – nothing to remove`
                );
                return;
            }

            if (!Array.isArray(children)) {
                children = [children];
            }

            const beforeLen = children.length;
            const filtered = children.filter((c) => c !== curLink);

            if (filtered.length === beforeLen) {
                console.log(
                    `[sync_parents_children] Child ${curLink} not found in Children of ${parentFile.path} – nothing removed`
                );
                fm["Children"] = children;
                return;
            }

            fm["Children"] = filtered;
            console.log(
                `[sync_parents_children] Removed child ${curLink} from Children of ${parentFile.path}`
            );
        });
    };

    // ---------- Apply changes ---------------------------------------------

    // 2a: For each newly-added parent, ensure current note is in its Children
    for (const p of addedParents) {
        try {
            await addChildLinkToFile(p);
        } catch (e) {
            console.error(
                "[sync_parents_children] Error while adding child link for parent",
                p,
                e
            );
        }
    }

    // 2b: For each removed parent, remove current note from its Children
    for (const p of removedParents) {
        try {
            await removeChildLinkFromFile(p);
        } catch (e) {
            console.error(
                "[sync_parents_children] Error while removing child link for parent",
                p,
                e
            );
        }
    }

    console.log("[sync_parents_children] Done.");
    return;
};
