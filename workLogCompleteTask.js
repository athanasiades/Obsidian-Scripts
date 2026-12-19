// =============================================================================
// workLogCompleteTask.js
// QuickAdd Macro Script
// -----------------------------------------------------------------------------
// PURPOSE:
//   Marks a task from the clipboard as completed by replacing its checkbox
//   marker and appending the current timestamp as the completion time.
//
// BEHAVIOR:
//   - Reads the current clipboard (a single "- [ ] ..." task line)
//   - Replaces "[ ]" with "[x]" to mark the task complete
//   - Appends a formatted completion timestamp (YYYY-MM-DD H:mm)
//   - Stores the final line in params.variables["finalCompletedTsk"]
//
// USAGE:
//   Trigger via a QuickAdd Macro. Copy the target task line to clipboard first.
//   The completed task line can then be used in a downstream Capture step.
//
// NOTE: Contains a known bug — params.quickAppApi should be params.quickAddApi,
//       and moment().now() should be moment() (now() returns a number, not a
//       moment object). Flagged for fix.
//
// INPUTS:  Clipboard text — an open task line with "[ ]"
// OUTPUTS: params.variables["finalCompletedTsk"] — completed task line with timestamp
// =============================================================================

module.exports = async (params) =>  {
    const tsk = await params.quickAppApi.utility.getClipboard();
    console.log(tsk);
    let completedTsk = tsk.replace("[ ]","[x]");
    console.log(completedTsk);
    let finalCompletedTsk = completedTsk + " " + "" + " " + moment().now().format('YYYY-MM-DD H:mm');
    console.log(finalCompletedTsk);
    params.variables["finalCompletedTsk"] = finalCompletedTsk;
    //await params.quickAddApi.executeChoice('Move Completed Task at the End');
}
