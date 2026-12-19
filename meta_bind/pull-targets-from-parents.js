const dv = app.plugins.plugins.dataview.api;

const lnk_pg_Year = context.metadata.frontmatter.Parents;
console.log("Parent link: |" + lnk_pg_Year+"| "+lnk_pg_Year.length+ " Type of: " + typeof lnk_pg_Year  );
let ttl_Year;
if (typeof lnk_pg_Year == "string" ) {
    ttl_Year = lnk_pg_Year.slice(2, 6);
    console.log("Year String: " + ttl_Year);
} else if (Array.isArray(lnk_pg_Year) && lnk_pg_Year.length > 0) {
    ttl_Year = lnk_pg_Year[0].slice(2, 6);
    console.log("Year Array: " + ttl_Year);
}   else {
    console.error("Unexpected format for Parents frontmatter: ", lnk_pg_Year);
    new Notice("Error: Unexpected format for Parents frontmatter. Check console for details.");
    return;
}   
console.log("Year: " + ttl_Year);
const num_Portion = context.metadata.frontmatter.portion;
console.log("Portion: " + num_Portion);
const yr_page = dv.page("Athanasiades/1. Atlas/" + ttl_Year + ".md");
console.log(yr_page);
const yr_Targets = JSON.parse(JSON.stringify(yr_page.Targets));
console.log(yr_Targets);

for (const t of yr_Targets) {
    t.Actual = 0;
    t.Planed = Math.ceil(t.Planed * num_Portion);
}

app.fileManager.processFrontMatter(app.workspace.getActiveFile(), fm => {
    fm["Targets"] = yr_Targets;
});

