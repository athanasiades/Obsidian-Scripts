// sync_children_parents.js
//
// Zettelflow user script to keep Children <-> Parents in sync.
//
// Called from a Property Hook on "Children" like:
//   await zf.internal.user.sync_children_parents(curFile, oldChildren, newChildren);
//
// - Children: YAML array of Obsidian links ([[Note]], [[Note|Alias]], [[Folder/Note]])
// - Parents:  YAML array of Obsidian links on the *other* note

module.exports = async function (curFile, oldChildren = [], newChildren = []) {
    // ---------- Helpers ----------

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

    // ---------- Normalize input ----------

    const oldList = normalizeList(oldChildren);
    const newList = normalizeList(newChildren);

    if (oldList.length === 0 && newList.length === 0) {
        console.log("[sync_children_parents] No old/new children – exiting.");
        return;
    }

    const addedChildren = getAdded(oldList, newList);
    const removedChildren = getRemoved(oldList, newList);

    console.log("[sync_children_parents] old:", oldList);
    console.log("[sync_children_parents] new:", newList);
    console.log("[sync_children_parents] added:", addedChildren);
    console.log("[sync_children_parents] removed:", removedChildren);

    if (!curFile) {
        console.warn("[sync_children_parents] curFile is null/undefined.");
        return;
    }

    const curLink = `[[${curFile.basename}]]`;

    // ---------- Core helpers ----------

    // Use Obsidian's metadata cache to resolve links
    const resolveNoteFile = (noteLink) => {
        const target = parseWikiLinkTarget(noteLink);
        if (!target) return null;

        const tfile = app.metadataCache.getFirstLinkpathDest(
            target,
            curFile.path
        );
        return tfile || null;
    };

    const addParentLinkToFile = async (childLink) => {
        const childFile = resolveNoteFile(childLink);
        if (!childFile) {
            console.warn(
                "[sync_children_parents] Cannot resolve child for link:",
                childLink
            );
            return;
        }

        await app.fileManager.processFrontMatter(childFile, (fm) => {
            const parents = ensureArrayFrontmatter(fm, "Parents");
            if (!parents.includes(curLink)) {
                parents.push(curLink);
                console.log(
                    `[sync_children_parents] Added parent ${curLink} to Parents of ${childFile.path}`
                );
            } else {
                console.log(
                    `[sync_children_parents] Parent ${curLink} already present in ${childFile.path}`
                );
            }
        });
    };

    const removeParentLinkFromFile = async (childLink) => {
        const childFile = resolveNoteFile(childLink);
        if (!childFile) {
            console.warn(
                "[sync_children_parents] Cannot resolve child for removed link:",
                childLink
            );
            return;
        }

        await app.fileManager.processFrontMatter(childFile, (fm) => {
            let parents = fm["Parents"];

            if (parents == null) {
                console.log(
                    `[sync_children_parents] No Parents frontmatter on ${childFile.path} – nothing to remove`
                );
                return;
            }

            if (!Array.isArray(parents)) {
                parents = [parents];
            }

            const beforeLen = parents.length;
            const filtered = parents.filter((p) => p !== curLink);

            if (filtered.length === beforeLen) {
                console.log(
                    `[sync_children_parents] Parent ${curLink} not found in Parents of ${childFile.path} – nothing removed`
                );
                fm["Parents"] = parents;
                return;
            }

            fm["Parents"] = filtered;
            console.log(
                `[sync_children_parents] Removed parent ${curLink} from Parents of ${childFile.path}`
            );
        });
    };

    // ---------- Apply changes ----------

    // 2a: Newly-added children → ensure current note is in their Parents
    for (const c of addedChildren) {
        try {
            await addParentLinkToFile(c);
        } catch (e) {
            console.error(
                "[sync_children_parents] Error while adding parent link for child",
                c,
                e
            );
        }
    }

    // 2b: Removed children → remove current note from their Parents
    for (const c of removedChildren) {
        try {
            await removeParentLinkFromFile(c);
        } catch (e) {
            console.error(
                "[sync_children_parents] Error while removing parent link for child",
                c,
                e
            );
        }
    }

    console.log("[sync_children_parents] Done.");
};
