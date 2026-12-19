// =============================================================================
// taskLineFormating.js
// QuickAdd Macro Script
// -----------------------------------------------------------------------------
// PURPOSE:
//   Reformats a task line from the clipboard by prepending the due date
//   (extracted from the end of the line) to the beginning of the line.
//
// BEHAVIOR:
//   - Reads the current clipboard content (expected to be a single task line)
//   - Extracts the last 10 characters (assumed to be a YYYY-MM-DD due date)
//   - Prepends that date to the full task line, separated by a space
//   - Logs the reformatted line to the console
//
// USAGE:
//   Trigger via a QuickAdd Macro. Copy a task line to the clipboard first.
//   NOTE: Currently only logs output — does not write back to clipboard
//         or set a variable. May be a work-in-progress / diagnostic script.
//
// INPUTS:  Clipboard text (a task line ending in a YYYY-MM-DD date)
// OUTPUTS: Console log of the reformatted line (no file or variable output)
// =============================================================================

module.exports = async (params) =>  {
    const line = await params.quickAddApi.utility.getClipboard();
    const dueDateFirstLine  = line.substr(line.length-10,10).concat(" ",line);
    console.log(dueDateFirstLine);

}
