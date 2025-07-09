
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
