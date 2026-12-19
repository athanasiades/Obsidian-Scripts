// =============================================================================
// bulkStatusToggle.js
// QuickAdd Macro Script
// -----------------------------------------------------------------------------
// PURPOSE:
//   Cycles the checkbox status of all task lines in a clipboard-copied block
//   through a three-state rotation: Open → Completed → Cancelled → Open.
//   Writes the transformed block back to the clipboard for pasting.
//
// BEHAVIOR:
//   - Reads clipboard content (expected to be one or more task lines)
//   - For each line, detects the current task status and rotates it:
//       "- [ ]"  →  "- [x]"  + appends ✅YYYY-MM-DD (today's date)
//       "- [x]"  →  "- [-]"  + replaces ✅ with ❌
//       "- [-]"  →  "- [ ]"  + strips ❌YYYY-MM-DD date stamp
//   - Lines that don't match any task pattern are not included in output
//     (non-task lines are silently dropped — see note below)
//   - Writes the transformed lines back to clipboard as a joined string
//
// USAGE:
//   Copy task lines to clipboard, trigger via QuickAdd Macro, paste result.
//   Useful for quickly toggling task states in bulk without opening each task.
//
// NOTE: Non-task lines (headers, blank lines, prose) are currently dropped
//       from output since they don't match any branch of the forEach. If
//       mixed content is expected in the clipboard, add a passthrough else
//       branch. Flagged for review.
//
// INPUTS:  Clipboard — block of task lines (- [ ], - [x], or - [-])
// OUTPUTS: Clipboard — same lines with statuses rotated one step forward
// =============================================================================

module.exports = async (params) => {
    // Read clipboard content
    let selectedText = await params.quickAddApi.utility.getClipboard();
    console.log(" Selected Text \n \n " + selectedText);
    if (!selectedText) {
        await params.quickAddApi.infoDialog("No text selected!");
        return;
    }
    const transformedText = [];
    const taskList = selectedText.split("\n");
    taskList.forEach(task => {
        console.log("pending: " + task.match(/- \[ \]/g) + " done: " + task.match(/- \[x\]/g) + " cancelled: " + task.match(/- \[-\]/g));
        if (task.match(/- \[ \]/g) !== null) {
            transformedText[transformedText.length] = task.replace(/- \[ \]/g, "- [x]") + "✅" + moment().format("YYYY-MM-DD");
        } else if (task.match(/- \[x\]/g) !== null) {
            transformedText[transformedText.length] = (task.replace(/- \[x\]/g, "- [-]")).replace(/✅/g, "❌" );
        } else if (task.match(/- \[-\]/g) !== null) {
            transformedText[transformedText.length] = (task.replace(/- \[-\]/g, "- [ ]")).replace(/❌\s{0,3}\d{4}-\d{2}-\d{2}/g, "");
        }
    }); 

    // Write the transformed text back to clipboard
    // Replace the selected text with the modified text
    await params.quickAddApi.utility.setClipboard(transformedText.join("\n"));

    console.log("Checkboxes updated and copied to clipboard!");
}
