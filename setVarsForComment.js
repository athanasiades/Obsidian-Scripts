// =============================================================================
// setVarsForComment.js
// QuickAdd Macro Script
// -----------------------------------------------------------------------------
// PURPOSE:
//   Builds a formatted HTML log string for appending an update comment to a
//   task entry. Intended to document status changes inline within task records.
//
// BEHAVIOR:
//   - Reads the "tasks" variable (pipe-delimited task parts) from params
//   - Extracts task description, assignee, and context from the task string
//   - Builds a color-coded HTML log line using the current timestamp and the
//     "choosenStatus" variable
//   - NOTE: The output variable assignment and downstream execution are
//     currently commented out (work in progress / legacy script)
//
// USAGE:
//   Called from a QuickAdd Macro. Requires "tasks" and "choosenStatus"
//   variables to be set by a prior step in the macro chain.
//
// INPUTS:
//   params.variables["tasks"]         - Formatted task string with " => " delimiters
//   params.variables["choosenStatus"] - The new status label to log
//
// OUTPUTS:
//   logString (local only — downstream capture is currently disabled)
// =============================================================================

module.exports = async (params) =>  {
        
    let tskParts = params.variables["tasks"].split(" => ");

    let logString = " - \<font color=\"#00BFFF\"\>" + moment().format('YYYY-MM-DD H:mm') + " UPDATE:\<\/font\> "+ tskParts[0].slice(39,tskParts[0].length-7)
                       +" => "+tskParts[2].slice(22,tskParts[2].length-7) +" => "+tskParts[1]+" =>  \<font color=\"#00BFFF\"\> "+params.variables["choosenStatus"]+" \<\/font\> =>  ";

    //params.variables["tasks"] = tsk;

    //return logString;
    //const r = await params.quickAddApi.executeChoice('Log update');
}
