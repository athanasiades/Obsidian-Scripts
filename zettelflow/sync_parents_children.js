// sync_parents_children.js
//
// Zettelflow user script to keep Parents <-> Children in sync.
//
// Called from a Property Hook on "Parents" like:
//   await zf.internal.user.sync_parents_children(curFile, oldParents, newParents);
//
// - Parents: YAML array of Obsidian links ([[Note]], [[Note|Alias]], [[Folder/Note]])
// - Children: YAML array of Obsidian links

module.exports = async function (curFile, oldParents = [], newParents = []) {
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

    if (!curFile) {
        console.warn("[sync_parents_children] curFile is null/undefined.");
        return;
    }   
    

    const curLink = `[[${curFile.basename}]]`;
    console.log("[sync_parents_children] curLink:", curLink);

    // ---------- Core helpers ----------

    // `app` is the Obsidian app, available in the Zettelflow context.
    const resolveParentFile = (parentLink) => {
        console.log("Entered resolveParentFile with link:", parentLink);
        const target = parseWikiLinkTarget(parentLink);
        if (!target) return null;

        const tfile = app.metadataCache.getFirstLinkpathDest(
            target,
            curFile.path
        );
        return tfile || null;
    };

    const addChildLinkToFile = async (parentLink) => {
        console.log("Entered addChildLinkToFile with link:", parentLink);
        const parentFile = resolveParentFile(parentLink);
        if (!parentFile) {
            console.warn(
                "[sync_parents_children] Cannot resolve parent for link:",
                parentLink
            );
            return;
        }

        await app.fileManager.processFrontMatter(parentFile, (fm) => {
            console.log("Processing frontmatter for file:", parentFile.path);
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
        console.log("Entered removeChildLinkFromFile with link:", parentLink);
        const parentFile = resolveParentFile(parentLink);
        if (!parentFile) {
            console.warn(
                "[sync_parents_children] Cannot resolve parent for removed link:",
                parentLink
            );
            return;
        }

        await app.fileManager.processFrontMatter(parentFile, (fm) => {
            console.log("Processing frontmatter for file:", parentFile.path);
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

    // ---------- Apply changes ----------

    // 2a: Newly-added parents → ensure current note is in their Children
    for (const p of addedParents) {
        console.log("Processing added parent link:", p);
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

    // 2b: Removed parents → remove current note from their Children
    for (const p of removedParents) {
        console.log("Processing removed parent link:", p);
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
};
