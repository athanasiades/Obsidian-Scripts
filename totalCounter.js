
const dv = app.plugins.plugins.dataview.api;
const pages = dv.pages();
let completedTaskCount = 0;
let totalTaskCount = 0;
let pendingTaskCount = 0;
let canceledTaskCount = 0;
pages.forEach(page => {
    if (page.file.tasks) {
        totalTaskCount += page.file.tasks.length;
        pendingTaskCount += page.file.tasks.filter(t => t.status == " ").length;
        completedTaskCount += page.file.tasks.filter(t => t.status == "x").length;
        canceledTaskCount += page.file.tasks.filter(t => t.status == "-").length;
    }
});

app.fileManager.processFrontMatter(app.workspace.getActiveFile(), fm => {
    fm["Mental-Health"].Productivity.Completed = completedTaskCount;
    fm["Mental-Health"].Productivity.Canceled = canceledTaskCount;
    fm["Mental-Health"].Productivity.Pending = pendingTaskCount;
    fm["Mental-Health"].Productivity.Total = totalTaskCount;
});
