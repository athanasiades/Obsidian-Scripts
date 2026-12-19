// =============================================================================
// updateDueDate.js
// QuickAdd Macro Script
// -----------------------------------------------------------------------------
// PURPOSE:
//   Reformats a task line from the clipboard by extracting the due date from
//   the end of the line and prepending it, stripping the checkbox prefix.
//   Designed to produce a due-date-first sort key for task reordering workflows.
//
// BEHAVIOR:
//   - Reads the current clipboard content (a single task line)
//   - Extracts the last 10 characters as the due date (YYYY-MM-DD)
//   - Slices everything after the closing "]" of the checkbox prefix
//   - Concatenates: due date + remainder of line (no checkbox)
//   - Stores result in params.variables["dueDateFirstLine"]
//
// USAGE:
//   Trigger via a QuickAdd Macro. Copy a task line to clipboard first.
//   The output variable can be used in a downstream Capture or Template step.
//
// INPUTS:  Clipboard text — a task line ending in a YYYY-MM-DD due date
// OUTPUTS: params.variables["dueDateFirstLine"] — reformatted line with date first
// =============================================================================

module.exports = async (params) =>  {
    const line = await params.quickAddApi.utility.getClipboard();
    const dueDateFirstLine  = line.substr(line.length-10,10) + line.slice(line.indexOf("]")+1);
    console.log(dueDateFirstLine);
    params.variables["dueDateFirstLine"] = dueDateFirstLine ;

}
