// =============================================================================
// bulkTaskCreate.js
// QuickAdd Macro Script
// -----------------------------------------------------------------------------
// PURPOSE:
//   Converts a clipboard-copied list of plain text lines into fully formatted
//   task lines with tags, recurrence, due/scheduled dates, created date, and
//   optional completion status. Outputs the task block back to the clipboard
//   for pasting into any note.
//
// BEHAVIOR:
//   - Reads clipboard content; strips any existing "- [ ] " prefixes
//   - Presents a tag suggester populated from the current year's Atlas file
//     (same logic as taskTagSelector.js — sorted by Actual/Planned ratio)
//   - Prompts for:
//       • Recurrence string (optional; blank = non-recurring)
//       • Due/Scheduled offset in days from today (blank = today)
//       • Completion date offset (optional; blank = task stays open)
//   - Builds each task line as:
//       [status] [text] [tags] [recurrence/created] ⏳[scheduled] 📅[due] [completed?]
//   - For recurring tasks, inserts "%%end%% 🔁 [recurrence] when done ➕[date]"
//   - For completed tasks, sets "- [x]" and appends ✅[date HH:mm]
//   - Joins all task lines with newlines and writes to clipboard
//
// USAGE:
//   Copy a plain list (one item per line) to clipboard, trigger via QuickAdd
//   Macro, then paste the formatted tasks into your target note.
//
// INPUTS:
//   - Clipboard: plain text lines (with or without "- [ ] " prefix)
//   - Interactive prompts: tags, recurrence, due date offset, completion date
//
// OUTPUTS:
//   - Clipboard: fully formatted task lines ready to paste
// =============================================================================

module.exports = async (params) => {
    
    const dv = params.app.plugins.plugins.dataview.api;
    const td = moment().year();

    const yr_page = dv.page("Athanasiades/1. Atlas/"+td+".md");
   //  console.log("YEAR FILE: " + yr_page.file.path);
    const lst_target_tags= await dv.query("LIST WITHOUT ID   \" #\"\+join(t.Tag,\" #\") WHERE file.path = \"" + yr_page.file.path + "\" FLATTEN Targets AS t SORT t.Actual / t.Planed ASC");
   //  console.log(lst_target_tags.value.values.length + " tags found." );
    const lst_target_desc_tags = await dv.query("LIST WITHOUT ID   \" #\"\+join(t.Tag,\" #\") + \" ==>  \" + t.Description WHERE file.path = \"" + yr_page.file.path + "\" FLATTEN Targets AS t SORT t.Actual / t.Planed ASC");
   //  console.log(lst_target_desc_tags.value.values.length + " tag DESCRIPTIONS found.");
   
    // Add empty string at the beginning as a no tag option
    lst_target_tags.value.values.splice(0, 0, "");
   //  console.log(lst_target_tags.value.values.length + " tags after adding empty.");
    lst_target_desc_tags.value.values.splice(0, 0, " None ==>  No target");
   //  console.log(lst_target_desc_tags.value.values.length + " tag DESCRIPTIONS after adding empty.");

    // Clean tags from OR operator for selection
    lst_target_tags.value.values = lst_target_tags.value.values.map(t => {
        //  console.log("OLD tag: " + t);
        const newT = t.replace("#OR", "").trim();
        //  console.log("NEW tag: |" + newT + "|");
        return newT;
    });


   //  console.log("Tags cleaned from AND/OR operators: " + lst_target_tags.value.values);

    let whenDueStr, preAmble, taskCreRec, taskCom, task = "";
    let tasks = [];
    // Get the current date for the "created" date
    const currentDate = new Date().toISOString().split("T")[0];

    let selectedText = await params.quickAddApi.utility.getClipboard();
    if (!selectedText) {
       //  console.log("No text provided.");
        return;
    }
    
    selectedText = selectedText.replaceAll("- [ ] ", "");
    
    const lines = selectedText.split("\n").filter((line) => line.trim() !== "");
    if (lines.length === 0) {
       //  console.log("No valid lines found in selection.");
        return;
    } else {
       //  console.log(lines.length+ " lines found.");
    }

    const str_res_tags_fst = await params.quickAddApi.suggester(lst_target_desc_tags.value.values, lst_target_tags.value.values, "Select the target tags to be added to the tasks");
    const lst_res_tags_scd = str_res_tags_fst.split(" ");
    //  console.log("Selected tags split: " + lst_res_tags_scd );
    let str_res_tags = "";
    if (lst_res_tags_scd.length > 1 && !lst_res_tags_scd.includes("#AND")) {
        const tagsSelected = await params.quickAddApi.checkboxPrompt(lst_res_tags_scd);
        str_res_tags = tagsSelected.join(" ");
    } else {
        str_res_tags = str_res_tags_fst;
    }

    // Parse the first line to extract task metadata
    const recurance = await params.quickAddApi.inputPrompt("Enter the recurrance string. If these are not recurring tacks, leave this empty.");
    if (!recurance) {
        taskCreRec = " ➕" + moment().format("YYYY-MM-DD");
    } else {
        taskCreRec = " %%end%% 🔁 " + recurance + " when done ➕" + moment().format("YYYY-MM-DD");
    }

    const whenDue = await params.quickAddApi.inputPrompt("When they are due or scheduled. This date will be used for both. The default value is today");
    if (whenDue) { 
        whenDueStr = moment().add(whenDue,'d').format("YYYY-MM-DD");
    } else {
        whenDueStr = moment().format("YYYY-MM-DD");
    }

    const completedDate = await params.quickAddApi.inputPrompt("Enter the completion date. If these are not completed tacks, leave this empty.");
    if (!completedDate) {
        preAmble = "- [ ] ";
        taskCom = " ";
    } else {
        preAmble = "- [x] ";
        taskCom = " ✅" + moment().add(completedDate, 'day').format("YYYY-MM-DD HH:mm");
    } 


    // Modify lines into tasks
    lines.forEach((line) => {      
        task = preAmble + line.trim() + " " + str_res_tags + taskCreRec + " ⏳" + whenDueStr + " 📅" + whenDueStr + taskCom;
        // Add the completed task to the list of tasks
        tasks[tasks.length] = task;
    });
    
    // take the llist of tasks and after joining the tasks with the new line character. Its put back om the clipboard. 
    await params.quickAddApi.utility.setClipboard(tasks.join("\n"));
};
