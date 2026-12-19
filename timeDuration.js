// =============================================================================
// timeDuration.js
// QuickAdd Macro Script
// -----------------------------------------------------------------------------
// PURPOSE:
//   Calculates the elapsed duration from a start timestamp embedded in a
//   clipboard task/log line to the current moment, and appends both the end
//   time and formatted duration to the line.
//
// BEHAVIOR:
//   - Reads the clipboard (expected format: "... - YYYY-MM-DD HH:mm" as the
//     3rd space-dash-separated element)
//   - Parses the start datetime from element index [2]
//   - Computes the duration from start to now using moment-duration-format
//   - Builds a new line: original + end datetime + " - " + duration (hh:mm)
//   - Stores result in params.variables["newLine"] for downstream template use
//
// USAGE:
//   Trigger via a QuickAdd Macro. Copy the in-progress log line to clipboard
//   before running. Requires moment-duration-format to be available.
//
// INPUTS:  Clipboard text — a log line with start datetime at position [2]
//          when split on " - "
// OUTPUTS: params.variables["newLine"] — the completed line with end time and duration
// =============================================================================

module.exports = async (params) => { 

const scriptName = "timeDuration";
console.log("Starting "+ scriptName +" ...");
const lst_str = await params.quickAddApi.utility.getClipboard();
const lst_elements_arr =  lst_str.split(" - ");
const srtDateTime = moment(lst_elements_arr[2],"YYYY-MM-DD HH:mm");
const endDateTime = moment();
const duration = moment.duration(endDateTime.diff(srtDateTime));
params.variables["newLine"] = lst_str + endDateTime.format("YYYY-MM-DD HH:mm")+" - "+duration.format("hh:mm");

console.log("Completed "+ scriptName );

};
