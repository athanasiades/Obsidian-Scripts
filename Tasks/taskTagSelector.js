// =============================================================================
// taskTagSelector.js
// QuickAdd Macro Script
// -----------------------------------------------------------------------------
// PURPOSE:
//   Presents a smart tag suggester populated from the current year's goal/target
//   file in the vault. Allows selection of one or more tags to attach to a task,
//   sorted by goal progress (Actual / Planned ratio, ascending).
//
// BEHAVIOR:
//   - Reads the current year's atlas file (e.g., "Athanasiades/1. Atlas/2025.md")
//     via Dataview to get all defined Targets entries
//   - Builds two parallel arrays: display labels (tag + description) and values (tags)
//   - Adds a "None" option at the top for no-tag selections
//   - Strips "#OR" operator tags from display (used for multi-tag OR logic)
//   - If the selected value contains multiple tags (not an AND group), presents a
//     checkbox prompt to let the user pick which specific tags to include
//   - Sets the final tag string into params.variables["tags"]
//
// USAGE:
//   Trigger via a QuickAdd Macro as part of a task creation flow.
//   Requires a Dataview-queryable year file with a "Targets" inline list
//   containing Tag, Description, Actual, and Planed fields.
//
// INPUTS:  None (reads from vault year file via Dataview)
// OUTPUTS: params.variables["tags"] — space-separated tag string (e.g., "#ProjectA #Focus")
// =============================================================================

module.exports = async (params) => {

    const dv = params.app.plugins.plugins.dataview.api;
    const td = moment().year();

    const yr_page = dv.page("Athanasiades/1. Atlas/" + td + ".md");
   //  console.log("YEAR FILE: " + yr_page.file.path);
    const lst_target_tags = await dv.query("LIST WITHOUT ID   \" #\"\+join(t.Tag,\" #\") WHERE file.path = \"" + yr_page.file.path + "\" FLATTEN Targets AS t SORT t.Actual / t.Planed ASC");
   //  console.log(lst_target_tags.value.values.length + " tags found.");
    const lst_target_desc_tags = await dv.query("LIST WITHOUT ID   \" #\"\+join(t.Tag,\" #\") + \" ==>  \" + t.Description WHERE file.path = \"" + yr_page.file.path + "\" FLATTEN Targets AS t SORT t.Actual / t.Planed ASC");
   //  console.log(lst_target_desc_tags.value.values.length + " tag DESCRIPTIONS found.");

    // Add empty string at the beginning as a no tag option
    lst_target_tags.value.values.splice(0,0,""); 
   //  console.log(lst_target_tags.value.values.length + " tags after adding empty."   );
    lst_target_desc_tags.value.values.splice(0, 0, " None ==>  No target");
   //  console.log(lst_target_desc_tags.value.values.length + " tag DESCRIPTIONS after adding empty." );
    
    // Clean tags from OR operator for selection
    lst_target_tags.value.values = lst_target_tags.value.values.map(t => {
       //  console.log("OLD tag: " + t);
        const newT = t.replace("#OR", "").trim();
       //  console.log("NEW tag: |" + newT + "|");
        return newT;
    });

    const str_res_tags_fst = await params.quickAddApi.suggester(lst_target_desc_tags.value.values, lst_target_tags.value.values, "Select the target tags to be added to the tasks");
    const lst_res_tags_scd = str_res_tags_fst.split(" ");
   //  console.log("Selected tags split: " + lst_res_tags_scd );
    let str_res_tags = "";
    if (lst_res_tags_scd.length > 1 && !lst_res_tags_scd.includes("#AND") ) {
        const tagsSelected = await params.quickAddApi.checkboxPrompt(lst_res_tags_scd);
        str_res_tags = tagsSelected.join(" ");
    } else {
        str_res_tags = str_res_tags_fst;
    }

    //params.variables["tags"] = str_res_tags+" ";
    await params.quickAddApi.utility.setClipboard(str_res_tags + " ");
};
