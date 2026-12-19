// =============================================================================
// createFollowUpTask.js
// QuickAdd Macro Script
// -----------------------------------------------------------------------------
// PURPOSE:
//   Generates a follow-up task line from an existing task when its status is
//   not DONE or CANCELLED. Presents the proposed follow-up for confirmation
//   before passing it to a downstream QuickAdd capture step.
//
// BEHAVIOR:
//   - Reads params.variables["choosenStatus"] and params.variables["tasks"]
//     (both set by a prior step in the macro chain)
//   - If the status is not DONE or CANCELLED, extracts the core task content
//     (slices from character 6 to just before "=> on") and prepends a red
//     HTML "FOLLOW UP" label
//   - Presents the proposed follow-up line in a wide input prompt for
//     editing/confirmation
//   - Calls the 'Print Follow Up' QuickAdd choice with the confirmed line
//
// USAGE:
//   Called as part of a multi-step task status-update macro chain.
//   Requires params.variables["choosenStatus"] and params.variables["tasks"]
//   to be set by preceding macro steps.
//
// NOTE: The condition `followUp != "DONE" || followUp != "CANCELLED"` is a
//       logic bug — this is always true. Intended logic should use && (AND).
//       Flagged for fix.
//
// INPUTS:
//   params.variables["choosenStatus"] — the status selected in a prior step
//   params.variables["tasks"]         — the full task string being processed
//
// OUTPUTS:
//   Calls QuickAdd choice 'Print Follow Up' with variable { followUpTsk }
// =============================================================================

module.exports = async (params) =>  {
    let fut = "";
    const followUp = params.variables["choosenStatus"];
    console.log("followUp = "+followUp);
    if (followUp != "DONE" || followUp != "CANCELLED"  ) {
        const tsk = params.variables["tasks"] ;
        console.log("tsk = "+tsk);
        let idx = tsk.lastIndexOf("=> on");
        
        fut = "\\n \<font color=\"#FF0000\"\> FOLLOW UP \<\/font\>"+tsk.slice(6,idx+6) ;
        let fut2 = await params.quickAddApi.wideInputPrompt("Is this OK?",fut, fut);
        await params.quickAddApi.executeChoice('Print Follow Up',{followUpTsk:fut2}); 
    }
    console.log("follow up Task = "+fut);
    console.log("Exiting createFollowUpTask");
}
