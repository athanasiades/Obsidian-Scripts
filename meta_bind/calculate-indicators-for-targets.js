// Supporting functions
const dv = app.plugins.plugins.dataview.api;

// Get all pages from specific folders
const pages = dv.pages('"Athanasiades/2.2 WORKSPACES" or "Athanasiades/2.3 DELIVERABLES" or "Athanasiades/3.2 Repository" or "Athanasiades/3.3 Archive"');

// Get targets and date range from frontmatter
const lst_trgts = context.metadata.frontmatter.Targets;
//console.log(typeof context.metadata.frontmatter.chartRangeStart + " - " + typeof context.metadata.frontmatter.chartRangeEnd);
const startDate = moment(context.metadata.frontmatter.chartRangeStart);
const endDate = moment(context.metadata.frontmatter.chartRangeEnd);
//console.log("Targes List : " + lst_trgts);

// Deep copy of targets to avoid mutating frontmatter directly
const targets = JSON.parse(JSON.stringify(lst_trgts));
//console.log("JSON PArsed: "+lst_trgts);

// Calculate Actual values for each target4

for (const t of targets) {
    const str_tag = t.Tag;  // Tags associated with the target

    const lst_tag = str_tag.filter(tag => tag.trim() !== ""); // Clean up any empty tags
    
    /*console.log(`===================== \n Target: ${t.Name}`); 
    console.log(str_tag + " Tags List : " + lst_tag);
    console.log(str_tag.length + " Tags Lengths : " + lst_tag.length);
    */

    if (lst_tag && lst_tag.length !== 0) {
        let tsks_num = 0;
        const andor = lst_tag.find(tag => tag === "AND" || tag === "OR") || "none";
        //console.log(`========= \n Tags: ${lst_tag} | Num Tags: ${lst_tag.length} | Operator: ${andor}`);

        if ( lst_tag.length > 1) {
            lst_tag.splice(lst_tag.indexOf(andor), 1);
            pages.forEach(page => {
                if (page.file.tasks) {
                    tsks_num += page.file.tasks.filter(task => {
                        console.log("OR " + page.file.name + " | " + task.status + " | " + moment(task.completion.toMillis()).format("YYYY-MM-DD") + " | " + task.tags + " | " + lst_tag);
                        if (task.tags && task.status == "x" && task.completion) {
                            return lst_tag.some(tag => task.tags.includes("#" + tag) && moment(task.completion.toMillis()).isSameOrAfter(startDate) && moment(task.completion.toMillis()).isSameOrBefore(endDate));
                        } else {
                            return false;
                        }
                    }).length;
                }
            });
        } else if ( lst_tag.length == 1) {    
            pages.forEach(page => {
                if (page.file.tasks) {
                    tsks_num += page.file.tasks.filter(task => {
                       
                        //if (lst_tag[0] == "ReD" && page.file.name == "ReD - Wool" && task.status == "x" && task.tags.includes("#" + lst_tag[0]) && task.completion && moment(task.completion.toMillis()).isSameOrAfter(startDate) && moment(task.completion.toMillis()).isSameOrBefore(endDate)) {
                        /*if (lst_tag[0] == "ReD" && page.file.name == "ReD - Wool") {              
                            console.log("End: " + endDate.format("YYYY-MM-DD") + " | Start: " + startDate.format("YYYY-MM-DD"));
                            console.log("NONE " + page.file.name + " | " + task.status + " | " + endDate.format("YYYY-MM-DD") + " | " + moment(task.completion.toMillis()).format("YYYY-MM-DD") + " | " + startDate.format("YYYY-MM-DD") + " | " + task.tags + " | " + lst_tag);
                            console.log("Status: " + (task.status == "x"));
                            console.log("Tag Inclusion: " + (task.tags.includes("#" + lst_tag[0])) );
                            console.log("After date: " + (moment(task.completion.toMillis()).isSameOrAfter(startDate)));
                            console.log("Before Date: " + (moment(task.completion.toMillis()).isSameOrBefore(endDate)));
                        } */
                        if (task.tags && task.status == "x" && task.completion) {
                            console.log("One Tag " + page.file.name + " | " + task.status + " | " + moment(task.completion.toMillis()).format("YYYY-MM-DD") + " | " + task.tags + " | " + lst_tag);
                            return lst_tag.every(tag =>  task.tags.includes("#" + tag) && moment(task.completion.toMillis()).isSameOrAfter(startDate) && moment(task.completion.toMillis()).isSameOrBefore(endDate));
                        } else {
                            return false;
                        }
                    }).length;
                    //console.log(`Tasks counted for page ${page.file.name}: ${tsks_num}`);
                }
            });
        }
       t.Actual = tsks_num ;

        //console.log(`Actual for Target ${t.Name}: ${t.Actual}`);
    } else {
        //console.log(`No Tags for Target: ${t.Name}`);   
        t.Actual = 0;
        continue;
    }
}

app.fileManager.processFrontMatter(app.workspace.getActiveFile(), fm => {
    fm["Targets"] = targets;
});