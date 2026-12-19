// =============================================================================
// taskCounter.js
// Meta Bind / QuickAdd Inline Script
// -----------------------------------------------------------------------------
// PURPOSE:
//   Counts tasks vault-wide by a given status character and writes the result
//   into a specific frontmatter property of the currently active note.
//
// BEHAVIOR:
//   - Iterates all Dataview pages in the vault
//   - Counts tasks matching the status passed in via context.args.sts
//     ("x" = completed, " " = pending, "-" = cancelled)
//   - Writes the count to the active file's frontmatter under the
//     corresponding key: "Completed Tasks", "Pending Tasks", or "Cancelled Tasks"
//
// USAGE:
//   Called as an inline script (e.g., via Meta Bind button or QuickAdd macro).
//   Requires context.args.sts to be set to the task status character.
//   Example args: { sts: "x" }, { sts: " " }, { sts: "-" }
//
// INPUTS:
//   context.args.sts - Single character task status filter ("x", " ", or "-")
//
// OUTPUTS:
//   Updates frontmatter on the active file:
//     "Completed Tasks"  (when sts == "x")
//     "Pending Tasks"    (when sts == " ")
//     "Cancelled Tasks"  (when sts == "-")
// =============================================================================

const dv = app.plugins.plugins.dataview.api;
const pages = dv.pages();
let taskCount = 0;
console.log(context.args.sts);
pages.forEach(page => {
    if (page.file.tasks) {
        taskCount += page.file.tasks.filter(t => t.status == context.args.sts).length;
    }
});
console.log(taskCount);
app.fileManager.processFrontMatter(app.workspace.getActiveFile(), fm => {
    if (context.args.sts == "x") {
        fm["Completed Tasks"] = taskCount;
    } else if (context.args.sts == " ") {
        fm["Pending Tasks"] = taskCount;
    } else if (context.args.sts == "-") {
        fm["Cancelled Tasks"] = taskCount;
    }
});
